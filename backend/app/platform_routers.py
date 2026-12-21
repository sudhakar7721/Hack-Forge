from __future__ import annotations


# --- Merged from mentorship.py ---
import os
import re
from datetime import date, datetime
from typing import Any, Callable

from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, UploadFile
from fastapi.responses import Response
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .database import get_db
from .security import (
    client_ip,
    encrypt_backup_if_configured,
    is_production,
    rate_limiter,
    redact_sensitive_backup_row,
    sanitize_csv_cell,
    sanitize_filename,
)
from .models import (
    AlumniMentorProfile,
    LearningPlanMilestone,
    MentorRecognition,
    MentorshipActivityLog,
    MentorshipAssignment,
    MentorshipAssignmentHistory,
    MentorshipDiscussionThread,
    MentorshipFeedback,
    MentorshipMessage,
    MentorshipNotificationPreference,
    MentorshipReassignmentRequest,
    MentorshipSession,
    StudentHelpRequest,
    StudentHelpRequestAttachment,
    StudentLearningPlan,
)
from .schemas import (
    HELP_REQUEST_CATEGORIES,
    MENTORSHIP_EXPERTISE_OPTIONS,
    MENTOR_RECOGNITION_BADGES,
    MENTOR_STATUSES,
    WEEKDAYS,
    HelpRequestAdminUpdateIn,
    HelpRequestIn,
    HelpRequestMentorResponseIn,
    HelpRequestStudentFeedbackIn,
    LearningPlanIn,
    LearningPlanUpdateIn,
    MentorApprovalIn,
    MentorAssignmentResponseIn,
    MentorProfileIn,
    MentorRecognitionDecisionIn,
    MentorRecognitionIn,
    MentorStatusAdminIn,
    MentorshipAssignmentIn,
    MentorshipFeedbackIn,
    MentorshipNotificationPreferenceIn,
    MentorshipReassignIn,
    MentorshipSessionIn,
    MessageIn,
    MilestoneIn,
    MilestoneUpdateIn,
    ReassignmentRequestIn,
    ReassignmentReviewIn,
    SessionActionIn,
    ThreadIn,
)
from .models import (
    Alumni,
    AlumniProfessionalProfile,
    InAppNotification,
    Student,
    User,
)

ACTIVE_ASSIGNMENT_STATUSES = ("Pending Confirmation", "Active", "Paused")
BLOCKING_SESSION_STATUSES = ("Requested", "Scheduled", "Confirmed", "Rescheduled")

ALLOWED_HELP_ATTACHMENTS = {
    ".png": (b"\x89PNG\r\n\x1a\n",),
    ".jpg": (b"\xff\xd8\xff",),
    ".jpeg": (b"\xff\xd8\xff",),
    ".webp": (b"RIFF",),
    ".pdf": (b"%PDF-",),
    ".doc": (b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1",),
    ".docx": (b"PK\x03\x04",),
}
HELP_CONTENT_TYPES = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
    ".pdf": "application/pdf",
    ".doc": "application/msword",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}


def _tokens(value: str | list[str] | None) -> set[str]:
    if not value:
        return set()
    if isinstance(value, list):
        raw = " ".join(str(v) for v in value)
    else:
        raw = str(value)
    words = {w for w in re.findall(r"[a-z0-9+#]{2,}", raw.lower()) if w not in {"and", "the", "for", "with", "from"}}
    return words


def _is_manager(user: User) -> bool:
    return user.role in {"admin", "core"}


def _get_or_create_student(user: User, db: Session) -> Student:
    student = db.scalar(select(Student).where(Student.user_id == user.id))
    if not student:
        raise HTTPException(404, "Your linked student profile could not be found")
    return student


def _get_alumni_profile(user: User, db: Session) -> Alumni:
    alumni = db.scalar(select(Alumni).where(Alumni.user_id == user.id))
    if alumni:
        return alumni
    student = db.scalar(select(Student).where(Student.user_id == user.id))
    if student:
        alumni = db.scalar(select(Alumni).where(Alumni.student_id == student.id))
    if not alumni:
        raise HTTPException(404, "Your linked alumni profile could not be found")
    if alumni.user_id is None:
        alumni.user_id = user.id
        db.flush()
    return alumni


def _current_load(mentor_profile_id: int, db: Session) -> int:
    return int(
        db.scalar(
            select(func.count(MentorshipAssignment.id)).where(
                MentorshipAssignment.mentor_profile_id == mentor_profile_id,
                MentorshipAssignment.status.in_(ACTIVE_ASSIGNMENT_STATUSES),
            )
        )
        or 0
    )


def _sync_mentor_capacity_status(mentor: AlumniMentorProfile, db: Session) -> None:
    if mentor.mentor_status in {"Inactive", "Temporarily Unavailable"}:
        return
    load = _current_load(mentor.id, db)
    if load >= mentor.max_students:
        mentor.mentor_status = "Full Capacity"
    elif load > 0 and mentor.mentor_status in {"Full Capacity", "Available"}:
        mentor.mentor_status = "Active"
    elif load == 0 and mentor.mentor_status == "Full Capacity":
        mentor.mentor_status = "Available"


def _log_activity(
    db: Session,
    actor: User,
    action: str,
    summary: str,
    *,
    student_id: int | None = None,
    assignment_id: int | None = None,
    help_request_id: int | None = None,
    is_private: bool = True,
) -> None:
    db.add(
        MentorshipActivityLog(
            student_id=student_id,
            assignment_id=assignment_id,
            help_request_id=help_request_id,
            actor_user_id=actor.id,
            actor_role=actor.role,
            action=action[:60],
            summary=summary,
            is_private=is_private,
        )
    )


def _get_pref(user_id: int, db: Session) -> MentorshipNotificationPreference | None:
    return db.scalar(
        select(MentorshipNotificationPreference).where(MentorshipNotificationPreference.user_id == user_id)
    )


def _notify(
    db: Session,
    user_id: int,
    pref_key: str,
    title: str,
    message: str,
    link: str = "Mentorship",
) -> None:
    pref = _get_pref(user_id, db)
    if pref is not None and not getattr(pref, pref_key, True):
        return
    title_clean = title[:180]
    exists = db.scalar(
        select(InAppNotification.id).where(
            InAppNotification.user_id == user_id,
            InAppNotification.title == title_clean,
            InAppNotification.message == message,
            InAppNotification.notification_type == "mentorship",
            InAppNotification.read_at.is_(None),
        )
    )
    if exists:
        return
    db.add(
        InAppNotification(
            user_id=user_id,
            title=title_clean,
            message=message,
            notification_type="mentorship",
            link=link[:120],
        )
    )


def _verified_mentor_stats(mentor_user_id: int, db: Session) -> dict[str, int]:
    sessions_completed = int(
        db.scalar(
            select(func.count(MentorshipSession.id)).where(
                MentorshipSession.mentor_user_id == mentor_user_id,
                MentorshipSession.status == "Completed",
            )
        )
        or 0
    )
    plans_completed = int(
        db.scalar(
            select(func.count(StudentLearningPlan.id)).where(
                StudentLearningPlan.mentor_user_id == mentor_user_id,
                StudentLearningPlan.status == "Completed",
                StudentLearningPlan.verified_completed_at.is_not(None),
            )
        )
        or 0
    )
    students_mentored = int(
        db.scalar(
            select(func.count(func.distinct(MentorshipAssignment.student_id))).where(
                MentorshipAssignment.mentor_user_id == mentor_user_id,
                MentorshipAssignment.status.in_(("Active", "Completed")),
            )
        )
        or 0
    )
    return {
        "verified_sessions_count": sessions_completed,
        "verified_plans_count": plans_completed,
        "verified_students_count": students_mentored,
    }


def _recalculate_plan_progress(plan: StudentLearningPlan, db: Session) -> None:
    milestones = db.scalars(
        select(LearningPlanMilestone).where(LearningPlanMilestone.plan_id == plan.id)
    ).all()
    if not milestones:
        plan.progress_percent = 0
        if plan.status == "Completed":
            plan.verified_completed_at = None
        return
    completed = sum(1 for m in milestones if m.status == "Completed")
    plan.progress_percent = round(completed * 100 / len(milestones))
    if completed == len(milestones):
        if plan.status in {"Active", "In Progress", "Draft"}:
            plan.status = "Completed"
        if plan.verified_completed_at is None:
            plan.verified_completed_at = datetime.now()
    else:
        plan.verified_completed_at = None
        if completed > 0 and plan.status == "Active":
            plan.status = "In Progress"


def compute_mentor_match(
    student: Student,
    mentor: AlumniMentorProfile,
    alumni: Alumni | None,
    current_load: int,
) -> dict[str, Any]:
    reasons: list[str] = []
    breakdown = {"domain": 0, "skills": 0, "experience": 0, "availability": 0, "location": 0}

    student_domains = _tokens([student.applied_domain or "", student.department or "", student.course or ""])
    mentor_domains = _tokens(list(mentor.preferred_student_domains or []) + [mentor.professional_domain or ""])
    domain_overlap = student_domains & mentor_domains
    if domain_overlap:
        score = min(35, 18 + len(domain_overlap) * 6)
        breakdown["domain"] = score
        reasons.append(f"Domain match: {', '.join(sorted(domain_overlap)[:4])}")

    student_skills = _tokens([student.skills or "", student.self_learning_details or "", student.activities or ""])
    mentor_skills = _tokens(list(mentor.technical_skills or []) + list(mentor.mentorship_expertise or []))
    skill_overlap = student_skills & mentor_skills
    if skill_overlap:
        score = min(30, 10 + len(skill_overlap) * 6)
        breakdown["skills"] = score
        reasons.append(f"Skill/expertise overlap: {', '.join(sorted(skill_overlap)[:5])}")

    exp = float(mentor.years_experience or 0)
    if exp > 0:
        exp_score = min(15, round(min(exp, 10) * 1.5))
        breakdown["experience"] = exp_score
        reasons.append(f"{exp:g} yrs industry experience")

    if mentor.approval_status == "Approved" and mentor.mentor_status in {"Available", "Active"} and current_load < mentor.max_students:
        remaining = mentor.max_students - current_load
        avail_score = 10 if remaining >= 2 else 7
        breakdown["availability"] = avail_score
        reasons.append(f"Available capacity ({remaining} slot{'s' if remaining != 1 else ''} open)")

    student_loc = _tokens([student.zone_name or "", student.district or "", student.college or ""])
    mentor_loc = _tokens([mentor.location or "", (alumni.current_city if alumni else "") or ""])
    loc_overlap = student_loc & mentor_loc
    if loc_overlap:
        breakdown["location"] = 10
        reasons.append(f"Location/zone overlap: {', '.join(sorted(loc_overlap)[:3])}")
    elif mentor.mentorship_mode in {"Online", "Hybrid"}:
        breakdown["location"] = 5
        reasons.append(f"{mentor.mentorship_mode} mentoring supports remote students")

    total = min(100, sum(breakdown.values()))
    if not reasons:
        reasons.append("General mentor pool eligibility (add student/mentor domains & skills for stronger matching)")
    return {"match_score": total, "match_reasons": reasons, "breakdown": breakdown}


def _mentor_payload(
    mentor: AlumniMentorProfile,
    db: Session,
    *,
    include_contact: bool = False,
) -> dict[str, Any]:
    alumni = db.get(Alumni, mentor.alumni_id)
    user = db.get(User, mentor.user_id)
    load = _current_load(mentor.id, db)
    stats = _verified_mentor_stats(mentor.user_id, db)
    recognitions = db.scalars(
        select(MentorRecognition).where(
            MentorRecognition.mentor_user_id == mentor.user_id,
            MentorRecognition.status == "Approved",
        )
    ).all()
    payload: dict[str, Any] = {
        "id": mentor.id,
        "alumni_id": mentor.alumni_id,
        "user_id": mentor.user_id,
        "alumni_name": user.display_name if user else (alumni.full_name if alumni else ""),
        "professional_domain": mentor.professional_domain,
        "current_company": mentor.current_company or "",
        "current_designation": mentor.current_designation or "",
        "years_experience": mentor.years_experience,
        "technical_skills": mentor.technical_skills or [],
        "mentorship_expertise": mentor.mentorship_expertise or [],
        "preferred_student_domains": mentor.preferred_student_domains or [],
        "max_students": mentor.max_students,
        "current_students_count": load,
        "available_slots": max(0, mentor.max_students - load),
        "available_days": mentor.available_days or [],
        "available_time_slots": mentor.available_time_slots or [],
        "mentorship_mode": mentor.mentorship_mode,
        "preferred_contact_method": mentor.preferred_contact_method,
        "location": mentor.location or (alumni.current_city if alumni else "") or "",
        "motivation": mentor.motivation or "",
        "mentor_status": mentor.mentor_status,
        "approval_status": mentor.approval_status,
        "approval_note": mentor.approval_note or "",
        "approved_at": mentor.approved_at,
        "verified_stats": stats,
        "approved_badges": [
            {"id": r.id, "badge_title": r.badge_title, "approved_at": r.approved_at}
            for r in recognitions
        ],
        "profile_photo_url": f"/api/alumni/{alumni.id}/photo" if alumni and alumni.profile_photo_data else "",
        "created_at": mentor.created_at,
        "updated_at": mentor.updated_at,
    }
    if include_contact:
        payload["email"] = (alumni.personal_email if alumni else None) or (user.email if user else "")
        payload["phone"] = (alumni.phone if alumni else None) or (user.phone if user else "")
        payload["linkedin_profile"] = (alumni.linkedin_profile if alumni else "") or ""
    return payload


def _student_safe_payload(student: Student) -> dict[str, Any]:
    """Scoped student summary for assigned mentors (excludes sensitive personal fields)."""
    return {
        "id": student.id,
        "user_id": student.user_id,
        "full_name": student.full_name,
        "college": student.college or "",
        "department": student.department or student.course or "",
        "academic_year": student.academic_year or "",
        "passed_out_year": student.passed_out_year or "",
        "applied_domain": student.applied_domain or "",
        "current_cgpa": student.current_cgpa or "",
        "zone_name": student.zone_name or "",
        "skills": student.skills or "",
        "self_learning_details": student.self_learning_details or "",
        "activities": student.activities or "",
        "internship_details": student.internship_details or "",
        "project_details": student.project_details or "",
        "completed_courses": student.completed_courses or "",
        "linkedin_url": student.linkedin_url or "",
        "github_url": student.github_url or "",
    }


def _assignment_payload(assignment: MentorshipAssignment, db: Session, *, viewer_role: str) -> dict[str, Any]:
    student = db.get(Student, assignment.student_id)
    mentor = db.get(AlumniMentorProfile, assignment.mentor_profile_id)
    include_contact = viewer_role in {"admin", "core"} or (
        viewer_role == "student" and assignment.status == "Active"
    )
    return {
        "id": assignment.id,
        "student_id": assignment.student_id,
        "student_user_id": assignment.student_user_id,
        "student": _student_safe_payload(student) if student else None,
        "mentor_profile_id": assignment.mentor_profile_id,
        "mentor_user_id": assignment.mentor_user_id,
        "mentor": _mentor_payload(mentor, db, include_contact=include_contact) if mentor else None,
        "status": assignment.status,
        "match_score": assignment.match_score,
        "match_reasons": assignment.match_reasons or [],
        "assignment_note": assignment.assignment_note or "",
        "mentor_response_note": assignment.mentor_response_note or "",
        "started_at": assignment.started_at,
        "ended_at": assignment.ended_at,
        "created_at": assignment.created_at,
        "updated_at": assignment.updated_at,
    }


def _plan_payload(plan: StudentLearningPlan, db: Session) -> dict[str, Any]:
    milestones = db.scalars(
        select(LearningPlanMilestone)
        .where(LearningPlanMilestone.plan_id == plan.id)
        .order_by(LearningPlanMilestone.sort_order.asc(), LearningPlanMilestone.id.asc())
    ).all()
    student = db.get(Student, plan.student_id)
    mentor_user = db.get(User, plan.mentor_user_id)
    return {
        "id": plan.id,
        "assignment_id": plan.assignment_id,
        "student_id": plan.student_id,
        "student_name": student.full_name if student else "",
        "student_user_id": plan.student_user_id,
        "mentor_user_id": plan.mentor_user_id,
        "mentor_name": mentor_user.display_name if mentor_user else "",
        "title": plan.title,
        "objective": plan.objective,
        "skill_domain": plan.skill_domain,
        "recommended_technologies": plan.recommended_technologies or [],
        "learning_resources": plan.learning_resources or [],
        "target_completion_date": plan.target_completion_date,
        "progress_percent": plan.progress_percent,
        "mentor_notes": plan.mentor_notes or "",
        "student_notes": plan.student_notes or "",
        "status": plan.status,
        "verified_completed_at": plan.verified_completed_at,
        "milestones": [
            {
                "id": m.id,
                "plan_id": m.plan_id,
                "title": m.title,
                "description": m.description or "",
                "task_type": m.task_type,
                "due_date": m.due_date,
                "status": m.status,
                "student_submission": m.student_submission or "",
                "mentor_feedback": m.mentor_feedback or "",
                "completed_at": m.completed_at,
                "sort_order": m.sort_order,
            }
            for m in milestones
        ],
        "created_at": plan.created_at,
        "updated_at": plan.updated_at,
    }


def _session_payload(session: MentorshipSession, db: Session) -> dict[str, Any]:
    student = db.get(Student, session.student_id)
    mentor_user = db.get(User, session.mentor_user_id)
    return {
        "id": session.id,
        "assignment_id": session.assignment_id,
        "student_id": session.student_id,
        "student_name": student.full_name if student else "",
        "student_user_id": session.student_user_id,
        "mentor_user_id": session.mentor_user_id,
        "mentor_name": mentor_user.display_name if mentor_user else "",
        "title": session.title,
        "session_date": session.session_date,
        "start_time": session.start_time,
        "end_time": session.end_time,
        "session_mode": session.session_mode,
        "meeting_location_or_link": session.meeting_location_or_link or "",
        "discussion_topics": session.discussion_topics or "",
        "status": session.status,
        "proposed_date": session.proposed_date,
        "proposed_start_time": session.proposed_start_time or "",
        "proposed_end_time": session.proposed_end_time or "",
        "session_notes": session.session_notes or "",
        "follow_up_actions": session.follow_up_actions or "",
        "requested_by": session.requested_by,
        "escalated": session.escalated,
        "escalation_note": session.escalation_note or "",
        "created_at": session.created_at,
        "updated_at": session.updated_at,
    }


def _help_request_payload(req: StudentHelpRequest, db: Session) -> dict[str, Any]:
    student = db.get(Student, req.student_id)
    mentor_user = db.get(User, req.assigned_mentor_user_id) if req.assigned_mentor_user_id else None
    attachments = db.scalars(
        select(StudentHelpRequestAttachment).where(StudentHelpRequestAttachment.help_request_id == req.id)
    ).all()
    return {
        "id": req.id,
        "student_id": req.student_id,
        "student_name": student.full_name if student else "",
        "student_department": (student.department or student.course or "") if student else "",
        "student_user_id": req.student_user_id,
        "assigned_mentor_user_id": req.assigned_mentor_user_id,
        "assigned_mentor_name": mentor_user.display_name if mentor_user else "",
        "title": req.title,
        "category": req.category,
        "description": req.description,
        "preferred_support_mode": req.preferred_support_mode,
        "urgency_level": req.urgency_level,
        "status": req.status,
        "escalated": req.escalated,
        "resolution_note": req.resolution_note or "",
        "student_feedback": req.student_feedback or "",
        "attachments": [
            {
                "id": a.id,
                "file_name": a.file_name,
                "content_type": a.content_type,
                "download_url": f"/api/mentorship/help-requests/{req.id}/attachments/{a.id}",
            }
            for a in attachments
        ],
        "created_at": req.created_at,
        "updated_at": req.updated_at,
    }


def _check_session_conflict(
    db: Session,
    *,
    session_date: date,
    start_time: str,
    end_time: str,
    student_user_id: int,
    mentor_user_id: int,
    exclude_session_id: int | None = None,
) -> None:
    stmt = select(MentorshipSession).where(
        MentorshipSession.session_date == session_date,
        MentorshipSession.status.in_(BLOCKING_SESSION_STATUSES),
        or_(
            MentorshipSession.student_user_id == student_user_id,
            MentorshipSession.mentor_user_id == mentor_user_id,
        ),
    )
    if exclude_session_id is not None:
        stmt = stmt.where(MentorshipSession.id != exclude_session_id)
    for existing in db.scalars(stmt).all():
        if start_time < existing.end_time and existing.start_time < end_time:
            raise HTTPException(
                409,
                f"Scheduling conflict with existing session '{existing.title}' ({existing.start_time}-{existing.end_time})",
            )


def _active_assignment_for_pair(db: Session, student_id: int, mentor_user_id: int) -> MentorshipAssignment | None:
    return db.scalar(
        select(MentorshipAssignment).where(
            MentorshipAssignment.student_id == student_id,
            MentorshipAssignment.mentor_user_id == mentor_user_id,
            MentorshipAssignment.status.in_(ACTIVE_ASSIGNMENT_STATUSES),
        )
    )


def _can_access_help_request(req: StudentHelpRequest, user: User) -> bool:
    return (
        _is_manager(user)
        or req.student_user_id == user.id
        or req.assigned_mentor_user_id == user.id
    )


def build_mentorship_router(authenticated_user: Callable[..., User]) -> APIRouter:
    router = APIRouter(prefix="/api", tags=["mentorship"])

    # --- Metadata & Notification Preferences ---
    @router.get("/mentorship/options")
    def mentorship_options(user: User = Depends(authenticated_user)):
        return {
            "expertise_options": list(MENTORSHIP_EXPERTISE_OPTIONS),
            "mentor_statuses": list(MENTOR_STATUSES),
            "help_categories": list(HELP_REQUEST_CATEGORIES),
            "recognition_badges": list(MENTOR_RECOGNITION_BADGES),
            "weekdays": list(WEEKDAYS),
            "role": user.role,
        }

    @router.post("/notifications/read-all")
    def mark_all_notifications_read(user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
        rows = db.scalars(
            select(InAppNotification).where(
                InAppNotification.user_id == user.id,
                InAppNotification.read_at.is_(None),
            )
        ).all()
        now = datetime.now()
        for row in rows:
            row.read_at = now
        db.commit()
        return {"marked_read": len(rows)}

    @router.get("/mentorship/notification-preferences")
    def get_notification_preferences(user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
        pref = _get_pref(user.id, db)
        return {
            "assignments": pref.assignments if pref else True,
            "sessions": pref.sessions if pref else True,
            "learning_plans": pref.learning_plans if pref else True,
            "help_requests": pref.help_requests if pref else True,
            "messages": pref.messages if pref else True,
            "feedback": pref.feedback if pref else True,
        }

    @router.put("/mentorship/notification-preferences")
    def update_notification_preferences(
        data: MentorshipNotificationPreferenceIn,
        user: User = Depends(authenticated_user),
        db: Session = Depends(get_db),
    ):
        pref = _get_pref(user.id, db)
        if pref is None:
            pref = MentorshipNotificationPreference(user_id=user.id)
            db.add(pref)
        for key, value in data.model_dump().items():
            setattr(pref, key, value)
        db.commit()
        return data.model_dump()

    # --- 1. Alumni Mentor Profile ---
    @router.get("/mentorship/mentor/me")
    def get_my_mentor_profile(user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
        if user.role != "alumni":
            raise HTTPException(403, "Alumni access is required")
        mentor = db.scalar(select(AlumniMentorProfile).where(AlumniMentorProfile.user_id == user.id))
        if mentor is None:
            alumni = _get_alumni_profile(user, db)
            prof = db.scalar(select(AlumniProfessionalProfile).where(AlumniProfessionalProfile.alumni_id == alumni.id))
            return {
                "registered": False,
                "prefill": {
                    "professional_domain": (prof.industry if prof else "") or "",
                    "current_company": (prof.current_company if prof else None) or alumni.current_company or "",
                    "current_designation": (prof.designation if prof else None) or alumni.job_title or "",
                    "years_experience": prof.years_experience if prof else None,
                    "technical_skills": (prof.professional_skills if prof else []) or [],
                    "location": alumni.current_city or alumni.work_location or "",
                },
            }
        return {"registered": True, "profile": _mentor_payload(mentor, db, include_contact=True)}

    @router.put("/mentorship/mentor/me")
    def upsert_my_mentor_profile(
        data: MentorProfileIn,
        user: User = Depends(authenticated_user),
        db: Session = Depends(get_db),
    ):
        if user.role != "alumni":
            raise HTTPException(403, "Only alumni can register or update a mentor profile")
        alumni = _get_alumni_profile(user, db)
        mentor = db.scalar(select(AlumniMentorProfile).where(AlumniMentorProfile.user_id == user.id))
        is_new = mentor is None
        if mentor is None:
            mentor = AlumniMentorProfile(alumni_id=alumni.id, user_id=user.id, approval_status="Pending")
            db.add(mentor)
        load = _current_load(mentor.id, db) if not is_new else 0
        if data.max_students < load:
            raise HTTPException(409, f"Cannot set max students below current active load ({load})")
        for key, value in data.model_dump().items():
            setattr(mentor, key, value)
        db.flush()
        _sync_mentor_capacity_status(mentor, db)
        _log_activity(
            db, user,
            "mentor_registered" if is_new else "mentor_profile_updated",
            f"{user.display_name} {'registered as a mentor' if is_new else 'updated mentor profile'}.",
            is_private=False,
        )
        if is_new:
            _notify(
                db, user.id, "assignments",
                "Mentor Registration Submitted",
                "Your Alumni Mentor profile has been submitted for Admin review.",
                "Mentorship",
            )
            admins = db.scalars(select(User).where(User.role == "admin", User.active.is_(True))).all()
            for admin in admins:
                _notify(
                    db, admin.id, "assignments",
                    "New Mentor Registration Submitted",
                    f"{user.display_name} registered as an Alumni mentor ({data.professional_domain}).",
                    "Mentorship Management",
                )
        db.commit()
        db.refresh(mentor)
        return {"message": "Mentor profile saved", "profile": _mentor_payload(mentor, db, include_contact=True)}

    @router.get("/mentorship/mentors")
    def list_mentors(
        search: str = Query(default="", max_length=120),
        domain: str = Query(default="", max_length=120),
        skill: str = Query(default="", max_length=120),
        expertise: str = Query(default="", max_length=120),
        location: str = Query(default="", max_length=120),
        mode: str = Query(default="", max_length=30),
        available_day: str = Query(default="", max_length=20),
        min_experience: float | None = Query(default=None, ge=0),
        only_with_capacity: bool = Query(default=False),
        approval_status: str = Query(default="", max_length=20),
        user: User = Depends(authenticated_user),
        db: Session = Depends(get_db),
    ):
        stmt = select(AlumniMentorProfile).order_by(AlumniMentorProfile.updated_at.desc())
        if not _is_manager(user):
            stmt = stmt.where(AlumniMentorProfile.approval_status == "Approved")
        elif approval_status:
            stmt = stmt.where(AlumniMentorProfile.approval_status == approval_status)
        if mode:
            stmt = stmt.where(AlumniMentorProfile.mentorship_mode == mode)
        if min_experience is not None:
            stmt = stmt.where(AlumniMentorProfile.years_experience >= min_experience)
        rows = db.scalars(stmt).all()
        results = []
        s_term = search.strip().casefold()
        d_term = domain.strip().casefold()
        sk_term = skill.strip().casefold()
        ex_term = expertise.strip().casefold()
        loc_term = location.strip().casefold()
        day_term = available_day.strip().casefold()
        for mentor in rows:
            item = _mentor_payload(mentor, db, include_contact=_is_manager(user))
            if only_with_capacity and (
                item["available_slots"] <= 0
                or item["mentor_status"] not in {"Available", "Active"}
                or item["approval_status"] != "Approved"
            ):
                continue
            if s_term:
                blob = " ".join([
                    item["alumni_name"], item["professional_domain"], item["current_company"],
                    item["current_designation"], " ".join(item["technical_skills"]),
                    " ".join(item["mentorship_expertise"]), item["location"],
                ]).casefold()
                if s_term not in blob:
                    continue
            if d_term and d_term not in " ".join([item["professional_domain"], *item["preferred_student_domains"]]).casefold():
                continue
            if sk_term and not any(sk_term in s.casefold() for s in item["technical_skills"]):
                continue
            if ex_term and not any(ex_term in e.casefold() for e in item["mentorship_expertise"]):
                continue
            if loc_term and loc_term not in item["location"].casefold():
                continue
            if day_term and not any(day_term == d.casefold() for d in item["available_days"]):
                continue
            results.append(item)
        return results

    @router.patch("/admin/mentorship/mentors/{mentor_profile_id}/approval")
    def approve_mentor(
        mentor_profile_id: int,
        data: MentorApprovalIn,
        user: User = Depends(authenticated_user),
        db: Session = Depends(get_db),
    ):
        if not _is_manager(user):
            raise HTTPException(403, "Administrator or core-team access is required")
        mentor = db.get(AlumniMentorProfile, mentor_profile_id)
        if not mentor:
            raise HTTPException(404, "Mentor profile not found")
        mentor.approval_status = data.approval_status
        mentor.approval_note = data.approval_note
        mentor.approved_by = user.id
        mentor.approved_at = datetime.now() if data.approval_status == "Approved" else mentor.approved_at
        if data.approval_status == "Approved" and mentor.mentor_status == "Inactive":
            mentor.mentor_status = "Available"
        _log_activity(db, user, f"mentor_{data.approval_status.lower()}", f"Mentor profile {data.approval_status}. {data.approval_note}", is_private=False)
        _notify(
            db, mentor.user_id, "assignments",
            f"Mentor Profile {data.approval_status}",
            f"Your Alumni Mentor profile status is now {data.approval_status}. {data.approval_note}".strip(),
            "Mentorship",
        )
        db.commit()
        db.refresh(mentor)
        return _mentor_payload(mentor, db, include_contact=True)

    @router.patch("/admin/mentorship/mentors/{mentor_profile_id}/status")
    def update_mentor_status_admin(
        mentor_profile_id: int,
        data: MentorStatusAdminIn,
        user: User = Depends(authenticated_user),
        db: Session = Depends(get_db),
    ):
        if not _is_manager(user):
            raise HTTPException(403, "Administrator or core-team access is required")
        mentor = db.get(AlumniMentorProfile, mentor_profile_id)
        if not mentor:
            raise HTTPException(404, "Mentor profile not found")
        load = _current_load(mentor.id, db)
        if data.max_students is not None:
            if data.max_students < load:
                raise HTTPException(409, f"Cannot reduce capacity below current active assignments ({load})")
            mentor.max_students = data.max_students
        mentor.mentor_status = data.mentor_status
        db.commit()
        db.refresh(mentor)
        return _mentor_payload(mentor, db, include_contact=True)

    # --- 2. Transparent Rule-Based Recommendations & Assignment ---
    @router.get("/admin/mentorship/students/{student_id}/recommendations")
    def recommend_mentors_for_student(
        student_id: int,
        user: User = Depends(authenticated_user),
        db: Session = Depends(get_db),
    ):
        if not _is_manager(user):
            raise HTTPException(403, "Administrator or core-team access is required")
        student = db.get(Student, student_id)
        if not student:
            raise HTTPException(404, "Student not found")
        mentors = db.scalars(
            select(AlumniMentorProfile).where(AlumniMentorProfile.approval_status == "Approved")
        ).all()
        recs = []
        for mentor in mentors:
            if mentor.user_id == student.user_id:
                continue
            alumni = db.get(Alumni, mentor.alumni_id)
            load = _current_load(mentor.id, db)
            match = compute_mentor_match(student, mentor, alumni, load)
            item = _mentor_payload(mentor, db, include_contact=True)
            item.update(match)
            item["eligible"] = (
                mentor.approval_status == "Approved"
                and mentor.mentor_status in {"Available", "Active"}
                and load < mentor.max_students
            )
            recs.append(item)
        recs.sort(key=lambda x: (x["eligible"], x["match_score"], x["available_slots"]), reverse=True)
        return {
            "method": "rule_based",
            "disclaimer": "Transparent rule-based matching using student and mentor profile data (no AI model used).",
            "student": _student_safe_payload(student),
            "recommendations": recs,
        }

    @router.post("/admin/mentorship/assignments", status_code=201)
    def create_assignment(
        data: MentorshipAssignmentIn,
        user: User = Depends(authenticated_user),
        db: Session = Depends(get_db),
    ):
        if not _is_manager(user):
            raise HTTPException(403, "Administrator or core-team access is required")
        student = db.scalar(select(Student).where(Student.id == data.student_id).with_for_update())
        if not student:
            raise HTTPException(404, "Student not found")
        if not student.user_id:
            raise HTTPException(409, "Student record is not linked to an active login account")
        student_user = db.get(User, student.user_id)
        if not student_user or not student_user.active:
            raise HTTPException(409, "Student login account is inactive or missing")
        mentor = db.scalar(
            select(AlumniMentorProfile).where(AlumniMentorProfile.id == data.mentor_profile_id).with_for_update()
        )
        if not mentor:
            raise HTTPException(404, "Mentor profile not found")
        if mentor.user_id == student.user_id:
            raise HTTPException(400, "A student cannot be assigned to themselves")
        if mentor.approval_status != "Approved":
            raise HTTPException(409, "Mentor profile must be approved before assignment")
        if mentor.mentor_status in {"Inactive", "Temporarily Unavailable"}:
            raise HTTPException(409, f"Cannot assign mentor with status '{mentor.mentor_status}'")
        existing = db.scalar(
            select(MentorshipAssignment).where(
                MentorshipAssignment.student_id == student.id,
                MentorshipAssignment.status.in_(ACTIVE_ASSIGNMENT_STATUSES),
            )
        )
        if existing:
            raise HTTPException(409, "This student already has an active mentorship assignment. Use reassignment instead.")
        load = _current_load(mentor.id, db)
        if load >= mentor.max_students:
            raise HTTPException(409, f"Mentor has reached maximum capacity ({mentor.max_students} students)")
        alumni = db.get(Alumni, mentor.alumni_id)
        match = compute_mentor_match(student, mentor, alumni, load)
        status = "Active" if data.auto_activate else "Pending Confirmation"
        assignment = MentorshipAssignment(
            student_id=student.id,
            student_user_id=student.user_id,
            mentor_profile_id=mentor.id,
            mentor_alumni_id=mentor.alumni_id,
            mentor_user_id=mentor.user_id,
            assigned_by=user.id,
            status=status,
            match_score=match["match_score"],
            match_reasons=match["match_reasons"],
            assignment_note=data.assignment_note or None,
            started_at=datetime.now() if status == "Active" else None,
        )
        db.add(assignment)
        db.flush()
        mentor_user = db.get(User, mentor.user_id)
        if mentor_user:
            student.mentor_name = mentor_user.display_name
        _sync_mentor_capacity_status(mentor, db)
        db.add(
            MentorshipAssignmentHistory(
                assignment_id=assignment.id,
                student_id=student.id,
                previous_mentor_user_id=None,
                new_mentor_user_id=mentor.user_id,
                actor_id=user.id,
                action="assigned",
                reason=data.assignment_note or "Initial mentor assignment",
            )
        )
        _log_activity(
            db, user, "assignment_created",
            f"Assigned {student.full_name} to mentor {mentor_user.display_name if mentor_user else mentor.user_id} ({status}).",
            student_id=student.id, assignment_id=assignment.id,
        )
        _notify(
            db, mentor.user_id, "assignments",
            "Student Assigned to You",
            f"{student.full_name} has been assigned to you ({status}).",
            "Mentorship",
        )
        _notify(
            db, student.user_id, "assignments",
            "Alumni Mentor Assigned",
            f"{mentor_user.display_name if mentor_user else 'An Alumni mentor'} has been assigned as your mentor ({status}).",
            "Mentorship",
        )
        db.commit()
        db.refresh(assignment)
        return _assignment_payload(assignment, db, viewer_role=user.role)

    @router.post("/admin/mentorship/assignments/{assignment_id}/reassign")
    def reassign_student(
        assignment_id: int,
        data: MentorshipReassignIn,
        user: User = Depends(authenticated_user),
        db: Session = Depends(get_db),
    ):
        if not _is_manager(user):
            raise HTTPException(403, "Administrator or core-team access is required")
        old_assignment = db.scalar(
            select(MentorshipAssignment).where(MentorshipAssignment.id == assignment_id).with_for_update()
        )
        if not old_assignment:
            raise HTTPException(404, "Assignment not found")
        if old_assignment.status not in ACTIVE_ASSIGNMENT_STATUSES:
            raise HTTPException(409, "Only active or pending assignments can be reassigned")
        if old_assignment.mentor_profile_id == data.new_mentor_profile_id:
            raise HTTPException(400, "Choose a different mentor for reassignment")
        student = db.get(Student, old_assignment.student_id)
        new_mentor = db.scalar(
            select(AlumniMentorProfile).where(AlumniMentorProfile.id == data.new_mentor_profile_id).with_for_update()
        )
        if not student or not new_mentor:
            raise HTTPException(404, "Student or new mentor not found")
        if new_mentor.user_id == student.user_id:
            raise HTTPException(400, "A student cannot be assigned to themselves")
        if new_mentor.approval_status != "Approved":
            raise HTTPException(409, "New mentor must be approved")
        if new_mentor.mentor_status in {"Inactive", "Temporarily Unavailable"}:
            raise HTTPException(409, f"Cannot assign mentor with status '{new_mentor.mentor_status}'")
        new_load = _current_load(new_mentor.id, db)
        if new_load >= new_mentor.max_students:
            raise HTTPException(409, "New mentor has reached maximum capacity")

        old_mentor = db.get(AlumniMentorProfile, old_assignment.mentor_profile_id)
        old_mentor_user_id = old_assignment.mentor_user_id
        old_assignment.status = "Reassigned"
        old_assignment.ended_at = datetime.now()
        db.flush()
        if old_mentor:
            _sync_mentor_capacity_status(old_mentor, db)

        alumni = db.get(Alumni, new_mentor.alumni_id)
        match = compute_mentor_match(student, new_mentor, alumni, new_load)
        new_status = "Active" if data.auto_activate else "Pending Confirmation"
        new_assignment = MentorshipAssignment(
            student_id=student.id,
            student_user_id=old_assignment.student_user_id,
            mentor_profile_id=new_mentor.id,
            mentor_alumni_id=new_mentor.alumni_id,
            mentor_user_id=new_mentor.user_id,
            assigned_by=user.id,
            status=new_status,
            match_score=match["match_score"],
            match_reasons=match["match_reasons"],
            assignment_note=data.reason,
            started_at=datetime.now() if new_status == "Active" else None,
        )
        db.add(new_assignment)
        db.flush()
        new_mentor_user = db.get(User, new_mentor.user_id)
        if new_mentor_user:
            student.mentor_name = new_mentor_user.display_name
        _sync_mentor_capacity_status(new_mentor, db)
        db.add(
            MentorshipAssignmentHistory(
                assignment_id=new_assignment.id,
                student_id=student.id,
                previous_mentor_user_id=old_mentor_user_id,
                new_mentor_user_id=new_mentor.user_id,
                actor_id=user.id,
                action="reassigned",
                reason=data.reason,
            )
        )
        _log_activity(
            db, user, "assignment_reassigned",
            f"Reassigned {student.full_name} to {new_mentor_user.display_name if new_mentor_user else new_mentor.user_id}. Reason: {data.reason}",
            student_id=student.id, assignment_id=new_assignment.id,
        )
        _notify(db, student.user_id, "assignments", "Mentor Assignment Reassigned", f"Your mentor has been updated to {new_mentor_user.display_name if new_mentor_user else 'a new mentor'}.", "Mentorship")
        _notify(db, new_mentor.user_id, "assignments", "New Student Reassigned to You", f"{student.full_name} has been reassigned to you ({new_status}).", "Mentorship")
        _notify(db, old_mentor_user_id, "assignments", "Student Assignment Reassigned", f"{student.full_name} has been reassigned to another mentor.", "Mentorship")
        db.commit()
        db.refresh(new_assignment)
        return _assignment_payload(new_assignment, db, viewer_role=user.role)

    @router.get("/admin/mentorship/assignments/history")
    def assignment_history(
        student_id: int | None = Query(default=None),
        user: User = Depends(authenticated_user),
        db: Session = Depends(get_db),
    ):
        if not _is_manager(user):
            raise HTTPException(403, "Administrator or core-team access is required")
        stmt = select(MentorshipAssignmentHistory).order_by(MentorshipAssignmentHistory.created_at.desc()).limit(300)
        if student_id:
            stmt = stmt.where(MentorshipAssignmentHistory.student_id == student_id)
        rows = db.scalars(stmt).all()
        out = []
        for r in rows:
            s = db.get(Student, r.student_id)
            prev_u = db.get(User, r.previous_mentor_user_id) if r.previous_mentor_user_id else None
            new_u = db.get(User, r.new_mentor_user_id) if r.new_mentor_user_id else None
            actor = db.get(User, r.actor_id)
            out.append({
                "id": r.id,
                "assignment_id": r.assignment_id,
                "student_id": r.student_id,
                "student_name": s.full_name if s else "",
                "previous_mentor_name": prev_u.display_name if prev_u else "",
                "new_mentor_name": new_u.display_name if new_u else "",
                "actor_name": actor.display_name if actor else "",
                "action": r.action,
                "reason": r.reason or "",
                "created_at": r.created_at,
            })
        return out

    @router.get("/mentorship/assignments")
    def list_assignments(
        status: str = Query(default="", max_length=30),
        user: User = Depends(authenticated_user),
        db: Session = Depends(get_db),
    ):
        stmt = select(MentorshipAssignment).order_by(MentorshipAssignment.updated_at.desc())
        if user.role == "student":
            stmt = stmt.where(MentorshipAssignment.student_user_id == user.id)
        elif user.role == "alumni":
            stmt = stmt.where(MentorshipAssignment.mentor_user_id == user.id)
        elif not _is_manager(user):
            raise HTTPException(403, "Unauthorized")
        if status:
            stmt = stmt.where(MentorshipAssignment.status == status)
        rows = db.scalars(stmt).all()
        return [_assignment_payload(a, db, viewer_role=user.role) for a in rows]

    @router.post("/mentorship/assignments/{assignment_id}/respond")
    def respond_to_assignment(
        assignment_id: int,
        data: MentorAssignmentResponseIn,
        user: User = Depends(authenticated_user),
        db: Session = Depends(get_db),
    ):
        if user.role != "alumni":
            raise HTTPException(403, "Only the assigned mentor can respond to an assignment")
        assignment = db.scalar(
            select(MentorshipAssignment).where(MentorshipAssignment.id == assignment_id).with_for_update()
        )
        if not assignment or assignment.mentor_user_id != user.id:
            raise HTTPException(404, "Assignment not found")
        mentor = db.get(AlumniMentorProfile, assignment.mentor_profile_id)
        if data.decision == "Accept":
            if assignment.status not in {"Pending Confirmation", "Paused"}:
                raise HTTPException(409, f"Cannot accept assignment in status '{assignment.status}'")
            assignment.status = "Active"
            assignment.started_at = assignment.started_at or datetime.now()
            title = "Mentorship Request Accepted"
        elif data.decision == "Decline":
            if assignment.status != "Pending Confirmation":
                raise HTTPException(409, "Only pending assignments can be declined")
            assignment.status = "Declined"
            assignment.ended_at = datetime.now()
            title = "Mentorship Request Rejected"
        elif data.decision == "Pause":
            if assignment.status != "Active":
                raise HTTPException(409, "Only active assignments can be paused")
            assignment.status = "Paused"
            title = "Mentorship Paused"
        else:
            if assignment.status not in {"Active", "Paused"}:
                raise HTTPException(409, "Only active or paused assignments can be completed")
            assignment.status = "Completed"
            assignment.ended_at = datetime.now()
            title = "Mentorship Completed"
        assignment.mentor_response_note = data.note or assignment.mentor_response_note
        db.flush()
        if mentor:
            _sync_mentor_capacity_status(mentor, db)
        db.add(
            MentorshipAssignmentHistory(
                assignment_id=assignment.id,
                student_id=assignment.student_id,
                previous_mentor_user_id=user.id,
                new_mentor_user_id=user.id if data.decision != "Decline" else None,
                actor_id=user.id,
                action=f"mentor_{data.decision.lower()}",
                reason=data.note or None,
            )
        )
        _log_activity(
            db, user, f"assignment_{data.decision.lower()}",
            f"Mentor {user.display_name} selected {data.decision}. {data.note}".strip(),
            student_id=assignment.student_id, assignment_id=assignment.id,
        )
        _notify(
            db, assignment.student_user_id, "assignments",
            title,
            f"Mentor {user.display_name} responded: {data.decision}. {data.note}".strip(),
            "Mentorship",
        )
        db.commit()
        db.refresh(assignment)
        return _assignment_payload(assignment, db, viewer_role=user.role)

    @router.post("/mentorship/reassignment-requests", status_code=201)
    def create_reassignment_request(
        data: ReassignmentRequestIn,
        user: User = Depends(authenticated_user),
        db: Session = Depends(get_db),
    ):
        assignment = db.get(MentorshipAssignment, data.assignment_id)
        if not assignment:
            raise HTTPException(404, "Assignment not found")
        if user.id not in {assignment.student_user_id, assignment.mentor_user_id}:
            raise HTTPException(403, "Only participants of this assignment can request reassignment")
        req = MentorshipReassignmentRequest(
            assignment_id=assignment.id,
            requested_by_user_id=user.id,
            requested_by_role=user.role,
            reason=data.reason,
        )
        db.add(req)
        _log_activity(db, user, "reassignment_requested", f"Reassignment requested: {data.reason}", student_id=assignment.student_id, assignment_id=assignment.id)
        for admin in db.scalars(select(User).where(User.role == "admin", User.active.is_(True))).all():
            _notify(db, admin.id, "assignments", "Reassignment Requested", f"{user.display_name} requested reassignment for assignment #{assignment.id}.", "Mentorship Management")
        db.commit()
        db.refresh(req)
        return {"id": req.id, "status": req.status, "assignment_id": req.assignment_id, "reason": req.reason}

    @router.get("/mentorship/reassignment-requests")
    def list_reassignment_requests(user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
        stmt = select(MentorshipReassignmentRequest).order_by(MentorshipReassignmentRequest.created_at.desc())
        if not _is_manager(user):
            stmt = stmt.where(MentorshipReassignmentRequest.requested_by_user_id == user.id)
        rows = db.scalars(stmt).all()
        out = []
        for r in rows:
            requester = db.get(User, r.requested_by_user_id)
            out.append({
                "id": r.id,
                "assignment_id": r.assignment_id,
                "requested_by_name": requester.display_name if requester else "",
                "requested_by_role": r.requested_by_role,
                "reason": r.reason,
                "status": r.status,
                "review_note": r.review_note or "",
                "created_at": r.created_at,
            })
        return out

    @router.patch("/admin/mentorship/reassignment-requests/{request_id}")
    def review_reassignment_request(
        request_id: int,
        data: ReassignmentReviewIn,
        user: User = Depends(authenticated_user),
        db: Session = Depends(get_db),
    ):
        if not _is_manager(user):
            raise HTTPException(403, "Administrator or core-team access is required")
        req = db.get(MentorshipReassignmentRequest, request_id)
        if not req:
            raise HTTPException(404, "Reassignment request not found")
        req.status = data.status
        req.review_note = data.review_note
        req.reviewed_by = user.id
        _notify(db, req.requested_by_user_id, "assignments", f"Reassignment Request {data.status}", data.review_note or f"Your reassignment request was {data.status}.", "Mentorship")
        db.commit()
        return {"id": req.id, "status": req.status, "review_note": req.review_note}

    # --- 5. Learning Plans & Milestones ---
    @router.get("/mentorship/learning-plans")
    def list_learning_plans(user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
        stmt = select(StudentLearningPlan).order_by(StudentLearningPlan.updated_at.desc())
        if user.role == "student":
            stmt = stmt.where(StudentLearningPlan.student_user_id == user.id)
        elif user.role == "alumni":
            stmt = stmt.where(StudentLearningPlan.mentor_user_id == user.id)
        elif not _is_manager(user):
            raise HTTPException(403, "Unauthorized")
        return [_plan_payload(p, db) for p in db.scalars(stmt).all()]

    @router.post("/mentorship/learning-plans", status_code=201)
    def create_learning_plan(
        data: LearningPlanIn,
        user: User = Depends(authenticated_user),
        db: Session = Depends(get_db),
    ):
        if user.role != "alumni":
            raise HTTPException(403, "Only assigned alumni mentors can create learning plans")
        student = db.get(Student, data.student_id)
        if not student or not student.user_id:
            raise HTTPException(404, "Student not found")
        assignment = _active_assignment_for_pair(db, student.id, user.id)
        if not assignment:
            raise HTTPException(403, "You can only create learning plans for your assigned students")
        plan = StudentLearningPlan(
            assignment_id=assignment.id,
            student_id=student.id,
            student_user_id=student.user_id,
            mentor_user_id=user.id,
            title=data.title,
            objective=data.objective,
            skill_domain=data.skill_domain,
            recommended_technologies=data.recommended_technologies,
            learning_resources=[r.model_dump() for r in data.learning_resources],
            target_completion_date=data.target_completion_date,
            progress_percent=0,
            mentor_notes=data.mentor_notes or None,
            status=data.status,
        )
        db.add(plan)
        db.flush()
        _log_activity(db, user, "learning_plan_created", f"Created learning plan '{plan.title}'.", student_id=student.id, assignment_id=assignment.id)
        _notify(db, student.user_id, "learning_plans", "Learning Plan Created", f"{user.display_name} created your learning plan: {plan.title}.", "Mentorship")
        db.commit()
        db.refresh(plan)
        return _plan_payload(plan, db)

    @router.patch("/mentorship/learning-plans/{plan_id}")
    def update_learning_plan(
        plan_id: int,
        data: LearningPlanUpdateIn,
        user: User = Depends(authenticated_user),
        db: Session = Depends(get_db),
    ):
        plan = db.get(StudentLearningPlan, plan_id)
        if not plan:
            raise HTTPException(404, "Learning plan not found")
        if user.id not in {plan.mentor_user_id, plan.student_user_id} and not _is_manager(user):
            raise HTTPException(403, "Unauthorized")
        updates = data.model_dump(exclude_unset=True)
        if user.role == "student":
            allowed = {"student_notes"}
            for k in list(updates.keys()):
                if k not in allowed:
                    raise HTTPException(403, "Students can only update their own notes on a learning plan")
        if "learning_resources" in updates and updates["learning_resources"] is not None:
            updates["learning_resources"] = [r.model_dump() if hasattr(r, "model_dump") else r for r in updates["learning_resources"]]
        for k, v in updates.items():
            setattr(plan, k, v)
        if updates.get("status") == "Completed":
            _recalculate_plan_progress(plan, db)
            if plan.progress_percent < 100:
                plan.verified_completed_at = None
        db.commit()
        db.refresh(plan)
        return _plan_payload(plan, db)

    @router.post("/mentorship/learning-plans/{plan_id}/milestones", status_code=201)
    def add_milestone(
        plan_id: int,
        data: MilestoneIn,
        user: User = Depends(authenticated_user),
        db: Session = Depends(get_db),
    ):
        plan = db.get(StudentLearningPlan, plan_id)
        if not plan:
            raise HTTPException(404, "Learning plan not found")
        if user.id != plan.mentor_user_id and not _is_manager(user):
            raise HTTPException(403, "Only the assigned mentor can add milestones or tasks")
        milestone = LearningPlanMilestone(
            plan_id=plan.id,
            title=data.title,
            description=data.description or None,
            task_type=data.task_type,
            due_date=data.due_date,
            sort_order=data.sort_order,
        )
        db.add(milestone)
        db.flush()
        _recalculate_plan_progress(plan, db)
        _notify(db, plan.student_user_id, "learning_plans", f"New {data.task_type} Added", f"'{data.title}' was added to {plan.title}.", "Mentorship")
        db.commit()
        db.refresh(plan)
        return _plan_payload(plan, db)

    @router.patch("/mentorship/milestones/{milestone_id}")
    def update_milestone(
        milestone_id: int,
        data: MilestoneUpdateIn,
        user: User = Depends(authenticated_user),
        db: Session = Depends(get_db),
    ):
        milestone = db.get(LearningPlanMilestone, milestone_id)
        if not milestone:
            raise HTTPException(404, "Milestone not found")
        plan = db.get(StudentLearningPlan, milestone.plan_id)
        if not plan or (user.id not in {plan.student_user_id, plan.mentor_user_id} and not _is_manager(user)):
            raise HTTPException(403, "Unauthorized")
        updates = data.model_dump(exclude_unset=True)
        if user.role == "student" and "mentor_feedback" in updates:
            raise HTTPException(403, "Only mentors can add mentor feedback")
        for k, v in updates.items():
            setattr(milestone, k, v)
        if updates.get("status") == "Completed":
            milestone.completed_at = datetime.now()
            _log_activity(db, user, "milestone_completed", f"Completed {milestone.task_type}: {milestone.title}", student_id=plan.student_id, assignment_id=plan.assignment_id)
            target_uid = plan.mentor_user_id if user.id == plan.student_user_id else plan.student_user_id
            _notify(db, target_uid, "learning_plans", "Learning Milestone Completed", f"'{milestone.title}' in {plan.title} was marked completed.", "Mentorship")
        elif "status" in updates:
            milestone.completed_at = None
        db.flush()
        _recalculate_plan_progress(plan, db)
        db.commit()
        db.refresh(plan)
        return _plan_payload(plan, db)

    # --- 6. Mentorship Sessions & Scheduling ---
    @router.get("/mentorship/sessions")
    def list_sessions(
        status: str = Query(default="", max_length=20),
        user: User = Depends(authenticated_user),
        db: Session = Depends(get_db),
    ):
        stmt = select(MentorshipSession).order_by(MentorshipSession.session_date.desc(), MentorshipSession.start_time.desc())
        if user.role == "student":
            stmt = stmt.where(MentorshipSession.student_user_id == user.id)
        elif user.role == "alumni":
            stmt = stmt.where(MentorshipSession.mentor_user_id == user.id)
        elif not _is_manager(user):
            raise HTTPException(403, "Unauthorized")
        if status:
            stmt = stmt.where(MentorshipSession.status == status)
        return [_session_payload(s, db) for s in db.scalars(stmt).all()]

    @router.post("/mentorship/sessions", status_code=201)
    def create_session(
        data: MentorshipSessionIn,
        user: User = Depends(authenticated_user),
        db: Session = Depends(get_db),
    ):
        assignment: MentorshipAssignment | None = None
        if data.assignment_id:
            assignment = db.get(MentorshipAssignment, data.assignment_id)
        elif user.role == "student":
            assignment = db.scalar(
                select(MentorshipAssignment).where(
                    MentorshipAssignment.student_user_id == user.id,
                    MentorshipAssignment.status == "Active",
                )
            )
        elif user.role == "alumni" and data.student_id:
            assignment = _active_assignment_for_pair(db, data.student_id, user.id)
        if not assignment:
            raise HTTPException(404, "Active mentorship assignment not found")
        if user.id not in {assignment.student_user_id, assignment.mentor_user_id}:
            raise HTTPException(403, "Only participants of the mentorship assignment can schedule sessions")
        if assignment.status != "Active":
            raise HTTPException(409, "Mentorship must be Active before scheduling sessions")

        _check_session_conflict(
            db,
            session_date=data.session_date,
            start_time=data.start_time,
            end_time=data.end_time,
            student_user_id=assignment.student_user_id,
            mentor_user_id=assignment.mentor_user_id,
        )
        initial_status = "Scheduled" if user.role == "alumni" else "Requested"
        session = MentorshipSession(
            assignment_id=assignment.id,
            student_id=assignment.student_id,
            student_user_id=assignment.student_user_id,
            mentor_user_id=assignment.mentor_user_id,
            title=data.title,
            session_date=data.session_date,
            start_time=data.start_time,
            end_time=data.end_time,
            session_mode=data.session_mode,
            meeting_location_or_link=data.meeting_location_or_link or None,
            discussion_topics=data.discussion_topics or None,
            status=initial_status,
            requested_by=user.id,
        )
        db.add(session)
        db.flush()
        _log_activity(db, user, "session_requested" if initial_status == "Requested" else "session_scheduled", f"Session '{session.title}' on {session.session_date} ({session.start_time}-{session.end_time}).", student_id=assignment.student_id, assignment_id=assignment.id)
        recipient = assignment.mentor_user_id if user.id == assignment.student_user_id else assignment.student_user_id
        _notify(
            db, recipient, "sessions",
            "Session Requested" if initial_status == "Requested" else "Session Scheduled",
            f"{user.display_name} {'requested' if initial_status == 'Requested' else 'scheduled'} '{session.title}' on {session.session_date} {session.start_time}-{session.end_time}.",
            "Mentorship",
        )
        db.commit()
        db.refresh(session)
        return _session_payload(session, db)

    @router.patch("/mentorship/sessions/{session_id}")
    def update_session(
        session_id: int,
        data: SessionActionIn,
        user: User = Depends(authenticated_user),
        db: Session = Depends(get_db),
    ):
        session = db.get(MentorshipSession, session_id)
        if not session:
            raise HTTPException(404, "Session not found")
        if user.id not in {session.student_user_id, session.mentor_user_id} and not _is_manager(user):
            raise HTTPException(403, "Unauthorized")
        if data.status == "Rescheduled":
            new_date = data.proposed_date or session.session_date
            new_start = data.proposed_start_time or session.start_time
            new_end = data.proposed_end_time or session.end_time
            if new_end <= new_start:
                raise HTTPException(400, "Proposed end time must be after start time")
            _check_session_conflict(
                db,
                session_date=new_date,
                start_time=new_start,
                end_time=new_end,
                student_user_id=session.student_user_id,
                mentor_user_id=session.mentor_user_id,
                exclude_session_id=session.id,
            )
            session.proposed_date = new_date
            session.proposed_start_time = new_start
            session.proposed_end_time = new_end
            session.session_date = new_date
            session.start_time = new_start
            session.end_time = new_end
        if data.meeting_location_or_link is not None:
            session.meeting_location_or_link = data.meeting_location_or_link or None
        if data.session_notes is not None:
            session.session_notes = data.session_notes
        if data.follow_up_actions is not None:
            session.follow_up_actions = data.follow_up_actions
        if data.escalated is not None:
            session.escalated = data.escalated
        if data.escalation_note is not None:
            session.escalation_note = data.escalation_note
        session.status = data.status
        _log_activity(db, user, f"session_{data.status.lower()}", f"Session '{session.title}' updated to {data.status}.", student_id=session.student_id, assignment_id=session.assignment_id)
        for uid in (session.student_user_id, session.mentor_user_id):
            if uid != user.id:
                _notify(db, uid, "sessions", f"Session {data.status}", f"'{session.title}' on {session.session_date} is now {data.status}.", "Mentorship")
        db.commit()
        db.refresh(session)
        return _session_payload(session, db)

    # --- 7. Private Help & Support Requests ---
    @router.post("/mentorship/help-requests", status_code=201)
    def create_help_request(
        data: HelpRequestIn,
        user: User = Depends(authenticated_user),
        db: Session = Depends(get_db),
    ):
        if user.role != "student":
            raise HTTPException(403, "Only students can submit private support requests")
        student = _get_or_create_student(user, db)
        req = StudentHelpRequest(
            student_id=student.id,
            student_user_id=user.id,
            title=data.title,
            category=data.category,
            description=data.description,
            preferred_support_mode=data.preferred_support_mode,
            urgency_level=data.urgency_level,
            status="Submitted",
        )
        db.add(req)
        db.flush()
        _log_activity(db, user, "help_request_submitted", f"Private support request '{req.title}' ({req.category}).", student_id=student.id, help_request_id=req.id, is_private=True)
        for admin in db.scalars(select(User).where(User.role == "admin", User.active.is_(True))).all():
            _notify(db, admin.id, "help_requests", "Student Guidance Request Submitted", f"New private support request ({req.category}, {req.urgency_level} urgency).", "Mentorship Management")
        db.commit()
        db.refresh(req)
        return _help_request_payload(req, db)

    @router.get("/mentorship/help-requests")
    def list_help_requests(
        status: str = Query(default="", max_length=30),
        category: str = Query(default="", max_length=80),
        urgency: str = Query(default="", max_length=20),
        user: User = Depends(authenticated_user),
        db: Session = Depends(get_db),
    ):
        stmt = select(StudentHelpRequest).order_by(StudentHelpRequest.updated_at.desc())
        if user.role == "student":
            stmt = stmt.where(StudentHelpRequest.student_user_id == user.id)
        elif user.role == "alumni":
            stmt = stmt.where(StudentHelpRequest.assigned_mentor_user_id == user.id)
        elif not _is_manager(user):
            raise HTTPException(403, "Unauthorized")
        if status:
            stmt = stmt.where(StudentHelpRequest.status == status)
        if category:
            stmt = stmt.where(StudentHelpRequest.category == category)
        if urgency:
            stmt = stmt.where(StudentHelpRequest.urgency_level == urgency)
        return [_help_request_payload(r, db) for r in db.scalars(stmt).all()]

    @router.post("/mentorship/help-requests/{request_id}/attachments", status_code=201)
    async def upload_help_attachment(
        request_id: int,
        file: UploadFile = File(...),
        user: User = Depends(authenticated_user),
        db: Session = Depends(get_db),
    ):
        req = db.get(StudentHelpRequest, request_id)
        if not req or not _can_access_help_request(req, user):
            raise HTTPException(404, "Help request not found")
        filename = os.path.basename(file.filename or "").replace("\\", "/").split("/")[-1]
        ext = os.path.splitext(filename)[1].lower()
        if ext not in ALLOWED_HELP_ATTACHMENTS:
            raise HTTPException(415, "Unsupported file type (allowed: PNG, JPG, WEBP, PDF, DOC, DOCX)")
        raw = await file.read(5 * 1024 * 1024 + 1)
        if not raw:
            raise HTTPException(400, "Uploaded file is empty")
        if len(raw) > 5 * 1024 * 1024:
            raise HTTPException(413, "Attachments must be 5 MB or smaller")
        if not any(raw.startswith(sig) for sig in ALLOWED_HELP_ATTACHMENTS[ext]):
            raise HTTPException(415, "File content does not match its extension")
        safe_name = "".join(c for c in filename if c.isalnum() or c in "._- ")[:180] or f"attachment{ext}"
        att = StudentHelpRequestAttachment(
            help_request_id=req.id,
            file_name=safe_name,
            content_type=HELP_CONTENT_TYPES[ext],
            file_data=raw,
            uploaded_by=user.id,
        )
        db.add(att)
        db.commit()
        db.refresh(att)
        return {"id": att.id, "file_name": att.file_name, "download_url": f"/api/mentorship/help-requests/{req.id}/attachments/{att.id}"}

    @router.get("/mentorship/help-requests/{request_id}/attachments/{attachment_id}")
    def download_help_attachment(
        request_id: int,
        attachment_id: int,
        user: User = Depends(authenticated_user),
        db: Session = Depends(get_db),
    ):
        req = db.get(StudentHelpRequest, request_id)
        if not req or not _can_access_help_request(req, user):
            raise HTTPException(404, "Help request not found")
        att = db.scalar(
            select(StudentHelpRequestAttachment).where(
                StudentHelpRequestAttachment.id == attachment_id,
                StudentHelpRequestAttachment.help_request_id == req.id,
            )
        )
        if not att:
            raise HTTPException(404, "Attachment not found")
        return Response(
            content=att.file_data,
            media_type=att.content_type,
            headers={
                "Content-Disposition": f'attachment; filename="{sanitize_filename(att.file_name, fallback="attachment")}"',
                "Cache-Control": "private, no-store",
                "X-Content-Type-Options": "nosniff",
            },
        )

    @router.patch("/admin/mentorship/help-requests/{request_id}")
    def admin_update_help_request(
        request_id: int,
        data: HelpRequestAdminUpdateIn,
        user: User = Depends(authenticated_user),
        db: Session = Depends(get_db),
    ):
        if not _is_manager(user):
            raise HTTPException(403, "Administrator or core-team access is required")
        req = db.get(StudentHelpRequest, request_id)
        if not req:
            raise HTTPException(404, "Help request not found")
        if data.assigned_mentor_user_id is not None:
            mentor = db.scalar(
                select(AlumniMentorProfile).where(
                    AlumniMentorProfile.user_id == data.assigned_mentor_user_id,
                    AlumniMentorProfile.approval_status == "Approved",
                )
            )
            if not mentor:
                raise HTTPException(404, "Approved mentor not found")
            req.assigned_mentor_user_id = mentor.user_id
            if not data.status:
                req.status = "Assigned"
            _notify(db, mentor.user_id, "help_requests", "Support Request Assigned", f"You were assigned private request: {req.title}.", "Mentorship")
        if data.status is not None:
            req.status = data.status
        if data.escalated is not None:
            req.escalated = data.escalated
        if data.resolution_note is not None:
            req.resolution_note = data.resolution_note
        _log_activity(db, user, "help_request_updated", f"Updated help request #{req.id} to status '{req.status}'.", student_id=req.student_id, help_request_id=req.id, is_private=True)
        if req.status in {"Resolved", "Closed"}:
            _notify(db, req.student_user_id, "help_requests", "Help Request Resolved", f"Your private request '{req.title}' is now {req.status}.", "Mentorship")
        db.commit()
        db.refresh(req)
        return _help_request_payload(req, db)

    @router.patch("/mentorship/help-requests/{request_id}/respond")
    def mentor_respond_help_request(
        request_id: int,
        data: HelpRequestMentorResponseIn,
        user: User = Depends(authenticated_user),
        db: Session = Depends(get_db),
    ):
        req = db.get(StudentHelpRequest, request_id)
        if not req or req.assigned_mentor_user_id != user.id:
            raise HTTPException(403, "Only the assigned mentor can respond to this request")
        req.status = data.status
        req.resolution_note = data.resolution_note
        _log_activity(db, user, "help_request_response", f"Mentor responded on help request #{req.id} ({data.status}).", student_id=req.student_id, help_request_id=req.id, is_private=True)
        _notify(db, req.student_user_id, "help_requests", "Mentor Response Received", f"{user.display_name} responded to '{req.title}' ({data.status}).", "Mentorship")
        db.commit()
        db.refresh(req)
        return _help_request_payload(req, db)

    @router.patch("/mentorship/help-requests/{request_id}/feedback")
    def student_feedback_help_request(
        request_id: int,
        data: HelpRequestStudentFeedbackIn,
        user: User = Depends(authenticated_user),
        db: Session = Depends(get_db),
    ):
        req = db.get(StudentHelpRequest, request_id)
        if not req or req.student_user_id != user.id:
            raise HTTPException(403, "Only the student who created this request can add feedback")
        req.student_feedback = data.student_feedback
        db.commit()
        db.refresh(req)
        return _help_request_payload(req, db)

    # --- 8. Private Discussion Threads & Messages ---
    @router.post("/mentorship/threads", status_code=201)
    def create_thread(
        data: ThreadIn,
        user: User = Depends(authenticated_user),
        db: Session = Depends(get_db),
    ):
        student_user_id: int
        mentor_user_id: int | None
        student_id: int | None = None
        if data.assignment_id:
            assignment = db.get(MentorshipAssignment, data.assignment_id)
            if not assignment or user.id not in {assignment.student_user_id, assignment.mentor_user_id}:
                raise HTTPException(403, "Unauthorized access to assignment thread")
            student_user_id = assignment.student_user_id
            mentor_user_id = assignment.mentor_user_id
            student_id = assignment.student_id
        elif data.help_request_id:
            req = db.get(StudentHelpRequest, data.help_request_id)
            if not req or not _can_access_help_request(req, user):
                raise HTTPException(403, "Unauthorized access to help request thread")
            student_user_id = req.student_user_id
            mentor_user_id = req.assigned_mentor_user_id
            student_id = req.student_id
        else:
            raise HTTPException(400, "Link a thread to an assignment_id or help_request_id")

        thread = MentorshipDiscussionThread(
            assignment_id=data.assignment_id,
            help_request_id=data.help_request_id,
            student_user_id=student_user_id,
            mentor_user_id=mentor_user_id,
            subject=data.subject,
        )
        db.add(thread)
        db.flush()
        msg = MentorshipMessage(
            thread_id=thread.id,
            sender_user_id=user.id,
            sender_role=user.role,
            message_type=data.message_type,
            body=data.initial_message,
            is_read_by_student=user.id == student_user_id,
            is_read_by_mentor=user.id == mentor_user_id,
            is_read_by_admin=_is_manager(user),
        )
        db.add(msg)
        recipient = mentor_user_id if user.id == student_user_id else student_user_id
        if recipient:
            _notify(db, recipient, "messages", "New Mentorship Message", f"{user.display_name} started thread: {thread.subject}.", "Mentorship")
        _log_activity(db, user, "thread_created", f"Started private discussion thread: {thread.subject}.", student_id=student_id, assignment_id=data.assignment_id, help_request_id=data.help_request_id, is_private=True)
        db.commit()
        db.refresh(thread)
        return {"id": thread.id, "subject": thread.subject, "assignment_id": thread.assignment_id, "help_request_id": thread.help_request_id}

    @router.get("/mentorship/threads")
    def list_threads(user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
        stmt = select(MentorshipDiscussionThread).order_by(MentorshipDiscussionThread.updated_at.desc())
        if user.role == "student":
            stmt = stmt.where(MentorshipDiscussionThread.student_user_id == user.id)
        elif user.role == "alumni":
            stmt = stmt.where(MentorshipDiscussionThread.mentor_user_id == user.id)
        elif not _is_manager(user):
            raise HTTPException(403, "Unauthorized")
        rows = db.scalars(stmt).all()
        out = []
        for t in rows:
            s_user = db.get(User, t.student_user_id)
            m_user = db.get(User, t.mentor_user_id) if t.mentor_user_id else None
            msg_count = int(db.scalar(select(func.count(MentorshipMessage.id)).where(MentorshipMessage.thread_id == t.id)) or 0)
            unread = 0
            if user.role == "student":
                unread = int(db.scalar(select(func.count(MentorshipMessage.id)).where(MentorshipMessage.thread_id == t.id, MentorshipMessage.is_read_by_student.is_(False))) or 0)
            elif user.role == "alumni":
                unread = int(db.scalar(select(func.count(MentorshipMessage.id)).where(MentorshipMessage.thread_id == t.id, MentorshipMessage.is_read_by_mentor.is_(False))) or 0)
            is_escalated = False
            if t.help_request_id:
                hr = db.get(StudentHelpRequest, t.help_request_id)
                is_escalated = bool(hr and hr.escalated)
            out.append({
                "id": t.id,
                "assignment_id": t.assignment_id,
                "help_request_id": t.help_request_id,
                "subject": t.subject,
                "student_name": s_user.display_name if s_user else "",
                "mentor_name": m_user.display_name if m_user else "",
                "message_count": msg_count,
                "unread_count": unread,
                "is_escalated": is_escalated,
                "updated_at": t.updated_at,
            })
        return out

    @router.get("/mentorship/threads/{thread_id}/messages")
    def get_thread_messages(
        thread_id: int,
        escalation_reason: str = Query(default="", max_length=500),
        user: User = Depends(authenticated_user),
        db: Session = Depends(get_db),
    ):
        thread = db.get(MentorshipDiscussionThread, thread_id)
        if not thread:
            raise HTTPException(404, "Thread not found")
        is_participant = user.id in {thread.student_user_id, thread.mentor_user_id}
        if not is_participant:
            if not _is_manager(user):
                raise HTTPException(403, "You are not authorized to read this private discussion")
            escalated = False
            if thread.help_request_id:
                hr = db.get(StudentHelpRequest, thread.help_request_id)
                escalated = bool(hr and hr.escalated)
            if not escalated and len(escalation_reason.strip()) < 5:
                raise HTTPException(
                    403,
                    "Private discussion content is restricted. Escalate the request or provide an audited escalation_reason (min 5 chars).",
                )
            _log_activity(
                db, user, "admin_escalation_thread_read",
                f"Audited read of private thread #{thread.id}. Reason: {escalation_reason.strip() or 'Escalated help request'}",
                assignment_id=thread.assignment_id, help_request_id=thread.help_request_id, is_private=True,
            )

        messages = db.scalars(
            select(MentorshipMessage)
            .where(MentorshipMessage.thread_id == thread.id)
            .order_by(MentorshipMessage.created_at.asc())
        ).all()
        for m in messages:
            if user.id == thread.student_user_id:
                m.is_read_by_student = True
            elif user.id == thread.mentor_user_id:
                m.is_read_by_mentor = True
            elif _is_manager(user):
                m.is_read_by_admin = True
        db.commit()
        return [
            {
                "id": m.id,
                "thread_id": m.thread_id,
                "sender_user_id": m.sender_user_id,
                "sender_name": (db.get(User, m.sender_user_id).display_name if db.get(User, m.sender_user_id) else ""),
                "sender_role": m.sender_role,
                "message_type": m.message_type,
                "body": m.body,
                "created_at": m.created_at,
            }
            for m in messages
        ]

    @router.post("/mentorship/threads/{thread_id}/messages", status_code=201)
    def post_thread_message(
        thread_id: int,
        data: MessageIn,
        user: User = Depends(authenticated_user),
        db: Session = Depends(get_db),
    ):
        thread = db.get(MentorshipDiscussionThread, thread_id)
        if not thread:
            raise HTTPException(404, "Thread not found")
        if user.id not in {thread.student_user_id, thread.mentor_user_id} and not _is_manager(user):
            raise HTTPException(403, "Unauthorized to post in this private thread")
        msg = MentorshipMessage(
            thread_id=thread.id,
            sender_user_id=user.id,
            sender_role=user.role,
            message_type=data.message_type,
            body=data.body,
            is_read_by_student=user.id == thread.student_user_id,
            is_read_by_mentor=user.id == thread.mentor_user_id,
            is_read_by_admin=_is_manager(user),
        )
        thread.updated_at = datetime.now()
        db.add(msg)
        for uid in (thread.student_user_id, thread.mentor_user_id):
            if uid and uid != user.id:
                _notify(db, uid, "messages", "New Mentorship Message", f"{user.display_name} replied in '{thread.subject}'.", "Mentorship")
        db.commit()
        db.refresh(msg)
        return {
            "id": msg.id,
            "thread_id": msg.thread_id,
            "sender_user_id": msg.sender_user_id,
            "sender_name": user.display_name,
            "sender_role": msg.sender_role,
            "message_type": msg.message_type,
            "body": msg.body,
            "created_at": msg.created_at,
        }

    @router.get("/mentorship/activity-logs")
    def list_activity_logs(user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
        stmt = select(MentorshipActivityLog).order_by(MentorshipActivityLog.created_at.desc()).limit(100)
        if user.role == "student":
            student = _get_or_create_student(user, db)
            stmt = stmt.where(MentorshipActivityLog.student_id == student.id)
        elif user.role == "alumni":
            assigned_ids = db.scalars(
                select(MentorshipAssignment.student_id).where(MentorshipAssignment.mentor_user_id == user.id)
            ).all()
            stmt = stmt.where(
                or_(
                    MentorshipActivityLog.actor_user_id == user.id,
                    MentorshipActivityLog.student_id.in_(assigned_ids or [-1]),
                )
            )
        elif not _is_manager(user):
            raise HTTPException(403, "Unauthorized")
        rows = db.scalars(stmt).all()
        return [
            {
                "id": r.id,
                "action": r.action,
                "summary": r.summary,
                "actor_role": r.actor_role,
                "is_private": r.is_private,
                "created_at": r.created_at,
            }
            for r in rows
        ]

    # --- 9. Mentorship Feedback & Evaluation ---
    @router.post("/mentorship/feedback", status_code=201)
    def submit_mentorship_feedback(
        data: MentorshipFeedbackIn,
        user: User = Depends(authenticated_user),
        db: Session = Depends(get_db),
    ):
        subject_user_id: int | None = None
        if data.assignment_id:
            assignment = db.get(MentorshipAssignment, data.assignment_id)
            if not assignment or user.id not in {assignment.student_user_id, assignment.mentor_user_id}:
                raise HTTPException(403, "Unauthorized to submit feedback for this assignment")
            subject_user_id = assignment.mentor_user_id if user.id == assignment.student_user_id else assignment.student_user_id
        elif data.session_id:
            session = db.get(MentorshipSession, data.session_id)
            if not session or user.id not in {session.student_user_id, session.mentor_user_id}:
                raise HTTPException(403, "Unauthorized to submit feedback for this session")
            subject_user_id = session.mentor_user_id if user.id == session.student_user_id else session.student_user_id
        elif data.help_request_id:
            hr = db.get(StudentHelpRequest, data.help_request_id)
            if not hr or not _can_access_help_request(hr, user) or not hr.assigned_mentor_user_id:
                raise HTTPException(403, "Unauthorized to submit feedback for this help request")
            subject_user_id = hr.assigned_mentor_user_id if user.id == hr.student_user_id else hr.student_user_id
        else:
            raise HTTPException(400, "Link feedback to an assignment_id, session_id, or help_request_id")

        scores = [int(v) for v in data.ratings.values()]
        avg = round(sum(scores) / len(scores), 2)
        fb = MentorshipFeedback(
            assignment_id=data.assignment_id,
            session_id=data.session_id,
            plan_id=data.plan_id,
            help_request_id=data.help_request_id,
            author_user_id=user.id,
            author_role=user.role,
            subject_user_id=subject_user_id,
            ratings=data.ratings,
            average_rating=avg,
            suggestions=data.suggestions or None,
            is_anonymous=data.is_anonymous,
        )
        db.add(fb)
        _notify(db, subject_user_id, "feedback", "Mentorship Feedback Submitted", "New mentorship feedback has been recorded.", "Mentorship")
        db.commit()
        db.refresh(fb)
        return {"id": fb.id, "average_rating": fb.average_rating, "created_at": fb.created_at}

    @router.get("/mentorship/feedback")
    def list_mentorship_feedback(user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
        stmt = select(MentorshipFeedback).order_by(MentorshipFeedback.created_at.desc())
        if not _is_manager(user):
            stmt = stmt.where(
                or_(
                    MentorshipFeedback.author_user_id == user.id,
                    MentorshipFeedback.subject_user_id == user.id,
                )
            )
        rows = db.scalars(stmt).all()
        out = []
        for f in rows:
            author = db.get(User, f.author_user_id)
            subject = db.get(User, f.subject_user_id)
            hide_author = f.is_anonymous and f.author_user_id != user.id
            out.append({
                "id": f.id,
                "assignment_id": f.assignment_id,
                "session_id": f.session_id,
                "author_name": "Anonymous" if hide_author else (author.display_name if author else ""),
                "author_role": f.author_role,
                "subject_name": subject.display_name if subject else "",
                "ratings": f.ratings,
                "average_rating": f.average_rating,
                "suggestions": f.suggestions or "",
                "is_anonymous": f.is_anonymous,
                "created_at": f.created_at,
            })
        return out

    # --- 10. Impact Analytics (Real DB Metrics) ---
    @router.get("/admin/mentorship/analytics")
    def mentorship_analytics(
        academic_year: str = Query(default=""),
        department: str = Query(default=""),
        zone: str = Query(default=""),
        mentor_domain: str = Query(default=""),
        student_domain: str = Query(default=""),
        assignment_status: str = Query(default=""),
        mentorship_status: str = Query(default=""),
        user: User = Depends(authenticated_user),
        db: Session = Depends(get_db),
    ):
        if not _is_manager(user):
            raise HTTPException(403, "Administrator or core-team access is required")
        mentors = db.scalars(select(AlumniMentorProfile)).all()
        if mentor_domain:
            mentors = [m for m in mentors if mentor_domain.casefold() in (m.professional_domain or "").casefold()]
        active_mentors = sum(1 for m in mentors if m.approval_status == "Approved" and m.mentor_status in {"Active", "Full Capacity"})
        available_mentors = sum(1 for m in mentors if m.approval_status == "Approved" and m.mentor_status == "Available")
        total_capacity = sum(m.max_students for m in mentors if m.approval_status == "Approved" and m.mentor_status != "Inactive")

        assignments = db.scalars(select(MentorshipAssignment)).all()
        filtered_assignments = []
        for a in assignments:
            if assignment_status and a.status != assignment_status:
                continue
            if mentorship_status and a.status != mentorship_status:
                continue
            s = db.get(Student, a.student_id)
            if academic_year and (not s or (s.academic_year or "") != academic_year):
                continue
            if department and (not s or department.casefold() not in (s.department or s.course or "").casefold()):
                continue
            if zone and (not s or zone.casefold() not in (s.zone_name or "").casefold()):
                continue
            if student_domain and (not s or student_domain.casefold() not in (s.applied_domain or "").casefold()):
                continue
            if mentor_domain:
                mp = db.get(AlumniMentorProfile, a.mentor_profile_id)
                if not mp or mentor_domain.casefold() not in (mp.professional_domain or "").casefold():
                    continue
            filtered_assignments.append(a)

        active_rels = sum(1 for a in filtered_assignments if a.status == "Active")
        completed_rels = sum(1 for a in filtered_assignments if a.status == "Completed")
        pending_assignments = sum(1 for a in filtered_assignments if a.status == "Pending Confirmation")
        students_assigned = len({a.student_id for a in filtered_assignments if a.status in ACTIVE_ASSIGNMENT_STATUSES})
        used_capacity = sum(1 for a in assignments if a.status in ACTIVE_ASSIGNMENT_STATUSES)
        utilization_pct = round(used_capacity * 100 / total_capacity) if total_capacity else 0

        unresolved_help = int(db.scalar(select(func.count(StudentHelpRequest.id)).where(StudentHelpRequest.status.notin_(("Resolved", "Closed")))) or 0)
        completed_sessions = int(db.scalar(select(func.count(MentorshipSession.id)).where(MentorshipSession.status == "Completed")) or 0)
        plans_created = int(db.scalar(select(func.count(StudentLearningPlan.id))) or 0)
        verified_plans = int(db.scalar(select(func.count(StudentLearningPlan.id)).where(StudentLearningPlan.status == "Completed", StudentLearningPlan.verified_completed_at.is_not(None))) or 0)
        avg_satisfaction = db.scalar(select(func.avg(MentorshipFeedback.average_rating)))
        feedback_count = int(db.scalar(select(func.count(MentorshipFeedback.id))) or 0)
        total_students = int(db.scalar(select(func.count(Student.id))) or 0)
        participation_pct = round(students_assigned * 100 / total_students) if total_students else 0

        return {
            "active_mentors": active_mentors,
            "available_mentors": available_mentors,
            "total_approved_mentors": sum(1 for m in mentors if m.approval_status == "Approved"),
            "pending_mentor_approvals": sum(1 for m in mentors if m.approval_status == "Pending"),
            "students_assigned": students_assigned,
            "total_students": total_students,
            "student_participation_percent": participation_pct,
            "active_relationships": active_rels,
            "completed_relationships": completed_rels,
            "pending_assignments": pending_assignments,
            "unresolved_support_requests": unresolved_help,
            "completed_sessions": completed_sessions,
            "learning_plans_created": plans_created,
            "verified_completed_learning_plans": verified_plans,
            "total_capacity": total_capacity,
            "used_capacity": used_capacity,
            "capacity_utilization_percent": utilization_pct,
            "average_satisfaction": round(float(avg_satisfaction), 2) if avg_satisfaction is not None else None,
            "feedback_count": feedback_count,
        }

    # --- 11. Verified Alumni Mentor Recognition ---
    @router.post("/admin/mentorship/recognitions", status_code=201)
    def nominate_mentor_recognition(
        data: MentorRecognitionIn,
        user: User = Depends(authenticated_user),
        db: Session = Depends(get_db),
    ):
        if not _is_manager(user):
            raise HTTPException(403, "Administrator or core-team access is required")
        mentor = db.get(AlumniMentorProfile, data.mentor_profile_id)
        if not mentor:
            raise HTTPException(404, "Mentor profile not found")
        stats = _verified_mentor_stats(mentor.user_id, db)
        if sum(stats.values()) == 0:
            raise HTTPException(409, "Recognition requires at least one verified mentorship contribution (completed session, verified plan, or active/completed student assignment).")
        rec = MentorRecognition(
            mentor_profile_id=mentor.id,
            mentor_user_id=mentor.user_id,
            badge_title=data.badge_title,
            reason=data.reason,
            **stats,
            status="Pending",
            nominated_by=user.id,
        )
        db.add(rec)
        try:
            db.commit()
        except IntegrityError as exc:
            db.rollback()
            raise HTTPException(409, "This mentor already has a recognition record for this badge") from exc
        db.refresh(rec)
        return {"id": rec.id, "badge_title": rec.badge_title, "status": rec.status, **stats}

    @router.get("/mentorship/recognitions")
    def list_recognitions(user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
        stmt = select(MentorRecognition).order_by(MentorRecognition.created_at.desc())
        if not _is_manager(user):
            stmt = stmt.where(
                or_(
                    MentorRecognition.status == "Approved",
                    MentorRecognition.mentor_user_id == user.id,
                )
            )
        rows = db.scalars(stmt).all()
        out = []
        for r in rows:
            mu = db.get(User, r.mentor_user_id)
            out.append({
                "id": r.id,
                "mentor_profile_id": r.mentor_profile_id,
                "mentor_user_id": r.mentor_user_id,
                "mentor_name": mu.display_name if mu else "",
                "badge_title": r.badge_title,
                "reason": r.reason,
                "verified_sessions_count": r.verified_sessions_count,
                "verified_plans_count": r.verified_plans_count,
                "verified_students_count": r.verified_students_count,
                "status": r.status,
                "approved_at": r.approved_at,
                "created_at": r.created_at,
            })
        return out

    @router.patch("/admin/mentorship/recognitions/{recognition_id}")
    def decide_recognition(
        recognition_id: int,
        data: MentorRecognitionDecisionIn,
        user: User = Depends(authenticated_user),
        db: Session = Depends(get_db),
    ):
        if user.role != "admin":
            raise HTTPException(403, "Only administrators can approve or revoke mentorship recognitions")
        rec = db.get(MentorRecognition, recognition_id)
        if not rec:
            raise HTTPException(404, "Recognition record not found")
        rec.status = data.status
        if data.status == "Approved":
            rec.approved_by = user.id
            rec.approved_at = datetime.now()
            _notify(db, rec.mentor_user_id, "feedback", "Mentorship Recognition Approved", f"You earned the '{rec.badge_title}' recognition badge!", "Mentorship")
        db.commit()
        return {"id": rec.id, "badge_title": rec.badge_title, "status": rec.status}

    return router


# --- Merged from lifecycle.py ---
import csv
import io
import re
from collections import Counter
from datetime import datetime
from types import SimpleNamespace
from typing import Any, Callable

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from sqlalchemy import func, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .college_zone_allocation import build_college_zone_plan
from .database import get_db
from .models import (
    AlumniAnchorAssignment,
    AlumniZoneLink,
    AnchorAssignmentHistory,
    BackupMetadata,
    DataCorrectionRequest,
    LifecycleAuditLog,
    MaatramZone,
    ZoneAssignmentHistory,
)
from .schemas import (
    AnchorAssignIn,
    AnchorNoteIn,
    AnchorStatusIn,
    DataCorrectionIn,
    DataCorrectionReviewIn,
    CollegeZoneAllocationApplyIn,
    ZoneIn,
    ZoneMemberAssignIn,
    ZoneUpdateIn,
)
from .models import (
    AlumniMentorProfile,
    MentorshipAssignment,
    MentorshipAssignmentHistory,
    MentorshipSession,
)
from .models import (
    Alumni,
    AlumniCareerDevelopment,
    AlumniConversionHistory,
    AlumniMembership,
    AlumniProfessionalProfile,
    AlumniSpecialTeam,
    AlumniTimelineEvent,
    AlumniVolunteerBadge,
    AlumniVolunteerProfile,
    ContributionRecord,
    EventRegistration,
    InAppNotification,
    SpecialTeamMember,
    Student,
    User,
)

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
SAFE_STUDENT_CORRECTION_FIELDS = {
    "full_name", "phone", "email", "college", "department", "course",
    "academic_year", "passed_out_year", "skills", "zone_name", "current_cgpa",
}
SAFE_ALUMNI_CORRECTION_FIELDS = {
    "full_name", "batch", "department", "passing_year", "phone",
    "personal_email", "current_city", "current_company", "job_title", "career_status",
}


def _audit(
    db: Session,
    actor: User,
    action: str,
    entity_type: str,
    entity_id: int | None = None,
    details: dict[str, Any] | None = None,
) -> None:
    db.add(
        LifecycleAuditLog(
            actor_user_id=actor.id,
            actor_role=actor.role,
            action=action[:80],
            entity_type=entity_type[:60],
            entity_id=entity_id,
            details=details or {},
        )
    )


def _alumni_profile_completion(alumni: Alumni, prof: AlumniProfessionalProfile | None) -> int:
    checks = [
        bool((alumni.full_name or "").strip()),
        bool((alumni.department or "").strip()),
        bool((alumni.passing_year or "").strip()),
        bool((alumni.current_city or "").strip()),
        bool((alumni.career_status or "").strip()),
        bool(alumni.profile_photo_data),
        bool(prof and (prof.current_company or "").strip()),
        bool(prof and (prof.designation or "").strip()),
        bool(prof and (prof.industry or "").strip()),
        bool(prof and (prof.professional_skills or [])),
        bool((alumni.linkedin_profile or "").strip()),
        bool(prof and prof.resume_data),
    ]
    return round(sum(checks) * 100 / len(checks))


def _student_lifecycle_stage(student: Student | None, user: User | None) -> str:
    if user and not user.active:
        return "Inactive"
    if user and user.role == "alumni":
        return "Alumni"
    if not student:
        return "Alumni" if (user and user.role == "alumni") else "Inactive"
    if student.alumni_conversion_status == "Converted":
        return "Alumni"
    if student.alumni_conversion_status == "Pending" and student.course_completion_status == "Completed":
        return "Alumni Verification Pending" if not student.course_completion_verified else "Alumni Conversion Requested"
    if student.course_completion_status == "Completed":
        return "Course Completed"
    app_status = (student.application_status or "").strip().lower()
    if app_status == "approved":
        return "Active Student" if (student.college or student.registration_number) else "Approved"
    if app_status in {"waiting list", "pending", "under review"}:
        return "Application Under Review"
    return "Applicant"


def _can_view_alumni_in_directory(alumni: Alumni, viewer: User) -> bool:
    if _is_manager(viewer):
        return True
    if alumni.user_id == viewer.id:
        return True
    if viewer.role == "alumni":
        return alumni.profile_visibility == "Public to Alumni Community"
    if viewer.role == "student":
        return alumni.profile_visibility == "Public to Alumni Community"
    return False


def _alumni_zone_name(alumni: Alumni, student: Student | None, db: Session) -> str:
    link = db.scalar(select(AlumniZoneLink).where(AlumniZoneLink.alumni_id == alumni.id))
    if link:
        zone = db.get(MaatramZone, link.zone_id)
        if zone:
            return zone.name
    return (student.zone_name if student else "") or ""


def _alumni_directory_entry(alumni: Alumni, viewer: User, db: Session) -> dict[str, Any]:
    prof = db.scalar(select(AlumniProfessionalProfile).where(AlumniProfessionalProfile.alumni_id == alumni.id))
    student = db.get(Student, alumni.student_id) if alumni.student_id else None
    account = db.get(User, alumni.user_id) if alumni.user_id else None
    membership = db.scalar(select(AlumniMembership).where(AlumniMembership.user_id == alumni.user_id)) if alumni.user_id else None
    mentor = db.scalar(select(AlumniMentorProfile).where(AlumniMentorProfile.alumni_id == alumni.id))
    vol_prof = db.scalar(select(AlumniVolunteerProfile).where(AlumniVolunteerProfile.alumni_id == alumni.id))
    career = db.scalar(select(AlumniCareerDevelopment).where(AlumniCareerDevelopment.alumni_id == alumni.id))
    team_names: list[str] = []
    contributions_count = 0
    contribution_types: list[str] = []
    badges: list[str] = []
    if alumni.user_id:
        team_ids = db.scalars(
            select(SpecialTeamMember.team_id).where(
                SpecialTeamMember.user_id == alumni.user_id,
                SpecialTeamMember.status == "Active",
            )
        ).all()
        if team_ids:
            team_names = list(db.scalars(select(AlumniSpecialTeam.name).where(AlumniSpecialTeam.id.in_(team_ids))).all())
        verified_contribs = db.scalars(
            select(ContributionRecord).where(
                ContributionRecord.user_id == alumni.user_id,
                ContributionRecord.status == "Verified",
            )
        ).all()
        contributions_count = len(verified_contribs)
        contribution_types = sorted({c.contribution_type for c in verified_contribs})
        badges = list(
            db.scalars(
                select(AlumniVolunteerBadge.badge_type).where(AlumniVolunteerBadge.user_id == alumni.user_id)
            ).all()
        )
    zone_name = _alumni_zone_name(alumni, student, db)
    skills = list(prof.professional_skills or []) if prof else []
    career_interests = list(career.career_goals or []) if (career and _is_manager(viewer)) else []
    is_active = bool(account.active) if account else True
    approved_mentor = mentor if (mentor and mentor.approval_status == "Approved") else None

    entry: dict[str, Any] = {
        "alumni_id": alumni.id,
        "user_id": alumni.user_id,
        "full_name": alumni.full_name,
        "profile_photo_url": f"/api/alumni/{alumni.id}/photo" if alumni.profile_photo_data else "",
        "department": alumni.department or (student.department if student else "") or "",
        "graduation_year": alumni.passing_year or (student.passed_out_year if student else "") or "",
        "batch": alumni.batch or "",
        "zone": zone_name,
        "current_company": (prof.current_company if prof else None) or alumni.current_company or "",
        "designation": (prof.designation if prof else None) or alumni.job_title or "",
        "professional_domain": (prof.industry if prof else "") or "",
        "work_location": (prof.work_location if prof else None) or alumni.work_location or alumni.current_city or "",
        "skills": skills,
        "career_status": alumni.career_status or "",
        "career_interests": career_interests,
        "mentor_available": bool(approved_mentor and approved_mentor.mentor_status in {"Available", "Active"}),
        "mentor_status": approved_mentor.mentor_status if approved_mentor else "",
        "mentor_expertise": list(approved_mentor.mentorship_expertise or []) if approved_mentor else [],
        "special_teams": team_names,
        "volunteering_interests": list(vol_prof.interests or []) if vol_prof else [],
        "available_for_volunteering": bool(vol_prof and vol_prof.interests),
        "verified_contributions_count": contributions_count,
        "contribution_types": contribution_types,
        "volunteer_badges": badges,
        "membership_status": membership.membership_status if membership else "Not Joined",
        "profile_completion_percent": _alumni_profile_completion(alumni, prof),
        "is_active": is_active,
        "is_verified_alumni": bool(membership and membership.membership_status == "Active"),
        "profile_visibility": alumni.profile_visibility,
        "seeking_opportunities": (alumni.career_status or "") in {
            "Preparing for Opportunities", "Seeking Job", "Seeking opportunities",
        },
        "linkedin_profile": alumni.linkedin_profile or "",
    }
    if _is_manager(viewer):
        entry["registration_number"] = (student.registration_number if student else "") or ""
    return entry


def _zone_stats(zone: MaatramZone, db: Session) -> dict[str, Any]:
    students = db.scalars(select(Student).where(Student.zone_name == zone.name)).all()
    student_ids = [s.id for s in students]
    student_user_ids = [s.user_id for s in students if s.user_id]
    alumni_links = db.scalars(select(AlumniZoneLink).where(AlumniZoneLink.zone_id == zone.id)).all()
    alumni_ids = [lnk.alumni_id for lnk in alumni_links]
    alumni_rows = db.scalars(select(Alumni).where(Alumni.id.in_(alumni_ids))).all() if alumni_ids else []
    alumni_user_ids = [a.user_id for a in alumni_rows if a.user_id]
    mentorships = int(
        db.scalar(
            select(func.count(MentorshipAssignment.id)).where(
                MentorshipAssignment.student_id.in_(student_ids or [-1]),
                MentorshipAssignment.status == "Active",
            )
        )
        or 0
    )
    contributions = int(
        db.scalar(
            select(func.count(ContributionRecord.id)).where(
                ContributionRecord.user_id.in_(alumni_user_ids or [-1]),
                ContributionRecord.status == "Verified",
            )
        )
        or 0
    )
    volunteers = int(
        db.scalar(
            select(func.count(AlumniVolunteerProfile.id)).where(
                AlumniVolunteerProfile.user_id.in_(alumni_user_ids or [-1])
            )
        )
        or 0
    )
    incharge = db.get(User, zone.incharge_user_id) if zone.incharge_user_id else None
    return {
        "id": zone.id,
        "name": zone.name,
        "code": zone.code,
        "description": zone.description or "",
        "status": zone.status,
        "incharge_user_id": zone.incharge_user_id,
        "incharge_name": incharge.display_name if incharge else "",
        "students_count": len(students),
        "alumni_count": len(alumni_rows),
        "active_members": len(students) + len(alumni_rows),
        "active_mentorships": mentorships,
        "verified_contributions": contributions,
        "volunteers_count": volunteers,
        "created_at": zone.created_at,
        "updated_at": zone.updated_at,
    }


def _export_bytes(fmt: str, title: str, headers: list[str], rows: list[list[Any]]) -> tuple[bytes, str, str]:
    fmt = fmt.lower()
    safe_headers = [sanitize_csv_cell(h) for h in headers]
    safe_rows = [[sanitize_csv_cell(v) for v in row] for row in rows]
    if fmt == "csv":
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(safe_headers)
        writer.writerows(safe_rows)
        return buf.getvalue().encode("utf-8"), "text/csv; charset=utf-8", "csv"
    if fmt == "xlsx":
        from openpyxl import Workbook
        wb = Workbook()
        ws = wb.active
        ws.title = title[:31]
        ws.append(safe_headers)
        for row in safe_rows:
            ws.append(row)
        out = io.BytesIO()
        wb.save(out)
        return out.getvalue(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", "xlsx"
    if fmt == "pdf":
        from reportlab.lib.pagesizes import A4, landscape
        from reportlab.pdfgen import canvas
        out = io.BytesIO()
        c = canvas.Canvas(out, pagesize=landscape(A4))
        width, height = landscape(A4)
        y = height - 40
        c.setFont("Helvetica-Bold", 14)
        c.drawString(36, y, title)
        y -= 20
        c.setFont("Helvetica", 8)
        c.drawString(36, y, f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')} | Records: {len(safe_rows)}")
        y -= 20
        col_w = max(60, (width - 72) / max(1, len(headers)))
        c.setFont("Helvetica-Bold", 7)
        for i, h in enumerate(headers):
            c.drawString(36 + i * col_w, y, str(h)[:22])
        y -= 14
        c.setFont("Helvetica", 7)
        for row in safe_rows[:500]:
            if y < 40:
                c.showPage()
                y = height - 40
                c.setFont("Helvetica", 7)
            for i, val in enumerate(row):
                c.drawString(36 + i * col_w, y, val[:24])
            y -= 12
        c.save()
        return out.getvalue(), "application/pdf", "pdf"
    raise HTTPException(400, "Unsupported export format (use csv, xlsx, or pdf)")


def _student_data_quality_issues(s: Student) -> tuple[int, list[str]]:
    checks = [
        ("full_name", bool((s.full_name or "").strip()), "Missing student name"),
        ("email", bool((s.email or "").strip()), "Missing email"),
        ("phone", bool((s.phone or "").strip()), "Missing phone number"),
        ("college", bool((s.college or "").strip()), "Missing college"),
        ("department", bool((s.department or s.course or "").strip()), "Missing department"),
        ("academic_year", bool((s.academic_year or "").strip()), "Missing academic year"),
        ("zone_name", bool((s.zone_name or "").strip()), "Incomplete zone assignment"),
        ("registration_number", bool((s.registration_number or "").strip()), "Missing registration number"),
        ("resume_url", bool((s.resume_url or "").strip()), "Missing resume document"),
        ("skills", bool((s.skills or "").strip()), "Missing skills"),
    ]
    issues = [msg for _, ok, msg in checks if not ok]
    if s.email and not EMAIL_RE.match(s.email.strip()):
        issues.append("Invalid email format")
    if s.phone and sum(ch.isdigit() for ch in s.phone) < 8:
        issues.append("Invalid phone number")
    if s.course_completion_status == "Completed" and (not s.passed_out_year or not s.passing_month):
        issues.append("Missing alumni conversion passing year/month")
    score = round(sum(1 for _, ok, _ in checks if ok) * 100 / len(checks))
    return score, issues


def build_lifecycle_router(authenticated_user: Callable[..., User]) -> APIRouter:
    router = APIRouter(prefix="/api", tags=["lifecycle"])

    # --- 1 & 2. Smart Alumni Directory & Advanced Filtering ---
    @router.get("/directory/filters")
    def directory_filters(user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
        alumni_rows = [a for a in db.scalars(select(Alumni)).all() if _can_view_alumni_in_directory(a, user)]
        departments = sorted({(a.department or "").strip() for a in alumni_rows if (a.department or "").strip()})
        years = sorted({(a.passing_year or "").strip() for a in alumni_rows if (a.passing_year or "").strip()}, reverse=True)
        batches = sorted({(a.batch or "").strip() for a in alumni_rows if (a.batch or "").strip()}, reverse=True)
        zones = sorted(
            {z.name for z in db.scalars(select(MaatramZone).where(MaatramZone.status == "Active")).all()}
            | {(z or "").strip() for z in db.scalars(select(Student.zone_name)).all() if (z or "").strip()}
        )
        teams = sorted({t.name for t in db.scalars(select(AlumniSpecialTeam).where(AlumniSpecialTeam.status == "Active")).all()})
        domains = sorted({(p.industry or "").strip() for p in db.scalars(select(AlumniProfessionalProfile)).all() if (p.industry or "").strip()})
        return {
            "departments": departments,
            "graduation_years": years,
            "batches": batches,
            "zones": zones,
            "special_teams": teams,
            "domains": domains,
        }

    @router.get("/directory/alumni")
    def search_alumni_directory(
        q: str = Query(default="", max_length=120),
        department: str = Query(default="", max_length=120),
        graduation_year: str = Query(default="", max_length=10),
        batch: str = Query(default="", max_length=60),
        zone: str = Query(default="", max_length=100),
        company: str = Query(default="", max_length=120),
        designation: str = Query(default="", max_length=120),
        domain: str = Query(default="", max_length=120),
        skill: str = Query(default="", max_length=80),
        mentor_expertise: str = Query(default="", max_length=80),
        special_team: str = Query(default="", max_length=120),
        volunteering_interest: str = Query(default="", max_length=120),
        contribution_type: str = Query(default="", max_length=80),
        membership_status: str = Query(default="", max_length=30),
        career_interest: str = Query(default="", max_length=100),
        availability: str = Query(default="", max_length=40),
        sort_by: str = Query(default="name_asc", max_length=30),
        page: int = Query(default=1, ge=1),
        page_size: int = Query(default=12, ge=1, le=100),
        user: User = Depends(authenticated_user),
        db: Session = Depends(get_db),
    ):
        stmt = select(Alumni)
        if department:
            stmt = stmt.where(Alumni.department.ilike(f"%{department}%"))
        if graduation_year:
            stmt = stmt.where(Alumni.passing_year == graduation_year)
        if batch:
            stmt = stmt.where(Alumni.batch.ilike(f"%{batch}%"))
        rows = db.scalars(stmt).all()

        items = []
        q_cf = q.strip().casefold()
        for a in rows:
            if not _can_view_alumni_in_directory(a, user):
                continue
            item = _alumni_directory_entry(a, user, db)
            if zone and zone.casefold() not in item["zone"].casefold():
                continue
            if company and company.casefold() not in item["current_company"].casefold():
                continue
            if designation and designation.casefold() not in item["designation"].casefold():
                continue
            if domain and domain.casefold() not in item["professional_domain"].casefold():
                continue
            if skill and not any(skill.casefold() in s.casefold() for s in item["skills"]):
                continue
            if mentor_expertise and not any(mentor_expertise.casefold() in e.casefold() for e in item["mentor_expertise"]):
                continue
            if special_team and not any(special_team.casefold() in t.casefold() for t in item["special_teams"]):
                continue
            if volunteering_interest and not any(volunteering_interest.casefold() in v.casefold() for v in item["volunteering_interests"]):
                continue
            if contribution_type and not any(contribution_type.casefold() in c.casefold() for c in item["contribution_types"]):
                continue
            if membership_status and item["membership_status"].casefold() != membership_status.casefold():
                continue
            if career_interest and not any(career_interest.casefold() in c.casefold() for c in item["career_interests"]):
                continue
            if availability:
                av = availability.lower()
                if av == "active" and not item["is_active"]:
                    continue
                elif av == "inactive" and item["is_active"]:
                    continue
                elif av == "verified" and not item["is_verified_alumni"]:
                    continue
                elif av == "mentors" and not item["mentor_available"]:
                    continue
                elif av == "seeking_opportunities" and not item["seeking_opportunities"]:
                    continue
                elif av == "volunteers" and not item["available_for_volunteering"]:
                    continue
                elif av == "special_teams" and not item["special_teams"]:
                    continue
                elif av == "verified_contributors" and item["verified_contributions_count"] == 0:
                    continue
            if q_cf:
                blob = " ".join([
                    str(item["alumni_id"]), item["full_name"], item["department"],
                    item["current_company"], item["designation"], item["professional_domain"],
                    item["zone"], " ".join(item["skills"]), " ".join(item["mentor_expertise"]),
                    item.get("registration_number", ""),
                ]).casefold()
                if q_cf not in blob:
                    continue
            items.append(item)

        if sort_by == "name_desc":
            items.sort(key=lambda x: x["full_name"].casefold(), reverse=True)
        elif sort_by == "year_desc":
            items.sort(key=lambda x: x["graduation_year"] or "", reverse=True)
        elif sort_by == "year_asc":
            items.sort(key=lambda x: x["graduation_year"] or "9999")
        elif sort_by == "completion_desc":
            items.sort(key=lambda x: x["profile_completion_percent"], reverse=True)
        elif sort_by == "contributions_desc":
            items.sort(key=lambda x: x["verified_contributions_count"], reverse=True)
        else:
            items.sort(key=lambda x: x["full_name"].casefold())

        total = len(items)
        start = (page - 1) * page_size
        return {
            "total": total,
            "page": page,
            "page_size": page_size,
            "total_pages": max(1, (total + page_size - 1) // page_size),
            "items": items[start: start + page_size],
        }

    # --- 3 & 4. Unified Student-to-Alumni Lifecycle Record & Timeline ---
    def _build_unified_lifecycle(target_user_id: int, db: Session, viewer: User) -> dict[str, Any]:
        target_user = db.get(User, target_user_id)
        if not target_user:
            raise HTTPException(404, "User account not found")
        student = db.scalar(select(Student).where(Student.user_id == target_user.id))
        alumni = db.scalar(select(Alumni).where(Alumni.user_id == target_user.id))
        if not alumni and student:
            alumni = db.scalar(select(Alumni).where(Alumni.student_id == student.id))
        if viewer.id != target_user.id and not _is_manager(viewer):
            # Allow authorized Zone In-Charge for their own zone only
            zone_names = {
                z.name for z in db.scalars(select(MaatramZone).where(MaatramZone.incharge_user_id == viewer.id)).all()
            }
            user_zone = (student.zone_name if student else "") or (_alumni_zone_name(alumni, student, db) if alumni else "")
            if not zone_names or user_zone not in zone_names:
                raise HTTPException(403, "You are not authorized to view this lifecycle record")

        prof = db.scalar(select(AlumniProfessionalProfile).where(AlumniProfessionalProfile.alumni_id == alumni.id)) if alumni else None
        membership = db.scalar(select(AlumniMembership).where(AlumniMembership.user_id == target_user.id))
        mentor_prof = db.scalar(select(AlumniMentorProfile).where(AlumniMentorProfile.user_id == target_user.id))
        anchor = db.scalar(
            select(AlumniAnchorAssignment).where(
                AlumniAnchorAssignment.student_id == (student.id if student else -1),
                AlumniAnchorAssignment.status == "Active",
            )
        ) if student else None
        anchor_user = db.get(User, anchor.anchor_user_id) if anchor else None

        events: list[dict[str, Any]] = []
        if student and student.created_at:
            events.append({
                "event_type": "Student Profile Created",
                "timestamp": student.created_at.isoformat(),
                "description": f"Student record initialized ({student.application_number or student.full_name}).",
                "module": "Admissions",
                "actor": "System",
                "status": student.application_status,
            })
        if student:
            for ch in db.scalars(select(AlumniConversionHistory).where(AlumniConversionHistory.student_id == student.id)).all():
                actor = db.get(User, ch.performed_by) if ch.performed_by else None
                events.append({
                    "event_type": ch.action.replace("_", " ").title(),
                    "timestamp": ch.created_at.isoformat() if ch.created_at else None,
                    "description": ch.note or ch.action.replace("_", " "),
                    "module": "Alumni Conversion",
                    "actor": actor.display_name if actor else "System",
                    "status": "Recorded",
                })
            for mh in db.scalars(select(MentorshipAssignmentHistory).where(MentorshipAssignmentHistory.student_id == student.id)).all():
                actor = db.get(User, mh.actor_id)
                events.append({
                    "event_type": f"Mentorship {mh.action.replace('_', ' ').title()}",
                    "timestamp": mh.created_at.isoformat() if mh.created_at else None,
                    "description": mh.reason or "Mentorship relationship updated",
                    "module": "Mentorship",
                    "actor": actor.display_name if actor else "System",
                    "status": "Recorded",
                })
            for zh in db.scalars(select(ZoneAssignmentHistory).where(ZoneAssignmentHistory.student_id == student.id)).all():
                actor = db.get(User, zh.actor_user_id)
                events.append({
                    "event_type": "Zone Assigned",
                    "timestamp": zh.created_at.isoformat() if zh.created_at else None,
                    "description": f"{zh.previous_zone_name or 'Unassigned'} → {zh.new_zone_name}",
                    "module": "Zone Management",
                    "actor": actor.display_name if actor else "Admin",
                    "status": "Completed",
                })
            for ah in db.scalars(select(AnchorAssignmentHistory).where(AnchorAssignmentHistory.student_id == student.id)).all():
                actor = db.get(User, ah.actor_user_id)
                events.append({
                    "event_type": f"Anchor {ah.action.replace('_', ' ').title()}",
                    "timestamp": ah.created_at.isoformat() if ah.created_at else None,
                    "description": ah.reason or "Alumni Anchor updated",
                    "module": "Alumni Anchors",
                    "actor": actor.display_name if actor else "Admin",
                    "status": "Recorded",
                })
        if alumni:
            for te in db.scalars(select(AlumniTimelineEvent).where(AlumniTimelineEvent.alumni_id == alumni.id)).all():
                if te.visibility == "Public" or viewer.id == target_user.id or _is_manager(viewer):
                    events.append({
                        "event_type": te.event_type,
                        "timestamp": te.event_date.isoformat() if te.event_date else None,
                        "description": f"{te.title}{f' — {te.organization}' if te.organization else ''}",
                        "module": "Career Timeline",
                        "actor": target_user.display_name,
                        "status": te.visibility,
                    })
        if membership and membership.submitted_at:
            events.append({
                "event_type": "Alumni Association Joined",
                "timestamp": membership.submitted_at.isoformat(),
                "description": f"Membership status: {membership.membership_status}",
                "module": "Alumni Association",
                "actor": target_user.display_name,
                "status": membership.membership_status,
            })
        for cr in db.scalars(select(ContributionRecord).where(ContributionRecord.user_id == target_user.id)).all():
            events.append({
                "event_type": f"Contribution: {cr.contribution_type}",
                "timestamp": cr.created_at.isoformat() if cr.created_at else None,
                "description": cr.title,
                "module": "Special Teams & Impact",
                "actor": target_user.display_name,
                "status": cr.status,
            })
        for ms in db.scalars(
            select(MentorshipSession).where(
                or_(MentorshipSession.student_user_id == target_user.id, MentorshipSession.mentor_user_id == target_user.id),
                MentorshipSession.status == "Completed",
            )
        ).all():
            events.append({
                "event_type": "Mentorship Session Completed",
                "timestamp": f"{ms.session_date.isoformat()}T{ms.end_time}:00",
                "description": ms.title,
                "module": "Mentorship",
                "actor": "Participants",
                "status": ms.status,
            })

        events.sort(key=lambda e: e["timestamp"] or "", reverse=True)
        has_complete_history = len(events) >= 2
        notif_count = int(db.scalar(select(func.count(InAppNotification.id)).where(InAppNotification.user_id == target_user.id)) or 0)
        event_regs = int(db.scalar(select(func.count(EventRegistration.id)).where(EventRegistration.user_id == target_user.id)) or 0)

        return {
            "user_id": target_user.id,
            "display_name": target_user.display_name,
            "username": target_user.username,
            "role": target_user.role,
            "active": target_user.active,
            "lifecycle_stage": _student_lifecycle_stage(student, target_user),
            "student_summary": {
                "id": student.id,
                "application_number": student.application_number or "",
                "application_status": student.application_status,
                "college": student.college or "",
                "department": student.department or student.course or "",
                "academic_year": student.academic_year or "",
                "zone_name": student.zone_name or "",
                "course_completion_status": student.course_completion_status,
                "alumni_conversion_status": student.alumni_conversion_status,
                "anchor_name": (anchor_user.display_name if anchor_user else student.anchor_name) or "",
                "mentor_name": student.mentor_name or "",
            } if student else None,
            "alumni_summary": {
                "id": alumni.id,
                "department": alumni.department or "",
                "batch": alumni.batch or "",
                "passing_year": alumni.passing_year or "",
                "current_company": (prof.current_company if prof else None) or alumni.current_company or "",
                "job_title": (prof.designation if prof else None) or alumni.job_title or "",
                "career_status": alumni.career_status or "",
                "zone": _alumni_zone_name(alumni, student, db),
                "membership_status": membership.membership_status if membership else "Not Joined",
                "mentor_registered": mentor_prof is not None,
                "profile_completion_percent": _alumni_profile_completion(alumni, prof),
            } if alumni else None,
            "counts": {
                "events_registered": event_regs,
                "notifications": notif_count,
                "timeline_events": len(events),
            },
            "has_complete_history": has_complete_history,
            "history_note": "" if has_complete_history else "Limited historical records exist for this account; only verified database records are displayed.",
            "timeline": events,
        }

    @router.get("/lifecycle/me")
    def my_lifecycle(user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
        return _build_unified_lifecycle(user.id, db, user)

    @router.get("/lifecycle/users/{user_id}")
    def user_lifecycle(user_id: int, user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
        return _build_unified_lifecycle(user_id, db, user)

    # --- 5 & 6. Zone Management & Zone In-Charge Dashboard ---
    @router.get("/admin/zones")
    def list_zones(user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
        if not _is_manager(user):
            raise HTTPException(403, "Administrator or core-team access is required")
        zones = db.scalars(select(MaatramZone).order_by(MaatramZone.name.asc())).all()
        existing_student_zones = sorted(
            {(z or "").strip() for z in db.scalars(select(Student.zone_name)).all() if (z or "").strip()}
            - {z.name for z in zones}
        )
        return {
            "zones": [_zone_stats(z, db) for z in zones],
            "unregistered_student_zones": existing_student_zones,
        }

    def load_college_zone_plan(db: Session, *, lock_rows: bool = False):
        student_query = select(
            Student.id,
            Student.user_id,
            Student.college,
            Student.college_name,
            Student.zone_name,
            Student.zone,
            Student.zone_incharge,
        ).order_by(Student.id)
        alumni_query = select(Alumni.id, Alumni.student_id, Alumni.user_id).order_by(Alumni.id)
        link_query = select(
            AlumniZoneLink.id,
            AlumniZoneLink.alumni_id,
            AlumniZoneLink.zone_id,
        ).order_by(AlumniZoneLink.alumni_id, AlumniZoneLink.id)
        zone_query = select(MaatramZone).order_by(MaatramZone.id)
        if lock_rows:
            student_query = student_query.with_for_update()
            alumni_query = alumni_query.with_for_update()
            link_query = link_query.with_for_update()
            zone_query = zone_query.with_for_update()

        students = [
            SimpleNamespace(**dict(row))
            for row in db.execute(student_query).mappings().all()
        ]
        alumni_rows = [
            SimpleNamespace(**dict(row))
            for row in db.execute(alumni_query).mappings().all()
        ]
        alumni_links = [
            SimpleNamespace(**dict(row))
            for row in db.execute(link_query).mappings().all()
        ]
        zones = db.scalars(zone_query).all()
        incharge_ids = {zone.incharge_user_id for zone in zones if zone.incharge_user_id}
        users = []
        if incharge_ids:
            user_query = select(
                User.id,
                User.username,
                User.display_name,
                User.role,
                User.active,
            ).where(User.id.in_(incharge_ids)).order_by(User.id)
            if lock_rows:
                user_query = user_query.with_for_update()
            users = [
                SimpleNamespace(**dict(row))
                for row in db.execute(user_query).mappings().all()
            ]
        plan = build_college_zone_plan(
            students=students,
            alumni=alumni_rows,
            alumni_zone_links=alumni_links,
            zones=zones,
            users=users,
        )
        return plan, students, alumni_rows, alumni_links, zones, users

    def _require_allocation_admin(user: User) -> None:
        if user.role != "admin":
            raise HTTPException(403, "Only administrators can access college zone allocation")

    def _allocation_payload(user: User, db: Session) -> dict[str, Any]:
        _require_allocation_admin(user)
        plan, *_ = load_college_zone_plan(db)
        return plan.payload

    @router.get("/admin/college-zone-allocation/preview")
    def preview_college_zone_allocation(
        user: User = Depends(authenticated_user),
        db: Session = Depends(get_db),
    ):
        return _allocation_payload(user, db)

    @router.get("/admin/college-zone-allocation/summary")
    def college_zone_allocation_summary(
        user: User = Depends(authenticated_user),
        db: Session = Depends(get_db),
    ):
        payload = _allocation_payload(user, db)
        return {
            "preview_id": payload["preview_id"],
            "generated_at": payload["generated_at"],
            "summary": payload["summary"],
            "colleges": [
                {
                    "college": item["college"],
                    "students": item["students"],
                    "alumni": item["alumni"],
                    "total_members": item["total_members"],
                    "current_zone": item["current_zone"],
                    "assigned_zone": item["assigned_zone"],
                }
                for item in payload["colleges"]
            ],
            "zones": payload["zones"],
        }

    @router.get("/admin/college-zone-allocation/proposal")
    def college_zone_allocation_proposal(
        user: User = Depends(authenticated_user),
        db: Session = Depends(get_db),
    ):
        payload = _allocation_payload(user, db)
        return {
            "preview_id": payload["preview_id"],
            "ready_to_apply": payload["ready_to_apply"],
            "proposed_assignments": [
                {
                    "college": item["college"],
                    "zone_id": item["zone_id"],
                    "zone": item["assigned_zone"],
                    "zone_incharge": item["zone_incharge"],
                }
                for item in payload["colleges"]
            ],
            "zones": payload["zones"],
        }

    @router.get("/admin/college-zone-allocation/validation")
    def college_zone_allocation_validation(
        user: User = Depends(authenticated_user),
        db: Session = Depends(get_db),
    ):
        payload = _allocation_payload(user, db)
        return {
            "preview_id": payload["preview_id"],
            "ready_to_apply": payload["ready_to_apply"],
            "validation_errors": payload["validation_errors"],
            "conflicts": payload["conflicts"],
            "unassigned_records": payload["unassigned_records"],
            "name_variations": payload["name_variations"],
        }

    @router.get("/admin/college-zone-allocation/result")
    def college_zone_allocation_result(
        user: User = Depends(authenticated_user),
        db: Session = Depends(get_db),
    ):
        _require_allocation_admin(user)
        record = db.scalar(
            select(LifecycleAuditLog)
            .where(LifecycleAuditLog.action == "college_zone_allocation_applied")
            .order_by(LifecycleAuditLog.created_at.desc(), LifecycleAuditLog.id.desc())
        )
        if not record:
            return {"applied": False, "message": "No approved college zone allocation has been applied."}
        details = record.details or {}
        actor = db.get(User, record.actor_user_id)
        backup = None
        if details.get("backup_id"):
            metadata = db.get(BackupMetadata, details["backup_id"])
            if metadata:
                backup = {
                    "status": metadata.status,
                    "backup_id": metadata.id,
                    "file_name": metadata.file_name,
                    "size_bytes": metadata.size_bytes,
                    "sha256_checksum": metadata.sha256_checksum,
                }
        return {
            "applied": True,
            "preview_id": details.get("preview_id"),
            "total_colleges_assigned": details.get("colleges"),
            "students_updated": details.get("students_updated"),
            "alumni_updated": details.get("alumni_updated"),
            "reason": details.get("reason"),
            "actor": actor.display_name if actor else None,
            "applied_at": record.created_at.isoformat() if record.created_at else None,
            "backup": backup,
        }

    @router.post("/admin/college-zone-allocation/apply")
    def apply_college_zone_allocation(
        data: CollegeZoneAllocationApplyIn,
        user: User = Depends(authenticated_user),
        db: Session = Depends(get_db),
    ):
        _require_allocation_admin(user)
        if not data.confirmed:
            raise HTTPException(400, "Explicit administrator confirmation is required")

        initial_plan, *_ = load_college_zone_plan(db)
        if not initial_plan.payload["ready_to_apply"]:
            raise HTTPException(
                409,
                detail={
                    "message": "The current database state cannot be safely allocated.",
                    "validation_errors": initial_plan.payload["validation_errors"],
                },
            )
        if initial_plan.payload["preview_id"] != data.preview_id:
            raise HTTPException(409, "The data changed after preview. Refresh the allocation before approving.")

        backup = _create_json_backup(db, user, "college_zone_preassignment")
        db.commit()

        with db.begin():
            plan, students, alumni_rows, alumni_links, zones, users = load_college_zone_plan(
                db,
                lock_rows=True,
            )
            if not plan.payload["ready_to_apply"]:
                raise HTTPException(
                    409,
                    detail={
                        "message": "The current database state cannot be safely allocated.",
                        "validation_errors": plan.payload["validation_errors"],
                    },
                )
            if plan.payload["preview_id"] != data.preview_id:
                raise HTTPException(
                    409,
                    "The data changed after the backup was created. No assignments were applied; refresh the preview.",
                )

            students_by_id = {student.id: student for student in students}
            alumni_by_id = {row.id: row for row in alumni_rows}
            links_by_alumni_id: dict[int, list[Any]] = {}
            for link in alumni_links:
                links_by_alumni_id.setdefault(link.alumni_id, []).append(link)
            users_by_id = {account.id: account for account in users}
            updated_students = 0
            updated_alumni = 0
            assigned_student_ids: set[int] = set()
            assigned_alumni_ids: set[int] = set()

            for college_key, group in plan.groups_by_key.items():
                zone_id = plan.zone_by_college_key[college_key]
                zone = plan.zones_by_id[zone_id]
                incharge = users_by_id[zone.incharge_user_id]
                for student_id in group.student_ids:
                    student = students_by_id[student_id]
                    assigned_student_ids.add(student_id)
                    if (
                        student.zone_name == zone.name
                        and student.zone == zone.name
                        and student.zone_incharge == incharge.display_name
                    ):
                        continue
                    db.execute(
                        update(Student)
                        .where(Student.id == student_id)
                        .values(
                            zone_name=zone.name,
                            zone=zone.name,
                            zone_incharge=incharge.display_name,
                        )
                    )
                    db.add(ZoneAssignmentHistory(
                        zone_id=zone.id,
                        member_user_id=student.user_id,
                        student_id=student.id,
                        member_role="student",
                        previous_zone_name=student.zone_name or None,
                        new_zone_name=zone.name,
                        action="assigned" if not student.zone_name else "reassigned",
                        reason=data.reason or "Approved college-wise zone allocation",
                        actor_user_id=user.id,
                    ))
                    updated_students += 1

                for alumni_id in group.alumni_ids:
                    alumni_row = alumni_by_id[alumni_id]
                    assigned_alumni_ids.add(alumni_id)
                    existing_links = links_by_alumni_id.get(alumni_id, [])
                    if len(existing_links) > 1:
                        raise HTTPException(
                            409,
                            f"Alumni record {alumni_id} has multiple zone links; no assignments were applied.",
                        )
                    if existing_links:
                        link = existing_links[0]
                        if link.zone_id == zone.id:
                            continue
                        old_zone = plan.zones_by_id.get(link.zone_id)
                        db.execute(
                            update(AlumniZoneLink)
                            .where(AlumniZoneLink.id == link.id)
                            .values(zone_id=zone.id, assigned_by=user.id)
                        )
                        previous_zone_name = old_zone.name if old_zone else None
                        action = "reassigned"
                    else:
                        db.add(AlumniZoneLink(
                            alumni_id=alumni_id,
                            zone_id=zone.id,
                            assigned_by=user.id,
                        ))
                        previous_zone_name = None
                        action = "assigned"
                    db.add(ZoneAssignmentHistory(
                        zone_id=zone.id,
                        member_user_id=alumni_row.user_id,
                        alumni_id=alumni_id,
                        member_role="alumni",
                        previous_zone_name=previous_zone_name,
                        new_zone_name=zone.name,
                        action=action,
                        reason=data.reason or "Approved college-wise zone allocation",
                        actor_user_id=user.id,
                    ))
                    updated_alumni += 1

            db.flush()
            verified_plan, verified_students, _, verified_links, verified_zones, _ = (
                load_college_zone_plan(db, lock_rows=True)
            )
            verified_students_by_id = {student.id: student for student in verified_students}
            verified_links_by_alumni_id: dict[int, list[Any]] = {}
            for link in verified_links:
                verified_links_by_alumni_id.setdefault(link.alumni_id, []).append(link)

            college_members_match = (
                verified_plan.zone_by_college_key == plan.zone_by_college_key
                and all(
                    group.current_zones == {verified_plan.zones_by_id[verified_plan.zone_by_college_key[key]].name}
                    for key, group in verified_plan.groups_by_key.items()
                )
            )
            student_zone_fields_match = all(
                verified_students_by_id[student_id].zone_name
                == verified_students_by_id[student_id].zone
                == verified_plan.zones_by_id[plan.zone_by_college_key[key]].name
                for key, group in verified_plan.groups_by_key.items()
                for student_id in group.student_ids
            )
            alumni_zone_links_match = all(
                len(verified_links_by_alumni_id.get(alumni_id, [])) == 1
                and verified_links_by_alumni_id[alumni_id][0].zone_id
                == plan.zone_by_college_key[key]
                for key, group in verified_plan.groups_by_key.items()
                for alumni_id in group.alumni_ids
            )
            no_duplicate_alumni_links = all(
                len(links) <= 1 for links in verified_links_by_alumni_id.values()
            )
            expected_incharges = {
                zone_id: zone.incharge_user_id
                for zone_id, zone in plan.zones_by_id.items()
            }
            verified_incharges_preserved = all(
                zone.id in expected_incharges
                and zone.incharge_user_id == expected_incharges[zone.id]
                for zone in verified_zones
            )
            college_counts_valid = all(
                2 <= zone["college_count"] <= 3
                for zone in verified_plan.payload["zones"]
            ) and len(verified_plan.payload["zones"]) == 4
            api_counts_match_database = True
            zone_stats: dict[int, dict[str, Any]] = {}
            for zone in verified_zones:
                stats = _zone_stats(zone, db)
                expected_students = int(
                    db.scalar(
                        select(func.count(Student.id)).where(Student.zone_name == zone.name)
                    ) or 0
                )
                expected_alumni = int(
                    db.scalar(
                        select(func.count(AlumniZoneLink.id)).where(AlumniZoneLink.zone_id == zone.id)
                    ) or 0
                )
                api_counts_match_database = api_counts_match_database and (
                    stats["students_count"] == expected_students
                    and stats["alumni_count"] == expected_alumni
                )
                zone_stats[zone.id] = stats

            integrity_checks = {
                "four_existing_zones_preserved": len(verified_zones) == 4,
                "two_or_three_colleges_per_zone": college_counts_valid,
                "college_members_share_one_zone": college_members_match,
                "student_zone_fields_consistent": student_zone_fields_match,
                "alumni_have_at_most_one_zone": no_duplicate_alumni_links,
                "linked_alumni_match_college_zone": alumni_zone_links_match,
                "verified_zone_incharges_preserved": verified_incharges_preserved,
                "zone_api_counts_match_database": api_counts_match_database,
            }
            failed_checks = [name for name, passed in integrity_checks.items() if not passed]
            if failed_checks:
                raise HTTPException(
                    500,
                    detail={
                        "message": "Post-assignment integrity verification failed; all updates were rolled back.",
                        "failed_checks": failed_checks,
                    },
                )

            _audit(
                db,
                user,
                "college_zone_allocation_applied",
                "college_zone_allocation",
                None,
                {
                    "preview_id": data.preview_id,
                    "colleges": len(plan.zone_by_college_key),
                    "students_updated": updated_students,
                    "alumni_updated": updated_alumni,
                    "reason": data.reason,
                    "backup_id": backup.id,
                },
            )

            report_zones = []
            proposed_zone_rows = {
                row["id"]: row for row in verified_plan.payload["zones"]
            }
            for zone in verified_zones:
                stats = zone_stats[zone.id]
                proposed = proposed_zone_rows[zone.id]
                report_zones.append({
                    **proposed,
                    "students": stats["students_count"],
                    "alumni": stats["alumni_count"],
                    "total_members": stats["active_members"],
                })

            result = verified_plan.payload
            result["applied"] = True
            result["zones"] = report_zones
            result["backup"] = {
                "status": backup.status,
                "backup_id": backup.id,
                "file_name": backup.file_name,
                "size_bytes": backup.size_bytes,
                "encrypted": backup.backup_type.endswith("_encrypted"),
            }
            result["assignment_report"] = {
                "total_colleges_assigned": len(plan.zone_by_college_key),
                "total_students_assigned": len(assigned_student_ids),
                "total_alumni_assigned": len(assigned_alumni_ids),
                "students_updated": updated_students,
                "alumni_updated": updated_alumni,
                "unassigned_records": verified_plan.payload["unassigned_records"],
                "conflicting_records": verified_plan.payload["conflicts"],
                "integrity_checks": integrity_checks,
                "database_verification": "passed",
            }
        return result

    @router.post("/admin/zones", status_code=201)
    def create_zone(data: ZoneIn, user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
        if user.role != "admin":
            raise HTTPException(403, "Only administrators can create zones")
        if data.incharge_user_id is not None:
            inc = db.get(User, data.incharge_user_id)
            if not inc or not inc.active:
                raise HTTPException(404, "Selected Zone In-Charge account not found or inactive")
        zone = MaatramZone(
            name=data.name,
            code=data.code.upper(),
            description=data.description or None,
            incharge_user_id=data.incharge_user_id,
            status=data.status,
            created_by=user.id,
        )
        db.add(zone)
        try:
            db.flush()
            _audit(db, user, "zone_created", "maatram_zone", zone.id, {"name": zone.name, "code": zone.code})
            db.commit()
        except IntegrityError as exc:
            db.rollback()
            raise HTTPException(409, "A zone with this name or code already exists") from exc
        db.refresh(zone)
        return _zone_stats(zone, db)

    @router.patch("/admin/zones/{zone_id}")
    def update_zone(zone_id: int, data: ZoneUpdateIn, user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
        if user.role != "admin":
            raise HTTPException(403, "Only administrators can update zones")
        zone = db.get(MaatramZone, zone_id)
        if not zone:
            raise HTTPException(404, "Zone not found")
        updates = data.model_dump(exclude_unset=True)
        if "incharge_user_id" in updates and updates["incharge_user_id"] is not None:
            inc = db.get(User, updates["incharge_user_id"])
            if not inc or not inc.active:
                raise HTTPException(404, "Zone In-Charge account not found or inactive")
        if "code" in updates and updates["code"]:
            updates["code"] = updates["code"].upper()
        for k, v in updates.items():
            setattr(zone, k, v)
        try:
            _audit(db, user, "zone_updated", "maatram_zone", zone.id, updates)
            db.commit()
        except IntegrityError as exc:
            db.rollback()
            raise HTTPException(409, "Zone name or code conflicts with another zone") from exc
        db.refresh(zone)
        return _zone_stats(zone, db)

    @router.post("/admin/zones/{zone_id}/assign")
    def assign_zone_member(
        zone_id: int,
        data: ZoneMemberAssignIn,
        user: User = Depends(authenticated_user),
        db: Session = Depends(get_db),
    ):
        if user.role != "admin":
            raise HTTPException(403, "Only administrators can assign users to zones")
        zone = db.get(MaatramZone, zone_id)
        if not zone or zone.status != "Active":
            raise HTTPException(404, "Active zone not found")
        if not data.student_id and not data.alumni_id:
            raise HTTPException(400, "Provide student_id or alumni_id")
        incharge = db.get(User, zone.incharge_user_id) if zone.incharge_user_id else None

        if data.student_id:
            student = db.get(Student, data.student_id)
            if not student:
                raise HTTPException(404, "Student not found")
            prev = student.zone_name or ""
            student.zone_name = zone.name
            student.zone = zone.name
            if incharge:
                student.zone_incharge = incharge.display_name
            db.add(ZoneAssignmentHistory(
                zone_id=zone.id,
                member_user_id=student.user_id,
                student_id=student.id,
                member_role="student",
                previous_zone_name=prev or None,
                new_zone_name=zone.name,
                action="assigned" if not prev else "reassigned",
                reason=data.reason or None,
                actor_user_id=user.id,
            ))
            _audit(db, user, "student_zone_assigned", "student", student.id, {"from": prev, "to": zone.name})

        if data.alumni_id:
            alumni = db.get(Alumni, data.alumni_id)
            if not alumni:
                raise HTTPException(404, "Alumni not found")
            existing = db.scalar(select(AlumniZoneLink).where(AlumniZoneLink.alumni_id == alumni.id))
            prev_zone = ""
            if existing:
                old_z = db.get(MaatramZone, existing.zone_id)
                prev_zone = old_z.name if old_z else ""
                existing.zone_id = zone.id
                existing.assigned_by = user.id
            else:
                db.add(AlumniZoneLink(alumni_id=alumni.id, zone_id=zone.id, assigned_by=user.id))
            db.add(ZoneAssignmentHistory(
                zone_id=zone.id,
                member_user_id=alumni.user_id,
                alumni_id=alumni.id,
                member_role="alumni",
                previous_zone_name=prev_zone or None,
                new_zone_name=zone.name,
                action="assigned" if not prev_zone else "reassigned",
                reason=data.reason or None,
                actor_user_id=user.id,
            ))
            _audit(db, user, "alumni_zone_assigned", "alumni", alumni.id, {"from": prev_zone, "to": zone.name})

        db.commit()
        return _zone_stats(zone, db)

    @router.get("/admin/zones/{zone_id}/history")
    def zone_history(zone_id: int, user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
        if not _is_manager(user):
            raise HTTPException(403, "Administrator or core-team access is required")
        rows = db.scalars(
            select(ZoneAssignmentHistory)
            .where(ZoneAssignmentHistory.zone_id == zone_id)
            .order_by(ZoneAssignmentHistory.created_at.desc())
            .limit(200)
        ).all()
        return [
            {
                "id": r.id,
                "member_role": r.member_role,
                "previous_zone_name": r.previous_zone_name or "",
                "new_zone_name": r.new_zone_name,
                "action": r.action,
                "reason": r.reason or "",
                "actor_name": (db.get(User, r.actor_user_id).display_name if db.get(User, r.actor_user_id) else ""),
                "created_at": r.created_at,
            }
            for r in rows
        ]

    @router.get("/zones/my-dashboard")
    def zone_incharge_dashboard(
        zone_id: int | None = Query(default=None),
        user: User = Depends(authenticated_user),
        db: Session = Depends(get_db),
    ):
        if _is_manager(user) and zone_id:
            zones = [z for z in [db.get(MaatramZone, zone_id)] if z]
        else:
            zones = db.scalars(select(MaatramZone).where(MaatramZone.incharge_user_id == user.id)).all()
            if not zones and not _is_manager(user):
                raise HTTPException(403, "You are not assigned as a Zone In-Charge for any active zone")
            if not zones and _is_manager(user):
                zones = db.scalars(select(MaatramZone).order_by(MaatramZone.name.asc())).all()
        dashboards = []
        for z in zones:
            students = db.scalars(select(Student).where(Student.zone_name == z.name)).all()
            alumni_links = db.scalars(select(AlumniZoneLink).where(AlumniZoneLink.zone_id == z.id)).all()
            alumni_rows = db.scalars(select(Alumni).where(Alumni.id.in_([l.alumni_id for l in alumni_links] or [-1]))).all()
            dashboards.append({
                "zone": _zone_stats(z, db),
                "students": [
                    {
                        "id": s.id,
                        "user_id": s.user_id,
                        "full_name": s.full_name,
                        "department": s.department or s.course or "",
                        "application_status": s.application_status,
                        "current_cgpa": s.current_cgpa or "",
                        "alumni_conversion_status": s.alumni_conversion_status,
                        "course_completion_status": s.course_completion_status,
                        "mentor_name": s.mentor_name or "",
                    }
                    for s in students
                ],
                "alumni": [
                    {
                        "id": a.id,
                        "full_name": a.full_name,
                        "department": a.department or "",
                        "passing_year": a.passing_year or "",
                        "current_company": a.current_company or "",
                    }
                    for a in alumni_rows
                ],
            })
        return {"zones": dashboards}

    # --- 7. Alumni Anchor & Student Relationship Management ---
    @router.get("/anchors")
    def list_anchors(user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
        stmt = select(AlumniAnchorAssignment).order_by(AlumniAnchorAssignment.updated_at.desc())
        if user.role == "alumni":
            stmt = stmt.where(AlumniAnchorAssignment.anchor_user_id == user.id)
        elif user.role == "student":
            stmt = stmt.where(AlumniAnchorAssignment.student_user_id == user.id)
        elif not _is_manager(user):
            raise HTTPException(403, "Unauthorized")
        rows = db.scalars(stmt).all()
        return [
            {
                "id": r.id,
                "student_id": r.student_id,
                "student_name": (db.get(Student, r.student_id).full_name if db.get(Student, r.student_id) else ""),
                "anchor_alumni_id": r.anchor_alumni_id,
                "anchor_name": (db.get(User, r.anchor_user_id).display_name if db.get(User, r.anchor_user_id) else ""),
                "status": r.status,
                "guidance_notes": r.guidance_notes or "",
                "reassignment_reason": r.reassignment_reason or "",
                "linked_mentorship_assignment_id": r.linked_mentorship_assignment_id,
                "assigned_at": r.assigned_at,
                "ended_at": r.ended_at,
            }
            for r in rows
        ]

    @router.post("/admin/anchors/assign", status_code=201)
    def assign_anchor(data: AnchorAssignIn, user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
        if user.role != "admin":
            raise HTTPException(403, "Only administrators can assign Alumni Anchors")
        student = db.get(Student, data.student_id)
        anchor = db.get(Alumni, data.anchor_alumni_id)
        if not student or not anchor or not anchor.user_id:
            raise HTTPException(404, "Student or Alumni Anchor account not found")
        if student.user_id and student.user_id == anchor.user_id:
            raise HTTPException(400, "A student cannot be their own Alumni Anchor")
        prev = db.scalar(
            select(AlumniAnchorAssignment).where(
                AlumniAnchorAssignment.student_id == student.id,
                AlumniAnchorAssignment.status == "Active",
            )
        )
        prev_uid = None
        if prev:
            if prev.anchor_alumni_id == anchor.id:
                raise HTTPException(409, "This Alumni Anchor is already actively assigned to the student")
            prev_uid = prev.anchor_user_id
            prev.status = "Inactive"
            prev.ended_at = datetime.now()
            prev.reassignment_reason = data.reason or "Reassigned"

        # Link to existing active MentorshipAssignment if same pair exists (no duplicate mentorship)
        linked = db.scalar(
            select(MentorshipAssignment).where(
                MentorshipAssignment.student_id == student.id,
                MentorshipAssignment.mentor_user_id == anchor.user_id,
                MentorshipAssignment.status.in_(("Pending Confirmation", "Active", "Paused")),
            )
        )
        rec = AlumniAnchorAssignment(
            student_id=student.id,
            student_user_id=student.user_id,
            anchor_alumni_id=anchor.id,
            anchor_user_id=anchor.user_id,
            assigned_by=user.id,
            status="Active",
            linked_mentorship_assignment_id=linked.id if linked else None,
        )
        db.add(rec)
        anchor_user = db.get(User, anchor.user_id)
        if anchor_user:
            student.anchor_name = anchor_user.display_name
        db.add(AnchorAssignmentHistory(
            student_id=student.id,
            previous_anchor_user_id=prev_uid,
            new_anchor_user_id=anchor.user_id,
            action="reassigned" if prev_uid else "assigned",
            reason=data.reason or None,
            actor_user_id=user.id,
        ))
        _audit(db, user, "anchor_assigned", "student", student.id, {"anchor_alumni_id": anchor.id, "linked_mentorship": bool(linked)})
        db.commit()
        db.refresh(rec)
        return {"id": rec.id, "student_id": rec.student_id, "anchor_alumni_id": rec.anchor_alumni_id, "status": rec.status, "linked_mentorship_assignment_id": rec.linked_mentorship_assignment_id}

    @router.patch("/anchors/{assignment_id}/notes")
    def update_anchor_notes(assignment_id: int, data: AnchorNoteIn, user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
        rec = db.get(AlumniAnchorAssignment, assignment_id)
        if not rec or (rec.anchor_user_id != user.id and not _is_manager(user)):
            raise HTTPException(403, "Only the assigned Alumni Anchor or Admin can update guidance notes")
        rec.guidance_notes = data.guidance_notes
        db.commit()
        return {"id": rec.id, "guidance_notes": rec.guidance_notes}

    @router.patch("/anchors/{assignment_id}/status")
    def update_anchor_status(assignment_id: int, data: AnchorStatusIn, user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
        rec = db.get(AlumniAnchorAssignment, assignment_id)
        if not rec or (rec.anchor_user_id != user.id and user.role != "admin"):
            raise HTTPException(403, "Unauthorized")
        if user.role != "admin" and data.status != "Reassignment Requested":
            raise HTTPException(403, "Alumni Anchors can only request reassignment")
        rec.status = data.status
        rec.reassignment_reason = data.reason or rec.reassignment_reason
        if data.status == "Inactive":
            rec.ended_at = datetime.now()
        db.commit()
        return {"id": rec.id, "status": rec.status}

    @router.get("/admin/anchors/history")
    def anchor_history(user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
        if not _is_manager(user):
            raise HTTPException(403, "Administrator or core-team access is required")
        rows = db.scalars(select(AnchorAssignmentHistory).order_by(AnchorAssignmentHistory.created_at.desc()).limit(200)).all()
        return [
            {
                "id": r.id,
                "student_name": (db.get(Student, r.student_id).full_name if db.get(Student, r.student_id) else ""),
                "previous_anchor_name": (db.get(User, r.previous_anchor_user_id).display_name if r.previous_anchor_user_id and db.get(User, r.previous_anchor_user_id) else ""),
                "new_anchor_name": (db.get(User, r.new_anchor_user_id).display_name if r.new_anchor_user_id and db.get(User, r.new_anchor_user_id) else ""),
                "action": r.action,
                "reason": r.reason or "",
                "created_at": r.created_at,
            }
            for r in rows
        ]

    # --- 8. Data Quality & Authorized Correction Requests ---
    @router.get("/lifecycle/my-profile-quality")
    def my_profile_quality(user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
        student = db.scalar(select(Student).where(Student.user_id == user.id))
        alumni = db.scalar(select(Alumni).where(Alumni.user_id == user.id))
        if alumni:
            prof = db.scalar(select(AlumniProfessionalProfile).where(AlumniProfessionalProfile.alumni_id == alumni.id))
            return {"role": "alumni", "completion_percent": _alumni_profile_completion(alumni, prof), "issues": []}
        if student:
            score, issues = _student_data_quality_issues(student)
            return {"role": "student", "completion_percent": score, "issues": issues}
        return {"role": user.role, "completion_percent": 100, "issues": []}

    @router.get("/admin/data-quality")
    def admin_data_quality(user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
        if not _is_manager(user):
            raise HTTPException(403, "Administrator or core-team access is required")
        students = db.scalars(select(Student)).all()
        alumni_rows = db.scalars(select(Alumni)).all()
        student_issues = []
        email_map: dict[str, list[int]] = {}
        for s in students:
            score, issues = _student_data_quality_issues(s)
            if issues:
                student_issues.append({"id": s.id, "full_name": s.full_name, "completion_percent": score, "issues": issues})
            if s.email:
                email_map.setdefault(s.email.strip().lower(), []).append(s.id)
        duplicate_emails = [{"email": em, "student_ids": ids} for em, ids in email_map.items() if len(ids) > 1]
        alumni_missing_career = []
        for a in alumni_rows:
            prof = db.scalar(select(AlumniProfessionalProfile).where(AlumniProfessionalProfile.alumni_id == a.id))
            pct = _alumni_profile_completion(a, prof)
            if pct < 75:
                alumni_missing_career.append({"id": a.id, "full_name": a.full_name, "completion_percent": pct})
        pending_corrections = int(db.scalar(select(func.count(DataCorrectionRequest.id)).where(DataCorrectionRequest.status == "Pending")) or 0)
        return {
            "summary": {
                "students_with_issues": len(student_issues),
                "alumni_below_75_percent": len(alumni_missing_career),
                "potential_duplicate_student_emails": len(duplicate_emails),
                "pending_correction_requests": pending_corrections,
            },
            "note": "Duplicate records are NEVER merged automatically. Admin review and confirmation are required.",
            "student_issues": student_issues[:100],
            "alumni_incomplete": alumni_missing_career[:100],
            "potential_duplicates": duplicate_emails,
        }

    @router.post("/data-corrections", status_code=201)
    def submit_data_correction(data: DataCorrectionIn, user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
        allowed = SAFE_STUDENT_CORRECTION_FIELDS if data.entity_type == "student" else SAFE_ALUMNI_CORRECTION_FIELDS
        if data.field_name not in allowed:
            raise HTTPException(400, f"Field '{data.field_name}' cannot be modified via correction request")
        target_uid = None
        current_val = ""
        if data.entity_type == "student":
            ent = db.get(Student, data.entity_id)
            if not ent or (ent.user_id != user.id and not _is_manager(user)):
                raise HTTPException(403, "Unauthorized")
            target_uid = ent.user_id
            current_val = str(getattr(ent, data.field_name, "") or "")
        else:
            ent = db.get(Alumni, data.entity_id)
            if not ent or (ent.user_id != user.id and not _is_manager(user)):
                raise HTTPException(403, "Unauthorized")
            target_uid = ent.user_id
            current_val = str(getattr(ent, data.field_name, "") or "")
        req = DataCorrectionRequest(
            requester_user_id=user.id,
            target_user_id=target_uid,
            entity_type=data.entity_type,
            entity_id=data.entity_id,
            field_name=data.field_name,
            current_value=current_val,
            requested_value=data.requested_value,
            reason=data.reason,
        )
        db.add(req)
        db.commit()
        db.refresh(req)
        return {"id": req.id, "status": req.status}

    @router.get("/data-corrections")
    def list_data_corrections(user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
        stmt = select(DataCorrectionRequest).order_by(DataCorrectionRequest.created_at.desc())
        if not _is_manager(user):
            stmt = stmt.where(DataCorrectionRequest.requester_user_id == user.id)
        rows = db.scalars(stmt).all()
        return [
            {
                "id": r.id,
                "entity_type": r.entity_type,
                "entity_id": r.entity_id,
                "field_name": r.field_name,
                "current_value": r.current_value or "",
                "requested_value": r.requested_value,
                "reason": r.reason,
                "status": r.status,
                "review_note": r.review_note or "",
                "created_at": r.created_at,
            }
            for r in rows
        ]

    @router.patch("/admin/data-corrections/{request_id}")
    def review_data_correction(request_id: int, data: DataCorrectionReviewIn, user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
        if user.role != "admin":
            raise HTTPException(403, "Only administrators can approve data correction requests")
        req = db.get(DataCorrectionRequest, request_id)
        if not req:
            raise HTTPException(404, "Correction request not found")
        if data.status == "Approved":
            model_cls = Student if req.entity_type == "student" else Alumni
            ent = db.get(model_cls, req.entity_id)
            if not ent:
                raise HTTPException(404, "Target record not found")
            setattr(ent, req.field_name, req.requested_value)
        req.status = data.status
        req.review_note = data.review_note
        req.reviewed_by = user.id
        _audit(db, user, f"data_correction_{data.status.lower()}", req.entity_type, req.entity_id, {"field": req.field_name})
        db.commit()
        return {"id": req.id, "status": req.status}

    # --- 9. Admin Unified Lifecycle Analytics ---
    @router.get("/admin/lifecycle/overview")
    def lifecycle_overview(
        academic_year: str = Query(default=""),
        department: str = Query(default=""),
        zone: str = Query(default=""),
        lifecycle_status: str = Query(default=""),
        user: User = Depends(authenticated_user),
        db: Session = Depends(get_db),
    ):
        if not _is_manager(user):
            raise HTTPException(403, "Administrator or core-team access is required")
        students = db.scalars(select(Student)).all()
        filtered_students = []
        for s in students:
            if academic_year and (s.academic_year or "") != academic_year:
                continue
            if department and department.casefold() not in (s.department or s.course or "").casefold():
                continue
            if zone and zone.casefold() not in (s.zone_name or "").casefold():
                continue
            u = db.get(User, s.user_id) if s.user_id else None
            if lifecycle_status and _student_lifecycle_stage(s, u) != lifecycle_status:
                continue
            filtered_students.append(s)

        by_year = Counter((s.academic_year or "Unassigned") for s in filtered_students)
        by_dept = Counter((s.department or s.course or "Unassigned") for s in filtered_students)
        by_zone = Counter((s.zone_name or "Unassigned") for s in filtered_students)
        alumni_rows = db.scalars(select(Alumni)).all()
        alumni_by_year = Counter((a.passing_year or "Unassigned") for a in alumni_rows)

        incomplete_students = sum(1 for s in filtered_students if _student_data_quality_issues(s)[0] < 80)
        return {
            "metrics": {
                "total_applicants": len(filtered_students),
                "approved_students": sum(1 for s in filtered_students if (s.application_status or "").lower().startswith("approved")),
                "active_students": sum(1 for s in filtered_students if s.alumni_conversion_status != "Converted"),
                "pending_conversions": sum(1 for s in filtered_students if s.course_completion_status == "Completed" and s.alumni_conversion_status in {"Pending", "Approved"}),
                "completed_conversions": sum(1 for s in filtered_students if s.alumni_conversion_status == "Converted"),
                "total_active_alumni": int(db.scalar(select(func.count(User.id)).where(User.role == "alumni", User.active.is_(True))) or 0),
                "active_mentorship_assignments": int(db.scalar(select(func.count(MentorshipAssignment.id)).where(MentorshipAssignment.status == "Active")) or 0),
                "alumni_memberships": int(db.scalar(select(func.count(AlumniMembership.id)).where(AlumniMembership.membership_status.in_(("Pending", "Active")))) or 0),
                "active_mentors": int(db.scalar(select(func.count(AlumniMentorProfile.id)).where(AlumniMentorProfile.approval_status == "Approved", AlumniMentorProfile.mentor_status.in_(("Available", "Active", "Full Capacity")))) or 0),
                "verified_contributions": int(db.scalar(select(func.count(ContributionRecord.id)).where(ContributionRecord.status == "Verified")) or 0),
                "incomplete_profiles": incomplete_students,
            },
            "breakdowns": {
                "students_by_academic_year": dict(sorted(by_year.items())),
                "students_by_department": dict(by_dept.most_common(12)),
                "students_by_zone": dict(by_zone.most_common(12)),
                "alumni_by_graduation_year": dict(sorted(alumni_by_year.items())),
            },
        }

    # --- 10. Authorized Multi-Format Exports (CSV / XLSX / PDF) ---
    @router.get("/admin/exports/{report_type}")
    def export_report(
        report_type: str,
        format: str = Query(default="csv"),
        zone: str = Query(default=""),
        department: str = Query(default=""),
        user: User = Depends(authenticated_user),
        db: Session = Depends(get_db),
    ):
        if not _is_manager(user):
            raise HTTPException(403, "Only authorized Admin or Core Team users can export reports")
        rate_limiter.check(f"export:user:{user.id}", max_requests=10, window_seconds=60)
        headers: list[str]
        rows: list[list[Any]] = []
        title = f"Maatram {report_type.title()} Report"

        if report_type == "students":
            headers = ["ID", "Name", "App No", "Department", "Year", "Zone", "Status", "Conversion"]
            for s in db.scalars(select(Student)).all():
                if zone and zone.casefold() not in (s.zone_name or "").casefold():
                    continue
                if department and department.casefold() not in (s.department or s.course or "").casefold():
                    continue
                rows.append([s.id, s.full_name, s.application_number, s.department or s.course, s.academic_year, s.zone_name, s.application_status, s.alumni_conversion_status])
        elif report_type == "alumni":
            headers = ["ID", "Name", "Department", "Year", "Batch", "Company", "Designation", "Completion %", "Membership"]
            for a in db.scalars(select(Alumni)).all():
                if a.profile_visibility == "Private Profile" and user.role != "admin":
                    continue
                item = _alumni_directory_entry(a, user, db)
                if zone and zone.casefold() not in item["zone"].casefold():
                    continue
                if department and department.casefold() not in item["department"].casefold():
                    continue
                rows.append([item["alumni_id"], item["full_name"], item["department"], item["graduation_year"], item["batch"], item["current_company"], item["designation"], item["profile_completion_percent"], item["membership_status"]])
        elif report_type == "zones":
            headers = ["Zone", "Code", "In-Charge", "Students", "Alumni", "Active Mentorships", "Verified Contributions"]
            for z in db.scalars(select(MaatramZone)).all():
                zs = _zone_stats(z, db)
                rows.append([zs["name"], zs["code"], zs["incharge_name"], zs["students_count"], zs["alumni_count"], zs["active_mentorships"], zs["verified_contributions"]])
        elif report_type == "batches":
            headers = ["Graduation Year", "Alumni Count"]
            cnt = Counter((a.passing_year or "Unassigned") for a in db.scalars(select(Alumni)).all())
            rows = [[yr, c] for yr, c in sorted(cnt.items())]
        elif report_type == "conversions":
            headers = ["Student", "Department", "Passing Year", "Passing Month", "Verified", "Status"]
            for s in db.scalars(select(Student).where(Student.course_completion_status == "Completed")).all():
                rows.append([s.full_name, s.department or s.course, s.passed_out_year, s.passing_month, s.course_completion_verified, s.alumni_conversion_status])
        elif report_type == "mentorship":
            headers = ["ID", "Student ID", "Mentor User ID", "Status", "Match Score %"]
            for m in db.scalars(select(MentorshipAssignment)).all():
                rows.append([m.id, m.student_id, m.mentor_user_id, m.status, m.match_score])
        elif report_type == "contributions":
            headers = ["Ref Code", "Type", "Title", "Date", "Status", "Trees", "Students Reached"]
            for c in db.scalars(select(ContributionRecord)).all():
                rows.append([c.reference_code, c.contribution_type, c.title, c.activity_date, c.status, c.tree_count, c.students_reached])
        elif report_type == "profile_completion":
            headers = ["Type", "ID", "Name", "Completion %", "Issues Count"]
            for s in db.scalars(select(Student)).all():
                pct, issues = _student_data_quality_issues(s)
                rows.append(["Student", s.id, s.full_name, pct, len(issues)])
        else:
            raise HTTPException(404, "Unknown report type")

        payload, media_type, ext = _export_bytes(format, title, headers, rows)
        _audit(db, user, "report_exported", report_type, None, {"format": ext, "rows": len(rows), "zone": zone, "department": department})
        record_security_event(db, "report_exported", severity="info", user_id=user.id, actor_username=user.username, details={"report_type": report_type, "format": ext, "rows": len(rows)})
        db.commit()
        return Response(
            content=payload,
            media_type=media_type,
            headers={
                "Content-Disposition": f'attachment; filename="maatram_{report_type}_report.{ext}"',
                "Cache-Control": "private, no-store",
                "X-Content-Type-Options": "nosniff",
            },
        )

    @router.get("/admin/lifecycle/audit-logs")
    def list_audit_logs(user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
        if not _is_manager(user):
            raise HTTPException(403, "Administrator or core-team access is required")
        rows = db.scalars(select(LifecycleAuditLog).order_by(LifecycleAuditLog.created_at.desc()).limit(200)).all()
        return [
            {
                "id": r.id,
                "actor_name": (db.get(User, r.actor_user_id).display_name if db.get(User, r.actor_user_id) else ""),
                "actor_role": r.actor_role,
                "action": r.action,
                "entity_type": r.entity_type,
                "entity_id": r.entity_id,
                "details": r.details,
                "created_at": r.created_at,
            }
            for r in rows
        ]

    return router


# --- Merged from admin_control.py ---
from collections import Counter
from datetime import date, datetime
from typing import Any, Callable, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .models import OrgMemberAssignment, PlatformSetting
from .database import get_db
from .models import LifecycleAuditLog, MaatramZone
from .models import (
    AlumniMentorProfile,
    MentorshipActivityLog,
    MentorshipAssignment,
)
from .models import (
    Alumni,
    AlumniConversionHistory,
    AlumniMembership,
    AlumniSpecialTeam,
    AlumniVolunteerProfile,
    CommunityEvent,
    CommunityModerationAction,
    CommunityReport,
    ContributionCertificate,
    ContributionRecord,
    EventRegistration,
    SpecialTeamApplication,
    Student,
    User,
)

ORG_ROLES = (
    "Admin",
    "Core Team",
    "Zone In-Charge",
    "RMD",
    "Mentor",
    "Alumni Anchor",
)


class OrgMemberIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    user_id: int = Field(ge=1)
    org_role: Literal["Admin", "Core Team", "Zone In-Charge", "RMD", "Mentor", "Alumni Anchor"]
    zone_name: str = Field(default="", max_length=100)
    responsibilities: str = Field(default="", max_length=2000)
    permissions: list[str] = Field(default_factory=list, max_length=30)
    active: bool = True


class OrgMemberUpdateIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    org_role: Literal["Admin", "Core Team", "Zone In-Charge", "RMD", "Mentor", "Alumni Anchor"] | None = None
    zone_name: str | None = Field(default=None, max_length=100)
    responsibilities: str | None = Field(default=None, max_length=2000)
    permissions: list[str] | None = None
    active: bool | None = None


class BulkStudentUpdateIn(BaseModel):
    student_ids: list[int] = Field(min_length=1, max_length=200)
    application_status: Literal["Waiting List", "Approved", "Declined", "Under Review"] | None = None
    zone_name: str | None = Field(default=None, max_length=100)
    confirmed: bool = False
    reason: str = Field(default="", max_length=500)


class SettingUpdateIn(BaseModel):
    value: dict[str, Any]
    description: str = Field(default="", max_length=255)


def build_admin_control_router(authenticated_user: Callable[..., User]) -> APIRouter:
    router = APIRouter(prefix="/api/admin/super", tags=["admin-super"])

    @router.get("/overview")
    def super_overview(
        academic_year: str = Query(default=""),
        department: str = Query(default=""),
        zone: str = Query(default=""),
        lifecycle_status: str = Query(default=""),
        date_from: date | None = Query(default=None),
        date_to: date | None = Query(default=None),
        user: User = Depends(authenticated_user),
        db: Session = Depends(get_db),
    ):
        if not _is_manager(user):
            raise HTTPException(403, "Administrator or core-team access is required")

        all_students = db.scalars(select(Student)).all()
        students = []
        for s in all_students:
            if academic_year and (s.academic_year or "") != academic_year:
                continue
            if department and department.casefold() not in (s.department or s.course or "").casefold():
                continue
            if zone and zone.casefold() not in (s.zone_name or "").casefold():
                continue
            if date_from and s.created_at and s.created_at.date() < date_from:
                continue
            if date_to and s.created_at and s.created_at.date() > date_to:
                continue
            if lifecycle_status:
                ls = lifecycle_status.lower()
                if ls == "converted" and s.alumni_conversion_status != "Converted":
                    continue
                elif ls == "approved" and not (s.application_status or "").lower().startswith("approved"):
                    continue
                elif ls == "pending" and (s.application_status or "").lower() not in {"waiting list", "pending", "under review"}:
                    continue
                elif ls == "rejected" and (s.application_status or "").lower() not in {"declined", "rejected"}:
                    continue
            students.append(s)

        approved_apps = sum(1 for s in students if (s.application_status or "").lower().startswith("approved"))
        pending_apps = sum(1 for s in students if (s.application_status or "").lower() in {"waiting list", "pending", "under review"})
        rejected_apps = sum(1 for s in students if (s.application_status or "").lower() in {"declined", "rejected"})
        active_students = sum(1 for s in students if s.alumni_conversion_status != "Converted")
        pending_conversions = sum(1 for s in students if s.course_completion_status == "Completed" and s.alumni_conversion_status in {"Pending", "Approved"})
        approved_conversions = sum(1 for s in students if s.alumni_conversion_status == "Converted")
        complete_students = sum(
            1 for s in students
            if all([(s.full_name or "").strip(), (s.college or "").strip(), (s.department or s.course or "").strip(), (s.zone_name or "").strip(), (s.phone or "").strip()])
        )
        completion_pct = round(complete_students * 100 / len(students)) if students else 0

        verified_contribs = db.scalars(select(ContributionRecord).where(ContributionRecord.status == "Verified")).all()
        if date_from:
            verified_contribs = [c for c in verified_contribs if c.activity_date >= date_from]
        if date_to:
            verified_contribs = [c for c in verified_contribs if c.activity_date <= date_to]
        plantation_count = sum(int(c.tree_count or 0) for c in verified_contribs if c.contribution_type == "Tree Plantation")
        school_visits = [c for c in verified_contribs if c.contribution_type == "School Visit"]
        school_students_reached = sum(int(c.students_reached or 0) for c in school_visits)

        pending_contrib_verify = int(db.scalar(select(func.count(ContributionRecord.id)).where(ContributionRecord.status.in_(("Submitted", "Under Review")))) or 0)
        pending_mentors = int(db.scalar(select(func.count(AlumniMentorProfile.id)).where(AlumniMentorProfile.approval_status == "Pending")) or 0)
        pending_memberships = int(db.scalar(select(func.count(AlumniMembership.id)).where(AlumniMembership.membership_status == "Pending")) or 0)
        pending_team_apps = int(db.scalar(select(func.count(SpecialTeamApplication.id)).where(SpecialTeamApplication.status == "Pending")) or 0)
        pending_reports = int(db.scalar(select(func.count(CommunityReport.id)).where(CommunityReport.status == "Pending")) or 0)
        pending_total = pending_conversions + pending_contrib_verify + pending_mentors + pending_memberships + pending_team_apps + pending_reports

        alumni_rows = db.scalars(select(Alumni)).all()
        return {
            "metrics": {
                "total_applicants": len(students),
                "approved_applicants": approved_apps,
                "pending_applications": pending_apps,
                "rejected_applications": rejected_apps,
                "active_students": active_students,
                "total_alumni": len(alumni_rows),
                "pending_alumni_conversions": pending_conversions,
                "approved_alumni_conversions": approved_conversions,
                "active_mentors": int(db.scalar(select(func.count(AlumniMentorProfile.id)).where(AlumniMentorProfile.approval_status == "Approved", AlumniMentorProfile.mentor_status.in_(("Available", "Active", "Full Capacity")))) or 0),
                "active_mentorship_assignments": int(db.scalar(select(func.count(MentorshipAssignment.id)).where(MentorshipAssignment.status == "Active")) or 0),
                "alumni_association_members": int(db.scalar(select(func.count(AlumniMembership.id)).where(AlumniMembership.membership_status == "Active")) or 0),
                "active_volunteers": int(db.scalar(select(func.count(AlumniVolunteerProfile.id))) or 0),
                "active_special_teams": int(db.scalar(select(func.count(AlumniSpecialTeam.id)).where(AlumniSpecialTeam.status == "Active")) or 0),
                "verified_contributions": len(verified_contribs),
                "verified_plantation_count": plantation_count,
                "school_visits_verified": len(school_visits),
                "school_students_reached": school_students_reached,
                "event_registrations": int(db.scalar(select(func.count(EventRegistration.id))) or 0),
                "total_events": int(db.scalar(select(func.count(CommunityEvent.id))) or 0),
                "certificates_issued": int(db.scalar(select(func.count(ContributionCertificate.id)).where(ContributionCertificate.status == "Issued")) or 0),
                "pending_admin_approvals": pending_total,
                "pending_contribution_verification": pending_contrib_verify,
                "pending_mentor_approvals": pending_mentors,
                "pending_memberships": pending_memberships,
                "pending_community_reports": pending_reports,
                "profile_completion_percent": completion_pct,
                "complete_student_profiles": complete_students,
                "total_zones": int(db.scalar(select(func.count(MaatramZone.id))) or 0),
                "org_members_configured": int(db.scalar(select(func.count(OrgMemberAssignment.id)).where(OrgMemberAssignment.active.is_(True))) or 0),
            },
            "breakdowns": {
                "students_by_department": dict(Counter((s.department or s.course or "Unassigned") for s in students).most_common(12)),
                "students_by_academic_year": dict(sorted(Counter((s.academic_year or "Unassigned") for s in students).items())),
                "students_by_zone": dict(Counter((s.zone_name or "Unassigned") for s in students).most_common(12)),
                "alumni_by_graduation_year": dict(sorted(Counter((a.passing_year or "Unassigned") for a in alumni_rows).items())),
            },
            "limitations": "Statistics reflect verified/recorded MySQL rows only; unverified contributions are excluded from official impact counts.",
        }

    @router.get("/search")
    def global_search(q: str = Query(min_length=1, max_length=120), user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
        if not _is_manager(user):
            raise HTTPException(403, "Administrator or core-team access is required")
        pattern = f"%{q.strip()}%"
        students = db.scalars(
            select(Student).where(or_(Student.full_name.ilike(pattern), Student.application_number.ilike(pattern), Student.registration_number.ilike(pattern))).limit(8)
        ).all()
        alumni = db.scalars(
            select(Alumni).where(or_(Alumni.full_name.ilike(pattern), Alumni.current_company.ilike(pattern), Alumni.department.ilike(pattern))).limit(8)
        ).all()
        zones = db.scalars(
            select(MaatramZone).where(or_(MaatramZone.name.ilike(pattern), MaatramZone.code.ilike(pattern))).limit(6)
        ).all()
        teams = db.scalars(select(AlumniSpecialTeam).where(AlumniSpecialTeam.name.ilike(pattern)).limit(6)).all()
        return {
            "students": [{"id": s.id, "label": s.full_name, "meta": s.application_number or s.department or "Student", "page": "Students"} for s in students],
            "alumni": [{"id": a.id, "label": a.full_name, "meta": a.current_company or a.department or "Alumni", "page": "Smart Directory"} for a in alumni],
            "zones": [{"id": z.id, "label": z.name, "meta": z.code, "page": "Unified Lifecycle"} for z in zones],
            "special_teams": [{"id": t.id, "label": t.name, "meta": t.status, "page": "Special Teams Management"} for t in teams],
        }

    @router.get("/users")
    def list_assignable_users(user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
        if user.role != "admin":
            raise HTTPException(403, "Administrator access is required")
        rows = db.scalars(select(User).order_by(User.display_name.asc()).limit(500)).all()
        return [
            {"id": u.id, "display_name": u.display_name, "username": u.username, "role": u.role, "active": u.active}
            for u in rows
        ]

    @router.get("/org-members")
    def list_org_members(user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
        if not _is_manager(user):
            raise HTTPException(403, "Administrator or core-team access is required")
        rows = db.scalars(select(OrgMemberAssignment).order_by(OrgMemberAssignment.org_role.asc(), OrgMemberAssignment.id.desc())).all()
        return {
            "available_roles": list(ORG_ROLES),
            "members": [
                {
                    "id": r.id,
                    "user_id": r.user_id,
                    "display_name": (db.get(User, r.user_id).display_name if db.get(User, r.user_id) else ""),
                    "account_role": (db.get(User, r.user_id).role if db.get(User, r.user_id) else ""),
                    "org_role": r.org_role,
                    "zone_name": r.zone_name,
                    "responsibilities": r.responsibilities or "",
                    "permissions": r.permissions or [],
                    "active": r.active,
                    "created_at": r.created_at,
                }
                for r in rows
            ],
        }

    @router.post("/org-members", status_code=201)
    def add_org_member(data: OrgMemberIn, user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
        if user.role != "admin":
            raise HTTPException(403, "Only administrators can configure organizational members")
        target = db.get(User, data.user_id)
        if not target:
            raise HTTPException(404, "User account not found")
        rec = OrgMemberAssignment(
            user_id=data.user_id,
            org_role=data.org_role,
            zone_name=data.zone_name,
            responsibilities=data.responsibilities or None,
            permissions=data.permissions,
            active=data.active,
            assigned_by=user.id,
        )
        db.add(rec)
        try:
            db.flush()
            _audit(db, user, "org_member_assigned", "org_member", rec.id, {"target_user_id": data.user_id, "org_role": data.org_role, "zone": data.zone_name})
            db.commit()
        except IntegrityError as exc:
            db.rollback()
            raise HTTPException(409, "This user already holds this organizational role in that zone") from exc
        db.refresh(rec)
        return {"id": rec.id, "org_role": rec.org_role, "zone_name": rec.zone_name, "active": rec.active}

    @router.patch("/org-members/{member_id}")
    def update_org_member(member_id: int, data: OrgMemberUpdateIn, user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
        if user.role != "admin":
            raise HTTPException(403, "Only administrators can update organizational members")
        rec = db.get(OrgMemberAssignment, member_id)
        if not rec:
            raise HTTPException(404, "Organizational assignment not found")
        updates = data.model_dump(exclude_unset=True)
        for k, v in updates.items():
            setattr(rec, k, v)
        _audit(db, user, "org_member_updated", "org_member", rec.id, updates)
        db.commit()
        return {"id": rec.id, "org_role": rec.org_role, "zone_name": rec.zone_name, "active": rec.active}

    @router.post("/students/bulk-status")
    def bulk_update_students(data: BulkStudentUpdateIn, user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
        if user.role != "admin":
            raise HTTPException(403, "Only administrators can run bulk student updates")
        if not data.confirmed:
            raise HTTPException(400, "Explicit confirmation is required for bulk updates")
        if data.application_status is None and data.zone_name is None:
            raise HTTPException(400, "Specify application_status and/or zone_name to update")
        updated = 0
        for sid in data.student_ids:
            student = db.get(Student, sid)
            if not student:
                continue
            if data.application_status is not None:
                student.application_status = data.application_status
                student.admission_status = data.application_status.lower().replace(" ", "_")
            if data.zone_name is not None:
                student.zone_name = data.zone_name
                student.zone = data.zone_name
            updated += 1
        _audit(db, user, "bulk_student_update", "student", None, {"count": updated, "status": data.application_status, "zone": data.zone_name, "reason": data.reason})
        db.commit()
        return {"updated": updated}

    @router.get("/settings")
    def get_settings(user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
        if user.role != "admin":
            raise HTTPException(403, "Only administrators can view platform settings")
        rows = db.scalars(select(PlatformSetting).order_by(PlatformSetting.setting_key.asc())).all()
        return [{"key": r.setting_key, "value": r.setting_value, "description": r.description or "", "updated_at": r.updated_at} for r in rows]

    @router.put("/settings/{key}")
    def update_setting(key: str, data: SettingUpdateIn, user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
        if user.role != "admin":
            raise HTTPException(403, "Only administrators can modify platform settings")
        if not key or len(key) > 80:
            raise HTTPException(400, "Invalid setting key")
        rec = db.scalar(select(PlatformSetting).where(PlatformSetting.setting_key == key))
        if rec is None:
            rec = PlatformSetting(setting_key=key, setting_value=data.value, description=data.description or None, updated_by=user.id)
            db.add(rec)
        else:
            rec.setting_value = data.value
            if data.description:
                rec.description = data.description
            rec.updated_by = user.id
        _audit(db, user, "setting_updated", "platform_setting", None, {"key": key})
        db.commit()
        return {"key": rec.setting_key, "value": rec.setting_value}

    @router.get("/certificates")
    def list_admin_certificates(user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
        if not _is_manager(user):
            raise HTTPException(403, "Administrator or core-team access is required")
        rows = db.scalars(select(ContributionCertificate).order_by(ContributionCertificate.issued_at.desc()).limit(200)).all()
        return [
            {
                "id": c.id,
                "certificate_number": c.certificate_number,
                "contribution_id": c.contribution_id,
                "recipient_name": (db.get(User, c.user_id).display_name if db.get(User, c.user_id) else ""),
                "status": c.status,
                "issued_at": c.issued_at,
                "revoked_at": c.revoked_at,
            }
            for c in rows
        ]

    @router.get("/audit-logs")
    def unified_audit_logs(
        category: str = Query(default="all"),
        user: User = Depends(authenticated_user),
        db: Session = Depends(get_db),
    ):
        if user.role != "admin":
            raise HTTPException(403, "Only administrators can view system audit logs")
        events: list[dict[str, Any]] = []
        if category in {"all", "governance"}:
            for r in db.scalars(select(LifecycleAuditLog).order_by(LifecycleAuditLog.created_at.desc()).limit(100)).all():
                actor = db.get(User, r.actor_user_id)
                events.append({"source": "governance", "action": r.action, "actor": actor.display_name if actor else str(r.actor_user_id), "actor_role": r.actor_role, "target": f"{r.entity_type}#{r.entity_id or ''}", "details": r.details, "timestamp": r.created_at.isoformat() if r.created_at else None})
        if category in {"all", "conversion"}:
            for r in db.scalars(select(AlumniConversionHistory).order_by(AlumniConversionHistory.created_at.desc()).limit(60)).all():
                actor = db.get(User, r.performed_by) if r.performed_by else None
                events.append({"source": "conversion", "action": r.action, "actor": actor.display_name if actor else "System", "actor_role": actor.role if actor else "system", "target": f"student#{r.student_id}", "details": {"note": r.note or ""}, "timestamp": r.created_at.isoformat() if r.created_at else None})
        if category in {"all", "mentorship"}:
            for r in db.scalars(select(MentorshipActivityLog).order_by(MentorshipActivityLog.created_at.desc()).limit(60)).all():
                actor = db.get(User, r.actor_user_id)
                events.append({"source": "mentorship", "action": r.action, "actor": actor.display_name if actor else str(r.actor_user_id), "actor_role": r.actor_role, "target": f"assignment#{r.assignment_id or ''}", "details": {"summary": r.summary}, "timestamp": r.created_at.isoformat() if r.created_at else None})
        if category in {"all", "moderation"}:
            for r in db.scalars(select(CommunityModerationAction).order_by(CommunityModerationAction.created_at.desc()).limit(60)).all():
                actor = db.get(User, r.actor_id)
                events.append({"source": "moderation", "action": r.action, "actor": actor.display_name if actor else str(r.actor_id), "actor_role": actor.role if actor else "", "target": f"post#{r.post_id or ''}", "details": {"note": r.note or ""}, "timestamp": r.created_at.isoformat() if r.created_at else None})
        events.sort(key=lambda x: x["timestamp"] or "", reverse=True)
        return {"events": events[:200], "note": "Audit logs exclude passwords and auth tokens. Log entries are database-backed (not cryptographically immutable)."}

    return router


# --- Merged from system_control.py ---
import base64
import csv
import hashlib
import io
import json
import os
import platform
import re
import time
from datetime import date, datetime
from pathlib import Path
from typing import Any, Callable, Literal

import fastapi
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import func, inspect, select, text
from sqlalchemy.orm import Session

from .models import OrgMemberAssignment, PlatformSetting
from .database import Base, engine, get_db
from .models import LifecycleAuditLog
from .models import (
    Alumni,
    AlumniProfessionalProfile,
    CommunityPostMedia,
    ContributionCertificate,
    ContributionEvidence,
    User,
)
from .models import StudentHelpRequestAttachment
from .models import (
    BackupMetadata,
    ConfigurationHistory,
    RestoreHistory,
    SecurityEvent,
    SystemAlert,
    SystemErrorRecord,
    UserSessionRecord,
)

APP_START_TIME = time.time()
_configured_backup_dir = Path(os.getenv("MAATRAM_BACKUP_DIR") or str(Path.home() / "maatram-backups")).expanduser()
BACKUP_DIR = (_configured_backup_dir if _configured_backup_dir.is_absolute() else Path.home() / _configured_backup_dir).resolve()
HEX_COLOR_RE = re.compile(r"^#[0-9a-fA-F]{6}$")
SAFE_ROLES = {"student", "alumni", "admin", "core"}

DEFAULT_SETTINGS: dict[str, dict[str, Any]] = {
    "general": {
        "platform_name": "Maatram Student Lifecycle Platform",
        "platform_description": "One community. Every journey.",
        "contact_email": "",
        "support_contact": "",
        "organization_name": "Maatram Foundation",
        "default_language": "en",
        "default_timezone": "Asia/Kolkata",
        "date_format": "YYYY-MM-DD",
        "time_format": "24h",
        "academic_year": "2026-2027",
        "public_registration_enabled": True,
        "default_profile_visibility": "Private Profile",
    },
    "branding": {
        "logo_path": "/maatram-logo-4k.png",
        "primary_color": "#F4D21F",
        "ink_color": "#15120A",
        "accent_teal": "#1F7A6B",
        "default_theme": "light",
        "heading_font": "Bricolage Grotesque Variable",
        "body_font": "Instrument Sans Variable",
        "login_tagline": "Every student story, connected.",
        "certificate_footer": "Maatram Foundation Official Verification",
    },
    "notifications": {
        "email_enabled": False,
        "in_app_enabled": True,
        "admissions": True,
        "alumni_conversion": True,
        "mentorship": True,
        "contributions": True,
        "events": True,
        "community": True,
        "system_alerts": True,
    },
    "configuration": {
        "max_upload_mb": 5,
        "default_page_size": 12,
        "session_hours": 8,
        "backup_retention_count": 10,
        "auto_approve_mentors": False,
        "require_contribution_verification": True,
        "allow_community_posts": True,
        "allow_alumni_self_onboarding": True,
    },
    "maintenance": {
        "enabled": False,
        "message": "MAATRAM is undergoing scheduled maintenance. Please check back shortly.",
        "start_time": "",
        "end_time": "",
        "allow_admin_access": True,
    },
}

PERMISSION_MATRIX = {
    "admin": ["global_settings", "role_management", "security_center", "backups_restore", "maintenance_mode", "audit_logs", "all_modules"],
    "core": ["student_directory", "alumni_directory", "mentorship_management", "contribution_verification", "community_moderation", "reports_export"],
    "alumni": ["alumni_profile", "mentorship_mentor", "community_feed", "special_teams", "career_growth", "smart_directory"],
    "student": ["own_profile", "course_completion", "mentorship_student", "private_support", "volunteering_view", "smart_directory"],
}


class RoleChangeIn(BaseModel):
    role: Literal["student", "alumni", "admin", "core"]
    confirmed: bool = False
    reason: str = Field(default="", max_length=500)


class ActiveToggleIn(BaseModel):
    active: bool
    confirmed: bool = False
    reason: str = Field(default="", max_length=500)


class RestoreRequestIn(BaseModel):
    confirmation: str = Field(min_length=1, max_length=80)
    reason: str = Field(default="", max_length=500)


class ResolutionIn(BaseModel):
    status: Literal["Reviewed", "Resolved", "Dismissed"]
    resolution_note: str = Field(default="", max_length=2000)


class ClientErrorReportIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    summary: str = Field(min_length=3, max_length=400)
    path: str = Field(default="", max_length=200)


def _strip_dangerous_text(val: Any) -> Any:
    if isinstance(val, str):
        return val.replace("<script", "").replace("</script", "").replace("javascript:", "").strip()
    if isinstance(val, dict):
        return {k: _strip_dangerous_text(v) for k, v in val.items()}
    return val


def get_setting_value(db: Session, key: str) -> dict[str, Any]:
    base = dict(DEFAULT_SETTINGS.get(key, {}))
    rec = db.scalar(select(PlatformSetting).where(PlatformSetting.setting_key == f"system.{key}"))
    if rec and isinstance(rec.setting_value, dict):
        base.update(rec.setting_value)
    return base


def record_security_event(
    db: Session,
    event_type: str,
    *,
    severity: str = "info",
    user_id: int | None = None,
    actor_username: str | None = None,
    outcome: str = "success",
    details: dict[str, Any] | None = None,
) -> None:
    safe_details = {k: v for k, v in (details or {}).items() if not any(s in k.lower() for s in ("password", "token", "secret"))}
    db.add(
        SecurityEvent(
            event_type=event_type[:60],
            severity=severity[:20],
            user_id=user_id,
            actor_username=(actor_username or "")[:100] or None,
            outcome=outcome[:30],
            details=safe_details,
        )
    )


def create_system_alert(db: Session, alert_type: str, severity: str, title: str, description: str) -> None:
    exists = db.scalar(
        select(SystemAlert.id).where(
            SystemAlert.alert_type == alert_type,
            SystemAlert.title == title[:180],
            SystemAlert.status == "Open",
        )
    )
    if exists:
        return
    db.add(
        SystemAlert(
            alert_type=alert_type[:60],
            severity=severity[:20],
            title=title[:180],
            description=description[:2000],
            status="Open",
        )
    )


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _serialize_cell(val: Any) -> Any:
    if isinstance(val, (datetime, date)):
        return val.isoformat()
    if isinstance(val, (bytes, bytearray)):
        return {"__bytes_b64__": base64.b64encode(bytes(val)).decode("ascii")}
    return val


def _create_json_backup(db: Session, actor: User, backup_type: str = "manual_json") -> BackupMetadata:
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S_%f")

    dump: dict[str, list[dict[str, Any]]] = {}
    total_rows = 0
    for table in Base.metadata.sorted_tables:
        if table.name in {"backup_metadata", "restore_history", "user_session_records"}:
            continue
        rows = db.execute(select(table)).mappings().all()
        serial = []
        for row in rows:
            item = {k: _serialize_cell(v) for k, v in row.items()}
            serial.append(redact_sensitive_backup_row(table.name, item))
        dump[table.name] = serial
        total_rows += len(serial)

    raw_bytes = json.dumps(
        {
            "created_at": datetime.now().isoformat(),
            "backup_type": backup_type,
            "password_hashes_redacted": True,
            "tables": dump,
        },
        ensure_ascii=False,
    ).encode("utf-8")
    payload_bytes, encrypted = encrypt_backup_if_configured(raw_bytes)
    ext = "json.enc" if encrypted else "json"
    file_name = f"maatram_backup_{backup_type}_{ts}.{ext}"
    dest = (BACKUP_DIR / file_name).resolve()
    if BACKUP_DIR.resolve() not in dest.parents:
        raise HTTPException(400, "Invalid backup path")

    checksum = hashlib.sha256(payload_bytes).hexdigest()
    dest.write_bytes(payload_bytes)
    try:
        os.chmod(dest, 0o600)
    except OSError:
        pass

    meta = BackupMetadata(
        file_name=file_name,
        backup_type=f"{backup_type}_encrypted" if encrypted else backup_type,
        status="Completed",
        size_bytes=len(payload_bytes),
        sha256_checksum=checksum,
        tables_count=len(dump),
        rows_count=total_rows,
        created_by=actor.id,
    )
    db.add(meta)
    db.flush()
    return meta


def _require_admin(user: User) -> None:
    if user.role != "admin":
        raise HTTPException(403, "Administrator access is required")


def build_system_control_router(authenticated_user: Callable[..., User]) -> APIRouter:
    router = APIRouter(prefix="/api", tags=["system-control"])

    # --- Public non-secret config & maintenance status ---
    @router.get("/system/public-config")
    def public_config(db: Session = Depends(get_db)):
        general = get_setting_value(db, "general")
        branding = get_setting_value(db, "branding")
        maintenance = get_setting_value(db, "maintenance")
        return {
            "platform_name": general.get("platform_name"),
            "platform_description": general.get("platform_description"),
            "organization_name": general.get("organization_name"),
            "academic_year": general.get("academic_year"),
            "public_registration_enabled": bool(general.get("public_registration_enabled", True)),
            "branding": {
                "logo_path": branding.get("logo_path", "/maatram-logo-4k.png"),
                "primary_color": branding.get("primary_color", "#F4D21F"),
                "accent_teal": branding.get("accent_teal", "#1F7A6B"),
                "default_theme": branding.get("default_theme", "light"),
            },
            "maintenance": maintenance,
        }

    @router.get("/system/maintenance")
    def maintenance_status(db: Session = Depends(get_db)):
        return get_setting_value(db, "maintenance")

    @router.post("/system/errors/report", status_code=201)
    def report_client_error(data: ClientErrorReportIn, request: Request, db: Session = Depends(get_db)):
        rate_limiter.check(f"err_report:ip:{client_ip(request)}", max_requests=10, window_seconds=60)
        rec = SystemErrorRecord(
            category="frontend",
            severity="error",
            path=_strip_dangerous_text(data.path)[:255],
            summary=_strip_dangerous_text(data.summary)[:500],
            status="Open",
        )
        db.add(rec)
        db.commit()
        return {"id": rec.id, "status": "logged"}

    # --- 4 & 11. Global Settings, Branding, Notifications, Configuration ---
    @router.get("/admin/system/settings")
    def list_system_settings(user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
        _require_admin(user)
        history = db.scalars(select(ConfigurationHistory).order_by(ConfigurationHistory.created_at.desc()).limit(100)).all()
        return {
            "settings": {key: get_setting_value(db, key) for key in DEFAULT_SETTINGS},
            "history": [
                {
                    "id": h.id,
                    "setting_key": h.setting_key,
                    "reason": h.reason or "",
                    "changed_by": (db.get(User, h.changed_by).display_name if db.get(User, h.changed_by) else ""),
                    "created_at": h.created_at,
                }
                for h in history
            ],
        }

    @router.put("/admin/system/settings/{section}")
    def update_system_setting(
        section: str,
        payload: dict[str, Any],
        user: User = Depends(authenticated_user),
        db: Session = Depends(get_db),
    ):
        _require_admin(user)
        if section not in DEFAULT_SETTINGS:
            raise HTTPException(404, "Unknown settings section")
        cleaned = _strip_dangerous_text(payload)
        if section == "branding":
            for color_key in ("primary_color", "ink_color", "accent_teal"):
                if color_key in cleaned and cleaned[color_key] and not HEX_COLOR_RE.match(str(cleaned[color_key])):
                    raise HTTPException(400, f"Invalid hex color for {color_key}")
            if "logo_path" in cleaned and cleaned["logo_path"]:
                lp = str(cleaned["logo_path"])
                if not (lp.startswith("/") or lp.startswith("https://")):
                    raise HTTPException(400, "Logo path must be a relative path starting with / or an HTTPS URL")
        if section == "configuration":
            if "max_upload_mb" in cleaned and not (1 <= int(cleaned["max_upload_mb"]) <= 50):
                raise HTTPException(400, "max_upload_mb must be between 1 and 50")
            if "session_hours" in cleaned and not (1 <= int(cleaned["session_hours"]) <= 72):
                raise HTTPException(400, "session_hours must be between 1 and 72")
            if "default_page_size" in cleaned and not (5 <= int(cleaned["default_page_size"]) <= 100):
                raise HTTPException(400, "default_page_size must be between 5 and 100")

        prev = get_setting_value(db, section)
        allowed_keys = set(DEFAULT_SETTINGS[section].keys())
        next_val = dict(prev)
        for k, v in cleaned.items():
            if k in allowed_keys:
                next_val[k] = v

        key_name = f"system.{section}"
        rec = db.scalar(select(PlatformSetting).where(PlatformSetting.setting_key == key_name))
        if rec is None:
            rec = PlatformSetting(setting_key=key_name, setting_value=next_val, description=f"System {section} settings", updated_by=user.id)
            db.add(rec)
        else:
            rec.setting_value = next_val
            rec.updated_by = user.id
        db.add(ConfigurationHistory(setting_key=section, previous_value=prev, new_value=next_val, reason=str(cleaned.get("_reason", "")), changed_by=user.id))
        _audit(db, user, f"system_setting_{section}_updated", "platform_setting", None, {"section": section})
        if section == "maintenance":
            from . import main as _main_mod
            _main_mod._MAINTENANCE_CACHE["expires_at"] = 0.0
            _main_mod._MAINTENANCE_CACHE["value"] = None
            if next_val.get("enabled"):
                create_system_alert(db, "maintenance_mode", "warning", "Maintenance Mode Enabled", next_val.get("message", "Maintenance active"))
            record_security_event(db, "maintenance_mode_changed", severity="warning", user_id=user.id, actor_username=user.username, details={"enabled": bool(next_val.get("enabled"))})
        db.commit()
        return {"section": section, "value": next_val}

    # --- 5. Role & Permission Center ---
    @router.get("/admin/system/rbac")
    def rbac_overview(user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
        _require_admin(user)
        users = db.scalars(select(User).order_by(User.id.asc()).limit(500)).all()
        org_roles = db.scalars(select(OrgMemberAssignment).where(OrgMemberAssignment.active.is_(True))).all()
        return {
            "permission_matrix": PERMISSION_MATRIX,
            "users": [
                {
                    "id": u.id,
                    "username": u.username,
                    "display_name": u.display_name,
                    "role": u.role,
                    "active": u.active,
                    "org_roles": [o.org_role for o in org_roles if o.user_id == u.id],
                }
                for u in users
            ],
        }

    @router.post("/admin/system/users/{user_id}/role")
    def change_user_role(user_id: int, data: RoleChangeIn, user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
        _require_admin(user)
        if not data.confirmed:
            raise HTTPException(400, "Explicit confirmation is required to change a user's role")
        target = db.get(User, user_id)
        if not target:
            raise HTTPException(404, "User not found")
        if target.id == user.id and data.role != "admin":
            raise HTTPException(400, "Administrators cannot demote their own active account")
        if target.role == "admin" and data.role != "admin":
            active_admins = int(db.scalar(select(func.count(User.id)).where(User.role == "admin", User.active.is_(True))) or 0)
            if active_admins <= 1:
                raise HTTPException(409, "Cannot remove the last active Administrator account")
        old_role = target.role
        target.role = data.role
        record_security_event(db, "role_changed", severity="warning", user_id=user.id, actor_username=user.username, details={"target_user_id": target.id, "from": old_role, "to": data.role, "reason": data.reason})
        _audit(db, user, "user_role_changed", "user", target.id, {"from": old_role, "to": data.role, "reason": data.reason})
        db.commit()
        return {"id": target.id, "role": target.role}

    @router.patch("/admin/system/users/{user_id}/active")
    def toggle_user_active(user_id: int, data: ActiveToggleIn, user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
        _require_admin(user)
        if not data.confirmed:
            raise HTTPException(400, "Explicit confirmation is required to change account status")
        target = db.get(User, user_id)
        if not target:
            raise HTTPException(404, "User not found")
        if target.id == user.id and not data.active:
            raise HTTPException(400, "You cannot deactivate your own active Admin account")
        target.active = data.active
        if not data.active:
            for sess in db.scalars(select(UserSessionRecord).where(UserSessionRecord.user_id == target.id, UserSessionRecord.status == "Active")).all():
                sess.status = "Revoked"
                sess.revoked_at = datetime.now()
                sess.revoked_by = user.id
        record_security_event(db, "account_status_changed", severity="warning", user_id=user.id, actor_username=user.username, details={"target_user_id": target.id, "active": data.active, "reason": data.reason})
        _audit(db, user, "user_active_changed", "user", target.id, {"active": data.active, "reason": data.reason})
        db.commit()
        return {"id": target.id, "active": target.active}

    # --- 6 & 7. Security Center & Session Management ---
    @router.get("/admin/system/security/overview")
    def security_overview(user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
        _require_admin(user)
        env = os.getenv("ENVIRONMENT", "development")
        session_secret_set = bool(os.getenv("GITHUB_SESSION_SECRET") and len(os.getenv("GITHUB_SESSION_SECRET", "")) >= 32)
        events = db.scalars(select(SecurityEvent).order_by(SecurityEvent.created_at.desc()).limit(100)).all()
        active_sessions = int(db.scalar(select(func.count(UserSessionRecord.id)).where(UserSessionRecord.status == "Active")) or 0)
        failed_logins = int(db.scalar(select(func.count(SecurityEvent.id)).where(SecurityEvent.event_type == "login_failed")) or 0)
        return {
            "configuration_status": {
                "environment": env,
                "strong_session_secret_configured": session_secret_set,
                "backup_encryption_configured": bool(os.getenv("BACKUP_ENCRYPTION_KEY", "").strip()),
                "api_docs_enabled": (not is_production()) or (os.getenv("ENABLE_API_DOCS", "").strip().lower() == "true"),
                "cors_restricted": True,
                "password_hashing": "bcrypt",
                "database_backend": engine.dialect.name,
                "maintenance_mode_enabled": bool(get_setting_value(db, "maintenance").get("enabled")),
            },
            "counts": {
                "active_sessions": active_sessions,
                "failed_logins_recorded": failed_logins,
                "security_events_total": int(db.scalar(select(func.count(SecurityEvent.id))) or 0),
                "inactive_accounts": int(db.scalar(select(func.count(User.id)).where(User.active.is_(False))) or 0),
            },
            "recent_events": [
                {
                    "id": e.id,
                    "event_type": e.event_type,
                    "severity": e.severity,
                    "actor_username": e.actor_username or "",
                    "outcome": e.outcome,
                    "details": e.details,
                    "created_at": e.created_at,
                }
                for e in events
            ],
        }

    @router.get("/system/sessions")
    def list_sessions(user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
        stmt = select(UserSessionRecord).order_by(UserSessionRecord.last_activity.desc()).limit(200)
        if user.role != "admin":
            stmt = stmt.where(UserSessionRecord.user_id == user.id)
        rows = db.scalars(stmt).all()
        return [
            {
                "id": s.id,
                "user_id": s.user_id,
                "user_name": (db.get(User, s.user_id).display_name if db.get(User, s.user_id) else ""),
                "user_agent": s.user_agent or "Unknown",
                "status": s.status,
                "created_at": s.created_at,
                "last_activity": s.last_activity,
                "expires_at": s.expires_at,
                "revoked_at": s.revoked_at,
            }
            for s in rows
        ]

    @router.post("/system/sessions/{session_id}/revoke")
    def revoke_session(session_id: int, user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
        sess = db.get(UserSessionRecord, session_id)
        if not sess:
            raise HTTPException(404, "Session record not found")
        if sess.user_id != user.id and user.role != "admin":
            raise HTTPException(403, "Unauthorized to revoke this session")
        sess.status = "Revoked"
        sess.revoked_at = datetime.now()
        sess.revoked_by = user.id
        record_security_event(db, "session_revoked", severity="info", user_id=user.id, actor_username=user.username, details={"session_id": sess.id, "target_user_id": sess.user_id})
        db.commit()
        return {"id": sess.id, "status": sess.status}

    @router.post("/admin/system/users/{user_id}/force-logout")
    def force_logout_user(user_id: int, user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
        _require_admin(user)
        sessions = db.scalars(select(UserSessionRecord).where(UserSessionRecord.user_id == user_id, UserSessionRecord.status == "Active")).all()
        now = datetime.now()
        for sess in sessions:
            sess.status = "Revoked"
            sess.revoked_at = now
            sess.revoked_by = user.id
        record_security_event(db, "force_logout", severity="warning", user_id=user.id, actor_username=user.username, details={"target_user_id": user_id, "revoked_count": len(sessions)})
        _audit(db, user, "user_force_logout", "user", user_id, {"revoked_count": len(sessions)})
        db.commit()
        return {"revoked_count": len(sessions)}

    # --- 8. System Health Monitoring ---
    @router.get("/admin/system/health")
    def system_health(user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
        _require_admin(user)
        t0 = time.perf_counter()
        db_ok = True
        db_error = ""
        db_size_mb = None
        bind = db.get_bind()
        try:
            db.execute(text("SELECT 1"))
            latency_ms = round((time.perf_counter() - t0) * 1000, 2)
            if bind.dialect.name == "mysql":
                size_bytes = db.execute(
                    text("SELECT SUM(data_length + index_length) FROM information_schema.tables WHERE table_schema = DATABASE()")
                ).scalar()
                db_size_mb = round(float(size_bytes or 0) / (1024 * 1024), 2)
        except Exception as exc:
            db_ok = False
            latency_ms = None
            db_error = type(exc).__name__

        table_count = len(inspect(bind).get_table_names())
        return {
            "backend_status": "healthy",
            "database_status": "connected" if db_ok else "error",
            "database_error": db_error,
            "database_latency_ms": latency_ms,
            "database_dialect": bind.dialect.name,
            "database_size_mb": db_size_mb,
            "tables_count": table_count,
            "application_version": "1.1.0",
            "python_version": platform.python_version(),
            "fastapi_version": fastapi.__version__,
            "uptime_seconds": int(time.time() - APP_START_TIME),
            "active_users_total": int(db.scalar(select(func.count(User.id)).where(User.active.is_(True))) or 0),
            "active_sessions": int(db.scalar(select(func.count(UserSessionRecord.id)).where(UserSessionRecord.status == "Active")) or 0),
            "open_errors": int(db.scalar(select(func.count(SystemErrorRecord.id)).where(SystemErrorRecord.status == "Open")) or 0),
            "open_alerts": int(db.scalar(select(func.count(SystemAlert.id)).where(SystemAlert.status == "Open")) or 0),
            "maintenance_enabled": bool(get_setting_value(db, "maintenance").get("enabled")),
        }

    # --- 9 & 10. Database Backup & Safe Restore ---
    @router.get("/admin/system/backups")
    def list_backups(user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
        _require_admin(user)
        rows = db.scalars(select(BackupMetadata).order_by(BackupMetadata.created_at.desc()).limit(100)).all()
        return [
            {
                "id": b.id,
                "file_name": b.file_name,
                "backup_type": b.backup_type,
                "status": b.status,
                "size_bytes": b.size_bytes,
                "sha256_checksum": b.sha256_checksum,
                "tables_count": b.tables_count,
                "rows_count": b.rows_count,
                "failure_reason": b.failure_reason or "",
                "created_by": (db.get(User, b.created_by).display_name if db.get(User, b.created_by) else ""),
                "created_at": b.created_at,
            }
            for b in rows
        ]

    @router.post("/admin/system/backups", status_code=201)
    def create_backup(user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
        _require_admin(user)
        try:
            meta = _create_json_backup(db, user, "manual_json")
            _audit(db, user, "backup_created", "backup", meta.id, {"file_name": meta.file_name, "rows": meta.rows_count, "size_bytes": meta.size_bytes})
            db.commit()
            db.refresh(meta)
            return {
                "id": meta.id,
                "file_name": meta.file_name,
                "status": meta.status,
                "size_bytes": meta.size_bytes,
                "sha256_checksum": meta.sha256_checksum,
                "tables_count": meta.tables_count,
                "rows_count": meta.rows_count,
            }
        except Exception as exc:
            db.rollback()
            create_system_alert(db, "backup_failure", "critical", "Database Backup Failed", type(exc).__name__)
            db.commit()
            raise HTTPException(500, "Backup creation failed") from exc

    @router.get("/admin/system/backups/{backup_id}/verify")
    def verify_backup(backup_id: int, user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
        _require_admin(user)
        meta = db.get(BackupMetadata, backup_id)
        if not meta:
            raise HTTPException(404, "Backup not found")
        path = (BACKUP_DIR / meta.file_name).resolve()
        if BACKUP_DIR.resolve() not in path.parents or not path.is_file():
            raise HTTPException(404, "Backup file missing on disk")
        actual = hashlib.sha256(path.read_bytes()).hexdigest()
        valid = actual == meta.sha256_checksum
        return {"id": meta.id, "file_name": meta.file_name, "integrity_valid": valid, "expected_sha256": meta.sha256_checksum, "actual_sha256": actual}

    @router.get("/admin/system/backups/{backup_id}/download")
    def download_backup(backup_id: int, user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
        _require_admin(user)
        rate_limiter.check(f"backup_dl:user:{user.id}", max_requests=5, window_seconds=60)
        meta = db.get(BackupMetadata, backup_id)
        if not meta:
            raise HTTPException(404, "Backup not found")
        path = (BACKUP_DIR / meta.file_name).resolve()
        if BACKUP_DIR.resolve() not in path.parents or not path.is_file():
            raise HTTPException(404, "Backup file missing on disk")
        _audit(db, user, "backup_downloaded", "backup", meta.id, {"file_name": meta.file_name})
        record_security_event(db, "backup_downloaded", severity="warning", user_id=user.id, actor_username=user.username, details={"backup_id": meta.id})
        db.commit()
        dl_media = "application/octet-stream" if meta.file_name.endswith(".enc") else "application/json"
        return Response(
            content=path.read_bytes(),
            media_type=dl_media,
            headers={
                "Content-Disposition": f'attachment; filename="{sanitize_filename(meta.file_name, fallback="backup.json")}"',
                "Cache-Control": "private, no-store",
                "X-Content-Type-Options": "nosniff",
            },
        )

    @router.post("/admin/system/backups/{backup_id}/restore")
    def validate_and_restore_backup(
        backup_id: int,
        data: RestoreRequestIn,
        user: User = Depends(authenticated_user),
        db: Session = Depends(get_db),
    ):
        _require_admin(user)
        if data.confirmation.strip() != "RESTORE BACKUP":
            raise HTTPException(400, "Type exactly 'RESTORE BACKUP' to confirm restoration")
        meta = db.get(BackupMetadata, backup_id)
        if not meta:
            raise HTTPException(404, "Backup not found")
        path = (BACKUP_DIR / meta.file_name).resolve()
        if BACKUP_DIR.resolve() not in path.parents or not path.is_file():
            raise HTTPException(404, "Backup file missing on disk")
        raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != meta.sha256_checksum:
            raise HTTPException(409, "Backup integrity check failed (SHA-256 mismatch); restore aborted")
        if meta.file_name.endswith(".enc"):
            safety = _create_json_backup(db, user, "pre_restore_safety")
            db.add(RestoreHistory(
                backup_id=meta.id,
                pre_restore_backup_id=safety.id,
                status="Validated",
                details=f"Encrypted backup checksum verified. Safety backup #{safety.id} saved. Reason: {data.reason}",
                performed_by=user.id,
            ))
            _audit(db, user, "restore_validated_with_safety_backup", "backup", meta.id, {"safety_backup_id": safety.id})
            db.commit()
            return {
                "status": "Validated",
                "message": f"Encrypted backup integrity verified and safety snapshot #{safety.id} created. Decrypt and restore offline via CLI.",
                "pre_restore_backup_id": safety.id,
            }
        parsed = json.loads(raw.decode("utf-8"))
        if not isinstance(parsed, dict) or "tables" not in parsed:
            raise HTTPException(400, "Invalid backup structure")

        # Always create a pre-restore safety snapshot first!
        safety = _create_json_backup(db, user, "pre_restore_safety")
        db.add(RestoreHistory(
            backup_id=meta.id,
            pre_restore_backup_id=safety.id,
            status="Validated",
            details=f"Checksum verified ({len(parsed['tables'])} tables). Safety backup #{safety.id} saved. Reason: {data.reason}",
            performed_by=user.id,
        ))
        _audit(db, user, "restore_validated_with_safety_backup", "backup", meta.id, {"safety_backup_id": safety.id})
        db.commit()
        return {
            "status": "Validated",
            "message": f"Backup integrity verified and pre-restore safety snapshot #{safety.id} created. Live table overwrite is intentionally gated behind offline CLI review to prevent accidental production data loss.",
            "pre_restore_backup_id": safety.id,
        }

    @router.get("/admin/system/restores")
    def list_restore_history(user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
        _require_admin(user)
        rows = db.scalars(select(RestoreHistory).order_by(RestoreHistory.created_at.desc()).limit(100)).all()
        return [
            {
                "id": r.id,
                "backup_id": r.backup_id,
                "pre_restore_backup_id": r.pre_restore_backup_id,
                "status": r.status,
                "details": r.details or "",
                "performed_by": (db.get(User, r.performed_by).display_name if db.get(User, r.performed_by) else ""),
                "created_at": r.created_at,
            }
            for r in rows
        ]

    # --- 13. File & Storage Management ---
    @router.get("/admin/system/storage")
    def storage_overview(user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
        _require_admin(user)

        def _sum_blob(column) -> tuple[int, int]:
            rows = db.scalars(select(column).where(column.is_not(None))).all()
            return len(rows), sum(len(b) for b in rows if b)

        media_c, media_b = _sum_blob(CommunityPostMedia.file_data)
        ev_c, ev_b = _sum_blob(ContributionEvidence.file_data)
        hr_c, hr_b = _sum_blob(StudentHelpRequestAttachment.file_data)
        ph_c, ph_b = _sum_blob(Alumni.profile_photo_data)
        res_c, res_b = _sum_blob(AlumniProfessionalProfile.resume_data)
        cert_c, cert_b = _sum_blob(ContributionCertificate.certificate_pdf)
        backup_files = list(BACKUP_DIR.glob("*.json")) if BACKUP_DIR.exists() else []
        backup_bytes = sum(f.stat().st_size for f in backup_files)
        total_bytes = media_b + ev_b + hr_b + ph_b + res_b + cert_b + backup_bytes

        return {
            "total_bytes": total_bytes,
            "total_mb": round(total_bytes / (1024 * 1024), 2),
            "categories": [
                {"name": "Community Post Media", "files": media_c, "bytes": media_b},
                {"name": "Contribution Evidence", "files": ev_c, "bytes": ev_b},
                {"name": "Private Support Attachments", "files": hr_c, "bytes": hr_b},
                {"name": "Alumni Profile Photos", "files": ph_c, "bytes": ph_b},
                {"name": "Alumni Resumes", "files": res_c, "bytes": res_b},
                {"name": "Issued PDF Certificates", "files": cert_c, "bytes": cert_b},
                {"name": "Database Backups (Server-side)", "files": len(backup_files), "bytes": backup_bytes},
            ],
            "note": "Private user files are stored as protected database BLOBs and never exposed via static public URLs.",
        }

    # --- 14 & 16. Error Monitoring & System Alerts ---
    @router.get("/admin/system/errors")
    def list_errors(status: str = Query(default=""), user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
        _require_admin(user)
        stmt = select(SystemErrorRecord).order_by(SystemErrorRecord.created_at.desc()).limit(200)
        if status:
            stmt = stmt.where(SystemErrorRecord.status == status)
        rows = db.scalars(stmt).all()
        return [
            {
                "id": r.id,
                "category": r.category,
                "severity": r.severity,
                "path": r.path or "",
                "summary": r.summary,
                "status": r.status,
                "resolution_note": r.resolution_note or "",
                "created_at": r.created_at,
            }
            for r in rows
        ]

    @router.patch("/admin/system/errors/{error_id}")
    def update_error(error_id: int, data: ResolutionIn, user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
        _require_admin(user)
        rec = db.get(SystemErrorRecord, error_id)
        if not rec:
            raise HTTPException(404, "Error record not found")
        rec.status = data.status
        rec.resolution_note = data.resolution_note
        rec.reviewed_by = user.id
        db.commit()
        return {"id": rec.id, "status": rec.status}

    @router.get("/admin/system/alerts")
    def list_alerts(status: str = Query(default=""), user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
        _require_admin(user)
        stmt = select(SystemAlert).order_by(SystemAlert.created_at.desc()).limit(200)
        if status:
            stmt = stmt.where(SystemAlert.status == status)
        rows = db.scalars(stmt).all()
        return [
            {
                "id": r.id,
                "alert_type": r.alert_type,
                "severity": r.severity,
                "title": r.title,
                "description": r.description,
                "status": r.status,
                "resolution_note": r.resolution_note or "",
                "created_at": r.created_at,
            }
            for r in rows
        ]

    @router.patch("/admin/system/alerts/{alert_id}")
    def update_alert(alert_id: int, data: ResolutionIn, user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
        _require_admin(user)
        rec = db.get(SystemAlert, alert_id)
        if not rec:
            raise HTTPException(404, "Alert not found")
        rec.status = data.status
        rec.resolution_note = data.resolution_note
        rec.reviewed_by = user.id
        db.commit()
        return {"id": rec.id, "status": rec.status}

    return router
