import io
import unittest
from datetime import date, timedelta

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import get_db
from app.main import api_session_token, app
from app.models import (
    MentorshipActivityLog,
    MentorshipAssignmentHistory,
    StudentHelpRequest,
)
from app.models import (
    Alumni,
    AlumniCommunityPost,
    Base,
    InAppNotification,
    Student,
    User,
)


class MentorshipPlatformTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(self.engine)
        self.factory = sessionmaker(bind=self.engine, autoflush=False, autocommit=False)
        self.db: Session = self.factory()

        self.admin = User(username="m.admin", email="admin@m.org", display_name="Admin User", password_hash="h", role="admin", active=True)
        self.core = User(username="m.core", email="core@m.org", display_name="Core User", password_hash="h", role="core", active=True)
        self.mentor1_user = User(username="m.mentor1", email="mentor1@m.org", display_name="Mentor One", password_hash="h", role="alumni", active=True)
        self.mentor2_user = User(username="m.mentor2", email="mentor2@m.org", display_name="Mentor Two", password_hash="h", role="alumni", active=True)
        self.other_alumni = User(username="m.other", email="other@m.org", display_name="Other Alumni", password_hash="h", role="alumni", active=True)
        self.student1_user = User(username="m.stu1", email="stu1@m.org", display_name="Student One", password_hash="h", role="student", active=True)
        self.student2_user = User(username="m.stu2", email="stu2@m.org", display_name="Student Two", password_hash="h", role="student", active=True)
        self.db.add_all([self.admin, self.core, self.mentor1_user, self.mentor2_user, self.other_alumni, self.student1_user, self.student2_user])
        self.db.flush()

        self.stu1 = Student(
            user_id=self.student1_user.id, full_name="Student One",
            applied_domain="Engineering", department="Computer Science",
            skills="Python, SQL, React", zone_name="Chennai", college="CEG",
        )
        self.stu2 = Student(
            user_id=self.student2_user.id, full_name="Student Two",
            applied_domain="Data Science", department="Statistics",
            skills="Python, Analytics", zone_name="Madurai", college="American College",
        )
        self.alum1 = Alumni(user_id=self.mentor1_user.id, full_name="Mentor One", current_company="Acme", job_title="Senior Engineer", current_city="Chennai")
        self.alum2 = Alumni(user_id=self.mentor2_user.id, full_name="Mentor Two", current_company="DataCorp", job_title="Lead Analyst", current_city="Madurai")
        self.alum3 = Alumni(user_id=self.other_alumni.id, full_name="Other Alumni", current_company="Other", job_title="Dev", current_city="Coimbatore")
        self.db.add_all([self.stu1, self.stu2, self.alum1, self.alum2, self.alum3])
        self.db.commit()

        def override_db():
            yield self.db

        app.dependency_overrides[get_db] = override_db
        self.client = TestClient(app)

    def tearDown(self):
        app.dependency_overrides.pop(get_db, None)
        self.db.close()
        self.engine.dispose()

    def h(self, user: User):
        return {"Authorization": f"Bearer {api_session_token(user)}"}

    def register_and_approve_mentor(self, user: User, domain="Software Engineering", max_students=1, skills=None, expertise=None, location="Chennai"):
        r = self.client.put(
            "/api/mentorship/mentor/me",
            headers=self.h(user),
            json={
                "professional_domain": domain,
                "current_company": "Acme",
                "current_designation": "Engineer",
                "years_experience": 5,
                "technical_skills": skills or ["Python", "SQL"],
                "mentorship_expertise": expertise or ["Python Development", "Career Guidance"],
                "preferred_student_domains": ["Engineering", "Computer Science"],
                "max_students": max_students,
                "available_days": ["Saturday", "Sunday"],
                "available_time_slots": ["18:00-19:00"],
                "mentorship_mode": "Online",
                "preferred_contact_method": "In-app",
                "location": location,
                "motivation": "Happy to help juniors grow.",
                "mentor_status": "Available",
            },
        )
        self.assertEqual(r.status_code, 200, r.text)
        profile_id = r.json()["profile"]["id"]
        a = self.client.patch(
            f"/api/admin/mentorship/mentors/{profile_id}/approval",
            headers=self.h(self.admin),
            json={"approval_status": "Approved", "approval_note": "Verified alumni"},
        )
        self.assertEqual(a.status_code, 200, a.text)
        return profile_id

    def test_full_mentorship_lifecycle_capacity_reassignment_and_analytics(self):
        m1 = self.register_and_approve_mentor(self.mentor1_user, max_students=1)
        m2 = self.register_and_approve_mentor(self.mentor2_user, domain="Data Analytics", max_students=2, location="Madurai")

        # Rule-based recommendation returns disclaimer + score
        rec = self.client.get(f"/api/admin/mentorship/students/{self.stu1.id}/recommendations", headers=self.h(self.admin))
        self.assertEqual(rec.status_code, 200)
        self.assertEqual(rec.json()["method"], "rule_based")
        self.assertGreater(rec.json()["recommendations"][0]["match_score"], 0)

        # Assign stu1 -> m1 (Pending Confirmation)
        asg = self.client.post(
            "/api/admin/mentorship/assignments",
            headers=self.h(self.admin),
            json={"student_id": self.stu1.id, "mentor_profile_id": m1, "assignment_note": "Focus on Python", "auto_activate": False},
        )
        self.assertEqual(asg.status_code, 201, asg.text)
        asg_id = asg.json()["id"]

        # Duplicate active assignment rejected
        dup = self.client.post(
            "/api/admin/mentorship/assignments",
            headers=self.h(self.admin),
            json={"student_id": self.stu1.id, "mentor_profile_id": m2},
        )
        self.assertEqual(dup.status_code, 409)

        # Exceeding m1 capacity (max_students=1) rejected
        over = self.client.post(
            "/api/admin/mentorship/assignments",
            headers=self.h(self.admin),
            json={"student_id": self.stu2.id, "mentor_profile_id": m1},
        )
        self.assertEqual(over.status_code, 409)

        # Mentor accepts assignment
        acc = self.client.post(
            f"/api/mentorship/assignments/{asg_id}/respond",
            headers=self.h(self.mentor1_user),
            json={"decision": "Accept", "note": "Excited to mentor!"},
        )
        self.assertEqual(acc.status_code, 200)
        self.assertEqual(acc.json()["status"], "Active")

        # Learning plan & milestone-computed progress
        plan = self.client.post(
            "/api/mentorship/learning-plans",
            headers=self.h(self.mentor1_user),
            json={
                "student_id": self.stu1.id,
                "title": "Python Backend Mastery",
                "objective": "Learn FastAPI and SQLAlchemy end-to-end.",
                "skill_domain": "Backend",
                "recommended_technologies": ["Python", "FastAPI"],
                "learning_resources": [{"title": "FastAPI Docs", "url": "https://fastapi.tiangolo.com"}],
            },
        )
        self.assertEqual(plan.status_code, 201, plan.text)
        plan_id = plan.json()["id"]
        self.assertEqual(plan.json()["progress_percent"], 0)

        p1 = self.client.post(f"/api/mentorship/learning-plans/{plan_id}/milestones", headers=self.h(self.mentor1_user), json={"title": "Build REST API", "task_type": "Milestone"})
        p2 = self.client.post(f"/api/mentorship/learning-plans/{plan_id}/milestones", headers=self.h(self.mentor1_user), json={"title": "Write Unit Tests", "task_type": "Task"})
        ms1_id, ms2_id = p2.json()["milestones"][0]["id"], p2.json()["milestones"][1]["id"]
        self.assertEqual(p1.json()["progress_percent"], 0)

        u1 = self.client.patch(f"/api/mentorship/milestones/{ms1_id}", headers=self.h(self.student1_user), json={"status": "Completed", "student_submission": "Done"})
        self.assertEqual(u1.json()["progress_percent"], 50)
        u2 = self.client.patch(f"/api/mentorship/milestones/{ms2_id}", headers=self.h(self.student1_user), json={"status": "Completed"})
        self.assertEqual(u2.json()["progress_percent"], 100)
        self.assertEqual(u2.json()["status"], "Completed")
        self.assertIsNotNone(u2.json()["verified_completed_at"])

        # Sessions + conflict detection
        sdate = (date.today() + timedelta(days=2)).isoformat()
        s1 = self.client.post(
            "/api/mentorship/sessions",
            headers=self.h(self.student1_user),
            json={"assignment_id": asg_id, "title": "Intro Call", "session_date": sdate, "start_time": "18:00", "end_time": "19:00", "session_mode": "Online"},
        )
        self.assertEqual(s1.status_code, 201, s1.text)
        conflict = self.client.post(
            "/api/mentorship/sessions",
            headers=self.h(self.mentor1_user),
            json={"student_id": self.stu1.id, "title": "Overlap", "session_date": sdate, "start_time": "18:30", "end_time": "19:30", "session_mode": "Online"},
        )
        self.assertEqual(conflict.status_code, 409)
        done = self.client.patch(f"/api/mentorship/sessions/{s1.json()['id']}", headers=self.h(self.mentor1_user), json={"status": "Completed", "session_notes": "Great start"})
        self.assertEqual(done.json()["status"], "Completed")

        # Anonymous feedback hides author identity
        fb = self.client.post(
            "/api/mentorship/feedback",
            headers=self.h(self.student1_user),
            json={"assignment_id": asg_id, "ratings": {"guidance_quality": 5, "communication": 4}, "suggestions": "Keep it up", "is_anonymous": True},
        )
        self.assertEqual(fb.status_code, 201)
        admin_fb = self.client.get("/api/mentorship/feedback", headers=self.h(self.admin)).json()
        self.assertEqual(admin_fb[0]["author_name"], "Anonymous")

        # Verified Recognition nomination & approval
        rec_nom = self.client.post(
            "/api/admin/mentorship/recognitions",
            headers=self.h(self.admin),
            json={"mentor_profile_id": m1, "badge_title": "Active Mentor", "reason": "Completed session and learning plan."},
        )
        self.assertEqual(rec_nom.status_code, 201, rec_nom.text)
        self.assertEqual(rec_nom.json()["verified_sessions_count"], 1)
        self.assertEqual(rec_nom.json()["verified_plans_count"], 1)
        rec_ok = self.client.patch(f"/api/admin/mentorship/recognitions/{rec_nom.json()['id']}", headers=self.h(self.admin), json={"status": "Approved"})
        self.assertEqual(rec_ok.json()["status"], "Approved")

        # Reassignment records history and frees old mentor capacity
        reas = self.client.post(
            f"/api/admin/mentorship/assignments/{asg_id}/reassign",
            headers=self.h(self.admin),
            json={"new_mentor_profile_id": m2, "reason": "Domain shift to Data Analytics"},
        )
        self.assertEqual(reas.status_code, 200, reas.text)
        self.assertEqual(len(self.db.scalars(select(MentorshipAssignmentHistory)).all()), 3)

        # Analytics reflects actual DB rows
        an = self.client.get("/api/admin/mentorship/analytics", headers=self.h(self.admin)).json()
        self.assertEqual(an["completed_sessions"], 1)
        self.assertEqual(an["verified_completed_learning_plans"], 1)
        self.assertEqual(an["average_satisfaction"], 4.5)

    def test_private_help_request_threads_and_audit_controls(self):
        m1 = self.register_and_approve_mentor(self.mentor1_user, max_students=2)
        hr = self.client.post(
            "/api/mentorship/help-requests",
            headers=self.h(self.student1_user),
            json={
                "title": "Confidential Internship Guidance",
                "category": "Internship Guidance",
                "description": "Need private advice about internship interview prep.",
                "urgency_level": "High",
            },
        )
        self.assertEqual(hr.status_code, 201, hr.text)
        hr_id = hr.json()["id"]

        # Must never appear in public community posts
        self.assertEqual(len(self.db.scalars(select(AlumniCommunityPost)).all()), 0)

        # Other student and unassigned alumni cannot see it
        self.assertEqual(self.client.get("/api/mentorship/help-requests", headers=self.h(self.student2_user)).json(), [])
        self.assertEqual(self.client.get("/api/mentorship/help-requests", headers=self.h(self.other_alumni)).json(), [])

        # Bad magic-byte attachment rejected
        bad = self.client.post(
            f"/api/mentorship/help-requests/{hr_id}/attachments",
            headers=self.h(self.student1_user),
            files={"file": ("evil.pdf", io.BytesIO(b"not a pdf"), "application/pdf")},
        )
        self.assertEqual(bad.status_code, 415)

        # Valid PNG attachment accepted & blocked from other student
        png = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR"
        good = self.client.post(
            f"/api/mentorship/help-requests/{hr_id}/attachments",
            headers=self.h(self.student1_user),
            files={"file": ("note.png", io.BytesIO(png), "image/png")},
        )
        self.assertEqual(good.status_code, 201, good.text)
        att_id = good.json()["id"]
        self.assertEqual(self.client.get(f"/api/mentorship/help-requests/{hr_id}/attachments/{att_id}", headers=self.h(self.student2_user)).status_code, 404)

        # Assign mentor & create private thread
        self.client.patch(f"/api/admin/mentorship/help-requests/{hr_id}", headers=self.h(self.admin), json={"assigned_mentor_user_id": self.mentor1_user.id})
        th = self.client.post(
            "/api/mentorship/threads",
            headers=self.h(self.student1_user),
            json={"help_request_id": hr_id, "subject": "Private Prep", "initial_message": "Can we discuss privately?"},
        )
        self.assertEqual(th.status_code, 201, th.text)
        th_id = th.json()["id"]

        # Admin blocked without escalation reason
        blocked = self.client.get(f"/api/mentorship/threads/{th_id}/messages", headers=self.h(self.admin))
        self.assertEqual(blocked.status_code, 403)

        # Admin allowed WITH escalation reason -> audit log recorded
        allowed = self.client.get(f"/api/mentorship/threads/{th_id}/messages?escalation_reason=Student+support+ticket+review", headers=self.h(self.admin))
        self.assertEqual(allowed.status_code, 200)
        audit = self.db.scalar(select(MentorshipActivityLog).where(MentorshipActivityLog.action == "admin_escalation_thread_read"))
        self.assertIsNotNone(audit)

        # Unassigned alumni always blocked
        self.assertEqual(self.client.get(f"/api/mentorship/threads/{th_id}/messages", headers=self.h(self.other_alumni)).status_code, 403)

        # Student role cannot approve mentors or assign students
        self.assertEqual(self.client.patch(f"/api/admin/mentorship/mentors/{m1}/approval", headers=self.h(self.student1_user), json={"approval_status": "Approved"}).status_code, 403)

        # Recognition without verified contributions fails
        m2 = self.register_and_approve_mentor(self.mentor2_user)
        norec = self.client.post("/api/admin/mentorship/recognitions", headers=self.h(self.admin), json={"mentor_profile_id": m2, "badge_title": "Technical Mentor", "reason": "Premature nomination"})
        self.assertEqual(norec.status_code, 409)

        # Resolve request -> notifies student1, then mark all notifications read
        res_ok = self.client.patch(f"/api/admin/mentorship/help-requests/{hr_id}", headers=self.h(self.admin), json={"status": "Resolved", "resolution_note": "Completed review"})
        self.assertEqual(res_ok.status_code, 200)
        unread_before = self.db.scalars(select(InAppNotification).where(InAppNotification.user_id == self.student1_user.id, InAppNotification.read_at.is_(None))).all()
        self.assertGreater(len(unread_before), 0)
        ra = self.client.post("/api/notifications/read-all", headers=self.h(self.student1_user))
        self.assertEqual(ra.status_code, 200)
        self.assertEqual(len(self.db.scalars(select(InAppNotification).where(InAppNotification.user_id == self.student1_user.id, InAppNotification.read_at.is_(None))).all()), 0)

        # Notification preferences toggle persists
        pref_put = self.client.put("/api/mentorship/notification-preferences", headers=self.h(self.student1_user), json={"assignments": True, "sessions": False, "learning_plans": True, "help_requests": True, "messages": True, "feedback": True})
        self.assertEqual(pref_put.status_code, 200)
        self.assertFalse(self.client.get("/api/mentorship/notification-preferences", headers=self.h(self.student1_user)).json()["sessions"])


if __name__ == "__main__":
    unittest.main()
