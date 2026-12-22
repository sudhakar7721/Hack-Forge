from contextlib import asynccontextmanager
import base64
import hashlib
import hmac
import json
import io
import os
import secrets
import time
from datetime import date, datetime, time as datetime_time, timedelta
from typing import Any
from urllib.parse import urlencode, urlparse

import httpx
try:
    import qrcode
    from qrcode.image.pil import PilImage
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas
    from reportlab.lib import colors
except ImportError:
    qrcode = None
    PilImage = None
    A4 = None
    canvas = None
    colors = None
from fastapi import FastAPI, Depends, File, Header, HTTPException, Query, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse, Response
from sqlalchemy.orm import Session
from sqlalchemy import select, func, text, inspect, Boolean, Text, or_
from sqlalchemy.exc import IntegrityError
from passlib.context import CryptContext

from .account_utils import available_username
from .database import Base, engine, get_db
from .security import (
    client_ip,
    is_production,
    is_safe_external_url,
    login_throttle,
    rate_limiter,
    sanitize_filename,
    validate_base64_attachment,
    validate_base64_image_data_uri,
    validate_password_strength,
    validate_upload_bytes,
)
from .models import (
    User, Student, Alumni, AlumniMembership, AlumniProfessionalProfile, AlumniTimelineEvent,
    ZoneInformation, StudentFeedback, AlumniProject, AlumniAvailability, AlumniCommunityPost,
    AlumniJobOpportunity, AlumniHelpRequest, AlumniConversionHistory, InAppNotification,
    AlumniVolunteerProfile, AlumniVolunteerOpportunity, AlumniVolunteerRegistration,
    AlumniVolunteerContribution, AlumniVolunteerBadge,
    AlumniCareerDevelopment, AlumniCareerSkillPlan, CareerGuidanceRequest,
    CareerMentorAssignment, CareerGuidanceHistory, CareerOpportunity,
    CareerSavedOpportunity, CareerOpportunityApplication, CareerOpportunityReport,
    CareerAnnouncement,
    CommunityPostMedia, CommunityReaction, CommunityComment, AlumniConnection,
    CommunityGroup, CommunityGroupMember, CommunityGroupPost, CollaborationRequest,
    CollaborationResponse, CommunityReport, CommunityModerationAction,
    CommunityNotificationPreference,
    AlumniSpecialTeam, SpecialTeamMember, SpecialTeamApplication,
    ContributionRecord, ContributionEvidence, ContributionAudit, CommunityEvent,
    EventRegistration, ContributionCertificate, CertificateVerificationLog,
)
from .schemas import (
    LoginIn,
    RegisterIn,
    StudentIn,
    AlumniIn,
    CourseCompletionIn,
    ConversionDecisionIn,
    AlumniOnboardingIn,
    AlumniMembershipIn,
    AlumniMembershipStatusIn,
    AlumniProfileIn,
    AlumniProfessionalProfileIn,
    AlumniTimelineEventIn,
    ALUMNI_VOLUNTEERING_INTERESTS,
    ALUMNI_CAREER_SUPPORT_INTERESTS,
    ALUMNI_VOLUNTEERING_AREAS,
    VOLUNTEER_BADGE_TYPES,
    AlumniVolunteerProfileIn,
    AlumniVolunteerOpportunityIn,
    AlumniVolunteerRegistrationDecisionIn,
    AlumniVolunteerContributionIn,
    AlumniVolunteerContributionReviewIn,
    ALUMNI_CAREER_GOALS,
    CAREER_OPPORTUNITY_TYPES,
    AlumniCareerDevelopmentIn,
    AlumniCareerSkillPlanIn,
    CareerGuidanceRequestIn,
    CareerGuidanceAssignmentIn,
    CareerGuidanceStatusIn,
    CareerOpportunityIn,
    CareerOpportunityStatusIn,
    CareerOpportunityApplicationIn,
    CareerOpportunityReportIn,
    CareerOpportunityReportResolutionIn,
    CareerAnnouncementIn,
    CommunityPostIn, CommunityReactionIn, CommunityCommentIn,
    CommunityConnectionIn, CommunityConnectionStatusIn, CommunityGroupIn,
    CommunityGroupPostIn, CollaborationRequestIn, CollaborationResponseIn,
    CollaborationStatusIn, CommunityReportIn, CommunityModerationIn,
    CommunityNotificationPreferenceIn,
    SpecialTeamIn, SpecialTeamApplicationIn, SpecialTeamApplicationDecisionIn,
    ContributionIn, ContributionSubmitIn, ContributionVerificationIn,
    CommunityEventIn, EventFeedbackIn, CertificateIssueIn, CertificateRevokeIn,
)

pwd = CryptContext(schemes=["bcrypt"], deprecated="auto")

ALUMNI_ASSOCIATION_BENEFITS = [
    {"title": "Stay connected", "description": "Reconnect with college, juniors and batchmates."},
    {"title": "Grow together", "description": "Find mentorship, job referrals and practical career guidance."},
    {"title": "Be in the room", "description": "Get invitations to Alumni Meets, events, webinars and Maatram projects."},
    {"title": "Give back your way", "description": "Contribute as a volunteer, anchor, guest speaker or one-to-one mentor."},
    {"title": "Open new doors", "description": "Access exclusive job postings and professional networking."},
    {"title": "Lift the next generation", "description": "Help juniors grow professionally and personally."},
    {"title": "Make a wider impact", "description": "Join community development and special Maatram projects."},
]

ALUMNI_ASSOCIATION_HIGHLIGHTS = [
    "A lifelong connection to Maatram and your batch",
    "Mentoring, referrals and career support",
    "Invitations to events, webinars and Alumni Meets",
    "Meaningful ways to volunteer and share expertise",
    "A stronger professional network that helps juniors thrive",
]

MEMBERSHIP_PROFILE_FIELDS = (
    "full_name", "batch", "department", "passing_year", "phone", "personal_email",
    "current_city", "linkedin_profile", "career_status",
)


def github_session_secret() -> str:
    secret = (os.getenv("GITHUB_SESSION_SECRET") or "").strip()
    if is_production():
        if not secret or len(secret) < 32 or secret.lower().startswith("replace-with"):
            raise RuntimeError("Set a strong GITHUB_SESSION_SECRET of at least 32 characters before running in production")
        return secret
    if secret and not secret.lower().startswith("replace-with"):
        return secret
    return LOCAL_SESSION_SECRET


LOCAL_SESSION_SECRET = secrets.token_urlsafe(48)
DUMMY_BCRYPT_HASH = pwd.hash("maatram-timing-equalizer-never-matches")
_PENDING_RESET_OTPS: dict[str, dict[str, Any]] = {}


def _is_production() -> bool:
    return is_production()


def github_session_token(user: User, lifetime: int = 60 * 60 * 8) -> str:
    payload = f"{user.id}.{int(time.time()) + lifetime}.{user.role}.{user.display_name}".encode("utf-8")
    encoded = base64.urlsafe_b64encode(payload).decode("ascii").rstrip("=")
    signature = hmac.new(github_session_secret().encode("utf-8"), encoded.encode("ascii"), hashlib.sha256).hexdigest()
    return f"{encoded}.{signature}"


def read_github_session(token: str | None) -> dict | None:
    if not token or "." not in token:
        return None
    encoded, signature = token.rsplit(".", 1)
    expected = hmac.new(github_session_secret().encode("utf-8"), encoded.encode("ascii"), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(signature, expected):
        return None
    try:
        padding = "=" * (-len(encoded) % 4)
        raw = base64.urlsafe_b64decode(encoded + padding).decode("utf-8")
        parts = raw.split(".", 3)
        if len(parts) == 4:
            user_id, expires_at, role, display_name = parts
            if int(expires_at) < int(time.time()):
                return None
            return {"id": int(user_id), "role": role, "display_name": display_name}
        return None
    except (ValueError, UnicodeDecodeError):
        return None


def api_session_token(user: User, lifetime: int = 60 * 60 * 8, *, session_nonce: str | None = None) -> str:
    if session_nonce:
        payload = f"{user.id}.{int(time.time()) + lifetime}.{session_nonce}".encode("ascii")
    else:
        payload = f"{user.id}.{int(time.time()) + lifetime}".encode("ascii")
    encoded = base64.urlsafe_b64encode(payload).decode("ascii").rstrip("=")
    signature = hmac.new(github_session_secret().encode("utf-8"), encoded.encode("ascii"), hashlib.sha256).hexdigest()
    return f"{encoded}.{signature}"


def create_tracked_session(user: User, db: Session, user_agent: str = "api", lifetime: int = 60 * 60 * 8) -> str:
    from .platform_routers import hash_token
    from .models import UserSessionRecord
    nonce = secrets.token_hex(16)
    token = api_session_token(user, lifetime=lifetime, session_nonce=nonce)
    db.add(UserSessionRecord(
        user_id=user.id,
        token_hash=hash_token(token),
        user_agent=(user_agent or "api")[:255],
        status="Active",
        expires_at=datetime.now() + timedelta(seconds=lifetime),
    ))
    return token


def _parse_api_session_token(token: str | None) -> tuple[int | None, bool]:
    if not token or "." not in token:
        return None, False
    encoded, signature = token.rsplit(".", 1)
    expected = hmac.new(github_session_secret().encode("utf-8"), encoded.encode("ascii"), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(signature, expected):
        return None, False
    try:
        payload = base64.urlsafe_b64decode(encoded + "=" * (-len(encoded) % 4)).decode("ascii")
        parts = payload.split(".", 2)
        if len(parts) not in {2, 3}:
            return None, False
        user_id, expires_at = parts[0], parts[1]
        if int(expires_at) < int(time.time()):
            return None, False
        return int(user_id), len(parts) == 3
    except (ValueError, UnicodeDecodeError):
        return None, False


def api_session_user_id(token: str | None) -> int | None:
    user_id, _ = _parse_api_session_token(token)
    return user_id


def authenticated_user(
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> User:
    scheme, _, token = (authorization or "").partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise HTTPException(401, "Sign in to continue")
    user_id, is_tracked = _parse_api_session_token(token)
    user = db.get(User, user_id) if user_id else None
    if not user or not user.active:
        raise HTTPException(401, "Sign in to continue")
    from .platform_routers import hash_token
    from .models import UserSessionRecord
    th = hash_token(token)
    sess = db.scalar(select(UserSessionRecord).where(UserSessionRecord.token_hash == th))
    now = datetime.now()
    if is_tracked or _is_production():
        if sess is None or sess.status != "Active" or (sess.expires_at and sess.expires_at < now):
            raise HTTPException(401, "Session has expired or been revoked. Please sign in again.")
        if not sess.last_activity or (now - sess.last_activity).total_seconds() >= 60:
            sess.last_activity = now
            db.commit()
    elif sess is not None:
        if sess.status != "Active" or (sess.expires_at and sess.expires_at < now):
            raise HTTPException(401, "Session has been revoked. Please sign in again.")
        if not sess.last_activity or (now - sess.last_activity).total_seconds() >= 60:
            sess.last_activity = now
            db.commit()
    return user


def require_admin(user: User = Depends(authenticated_user)) -> User:
    if user.role != "admin":
        raise HTTPException(403, "Administrator access is required")
    return user


# Existing databases are upgraded additively: no table or record is dropped.
def migrate_schema():
    inspector = inspect(engine)
    table_names = set(inspector.get_table_names())
    aliases = {
        "students": {
            "dob": "date_of_birth", "previous_school": "school_name",
            "tenth_mark": "tenth_marks", "twelfth_mark": "twelfth_marks",
            "applied_domain": "domain", "college": "college_name",
            "application_status": "admission_status", "academic_details": "academic_performance",
            "self_learning_details": "self_learning", "zone_name": "zone", "fees_details": "fees",
        },
        "alumni": {
            "current_company": "company_name", "job_title": "job_role", "work_location": "current_location",
        },
        "zone_information": {"message": "description", "sender_name": "zone_incharge"},
        "student_feedback": {"message": "feedback"},
    }

    # Add any model columns missing from a previously-created table.
    added_columns = {}
    preparer = engine.dialect.identifier_preparer
    with engine.begin() as conn:
        for table in Base.metadata.sorted_tables:
            if table.name not in table_names:
                continue
            existing = {c["name"] for c in inspector.get_columns(table.name)}
            added_columns[table.name] = set()
            for column in table.columns:
                if column.name in existing:
                    continue
                col_type = column.type.compile(dialect=engine.dialect)
                default_sql = ""
                if column.server_default is not None:
                    server_default = column.server_default.arg
                    if isinstance(server_default, str):
                        if isinstance(column.type, Boolean) and server_default in {"0", "1"}:
                            default_sql = f" DEFAULT {server_default}"
                        else:
                            default_sql = " DEFAULT '" + server_default.replace("'", "''") + "'"
                    else:
                        default_sql = f" DEFAULT {server_default}"
                elif column.default is not None and not callable(column.default.arg) and not isinstance(column.type, Text):
                    value = column.default.arg
                    if isinstance(value, str):
                        value = "'" + value.replace("'", "''") + "'"
                    elif isinstance(value, bool):
                        value = "1" if value else "0"
                    default_sql = f" DEFAULT {value}"
                table_sql = preparer.quote(table.name)
                column_sql = preparer.quote(column.name)
                conn.execute(text(f"ALTER TABLE {table_sql} ADD COLUMN {column_sql} {col_type}{default_sql}"))
                existing.add(column.name)
                added_columns[table.name].add(column.name)

        if "users" in table_names:
            user_columns = {c["name"] for c in inspector.get_columns("users")}
            if "username" in user_columns or "username" in added_columns.get("users", set()):
                conn.execute(text("UPDATE users SET username=email WHERE username IS NULL OR username=''"))
        if {"users", "alumni"}.issubset(table_names):
            alumni_rows = conn.execute(text("SELECT id, user_id, full_name FROM alumni")).fetchall()
            user_rows = conn.execute(text("SELECT id, full_name FROM users WHERE role='alumni'")).fetchall()
            users_by_name: dict[str, list[int]] = {}
            for uid, full_name in user_rows:
                key = (full_name or "").strip().lower()
                if key:
                    users_by_name.setdefault(key, []).append(uid)
            alumni_by_name: dict[str, list[tuple[int, int | None]]] = {}
            assigned_user_ids = {uid for _, uid, _ in alumni_rows if uid is not None}
            for aid, uid, full_name in alumni_rows:
                key = (full_name or "").strip().lower()
                if key:
                    alumni_by_name.setdefault(key, []).append((aid, uid))
            for key, matching_alumni in alumni_by_name.items():
                matching_users = users_by_name.get(key, [])
                if len(matching_alumni) == 1 and len(matching_users) == 1:
                    aid, current_uid = matching_alumni[0]
                    target_uid = matching_users[0]
                    if current_uid is None and target_uid not in assigned_user_ids:
                        conn.execute(
                            text("UPDATE alumni SET user_id = :uid WHERE id = :aid"),
                            {"uid": target_uid, "aid": aid},
                        )
                        assigned_user_ids.add(target_uid)

    inspector = inspect(engine)
    if "users" in inspector.get_table_names():
        username_indexes = {
            index["name"] for index in inspector.get_indexes("users")
            if index.get("unique") and [column.lower() for column in index.get("column_names", [])] == ["username"]
        }
        if not username_indexes:
            index_sql = preparer.quote("ix_users_username")
            users_sql = preparer.quote("users")
            username_sql = preparer.quote("username")
            with engine.begin() as conn:
                conn.execute(text(f"CREATE UNIQUE INDEX {index_sql} ON {users_sql} ({username_sql})"))
    if "alumni" in inspector.get_table_names():
        alumni_columns = {column["name"] for column in inspector.get_columns("alumni")}
        alumni_user_indexes = {
            index["name"] for index in inspector.get_indexes("alumni")
            if index.get("unique") and [column.lower() for column in index.get("column_names", [])] == ["user_id"]
        }
        if "user_id" in alumni_columns and not alumni_user_indexes:
            alumni_sql = preparer.quote("alumni")
            user_id_sql = preparer.quote("user_id")
            with engine.begin() as conn:
                duplicate = conn.execute(text(
                    "SELECT user_id FROM alumni WHERE user_id IS NOT NULL "
                    "GROUP BY user_id HAVING COUNT(*) > 1 LIMIT 1"
                )).first()
                if duplicate:
                    raise RuntimeError("Cannot enforce one Alumni profile per account: duplicate alumni.user_id values exist")
                index_sql = preparer.quote("uq_alumni_user_id")
                conn.execute(text(f"CREATE UNIQUE INDEX {index_sql} ON {alumni_sql} ({user_id_sql})"))

    # Transfer values from the legacy column names into the current UI/API fields.
    inspector = inspect(engine)
    with engine.begin() as conn:
        for table_name, mapping in aliases.items():
            if table_name not in inspector.get_table_names():
                continue
            existing = {c["name"] for c in inspector.get_columns(table_name)}
            table_sql = preparer.quote(table_name)
            for target, source in mapping.items():
                if target in existing and source in existing:
                    target_sql, source_sql = preparer.quote(target), preparer.quote(source)
                    if target in added_columns.get(table_name, set()):
                        where_sql = f"{source_sql} IS NOT NULL"
                    else:
                        where_sql = f"({target_sql} IS NULL OR {target_sql} = '') AND {source_sql} IS NOT NULL"
                    conn.execute(text(f"UPDATE {table_sql} SET {target_sql} = {source_sql} WHERE {where_sql}"))
        # Translate older application statuses into labels expected by the UI.
        if "students" in inspector.get_table_names():
            conn.execute(text("UPDATE students SET application_status='Waiting List' WHERE lower(application_status)='pending'"))
            conn.execute(text("UPDATE students SET application_status='Approved' WHERE lower(application_status)='approved'"))
            conn.execute(text("UPDATE students SET application_status='Declined' WHERE lower(application_status) IN ('rejected','declined')"))
        if "alumni" in inspector.get_table_names() and "placement_status" in {c["name"] for c in inspector.get_columns("alumni")}:
            conn.execute(text("UPDATE alumni SET placed=1 WHERE lower(placement_status) IN ('placed','yes','true')"))
            conn.execute(text("UPDATE alumni SET placed=0 WHERE lower(placement_status) IN ('not_placed','not placed','no','false')"))
        if "student_feedback" in inspector.get_table_names() and "student_name" in {c["name"] for c in inspector.get_columns("student_feedback")}:
            conn.execute(text("UPDATE student_feedback SET student_name=(SELECT full_name FROM students WHERE students.id=student_feedback.student_id) WHERE student_name IS NULL OR student_name=''"))


def safe_verify(password: str, hashed: str | None) -> bool:
    if not hashed:
        return False
    try:
        return pwd.verify(password, hashed)
    except (ValueError, TypeError):
        return False


@asynccontextmanager
async def lifespan(app: FastAPI):
    if os.getenv("ENVIRONMENT", "").lower() == "production":
        github_session_secret()
    Base.metadata.create_all(bind=engine)
    migrate_schema()
    yield


_ENABLE_DOCS = (not _is_production()) or (os.getenv("ENABLE_API_DOCS", "").strip().lower() == "true")
_CORS_ORIGINS = [
    origin.strip()
    for origin in os.getenv("CORS_ALLOWED_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(",")
    if origin.strip() and origin.strip() != "*"
] or ["http://localhost:5173", "http://127.0.0.1:5173"]

app = FastAPI(
    title="Maatram - Student Lifecycle API",
    version="1.1.0",
    description="Role-based student lifecycle and alumni management API",
    lifespan=lifespan,
    docs_url="/docs" if _ENABLE_DOCS else None,
    redoc_url="/redoc" if _ENABLE_DOCS else None,
    openapi_url="/openapi.json" if _ENABLE_DOCS else None,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=_CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "Accept", "X-Requested-With"],
)


def student_dict(student: Student):
    return {column.name: getattr(student, column.name) for column in student.__table__.columns}


def student_response(student: Student, user: User):
    if user.role != "alumni":
        return student_dict(student)
    visible_fields = (
        "id", "full_name", "application_number", "registration_number", "college", "college_name",
        "department", "zone_name", "zone_incharge", "current_cgpa", "passed_out_year",
        "passing_month", "course", "skills", "linkedin_url", "github_url", "course_completion_status",
    )
    result = {key: getattr(student, key) for key in visible_fields}
    result["user_id"] = student.user_id if student.user_id == user.id else None
    return result


def alumni_dict(alumni: Alumni):
    return {column.name: getattr(alumni, column.name) for column in alumni.__table__.columns}


def volunteer_badges_for_user(user_id: int | None, db: Session) -> list[dict[str, Any]]:
    if user_id is None:
        return []
    rows = db.scalars(
        select(AlumniVolunteerBadge)
        .where(AlumniVolunteerBadge.user_id == user_id)
        .order_by(AlumniVolunteerBadge.earned_at.asc())
    ).all()
    return [{
        "id": badge.id,
        "badge_type": badge.badge_type,
        "earned_at": badge.earned_at,
    } for badge in rows]


def public_alumni_dict(alumni: Alumni):
    return {
        key: getattr(alumni, key) for key in (
            "id", "student_id", "full_name", "placed", "current_company", "job_title",
            "work_location", "department", "passing_year", "passing_month", "career_status",
        )
    }


def info_dict(item: ZoneInformation):
    return {column.name: getattr(item, column.name) for column in item.__table__.columns}


def feedback_dict(item: StudentFeedback):
    return {column.name: getattr(item, column.name) for column in item.__table__.columns}


@app.get("/api/health")
def health():
    return {"status": "ok", "service": "Maatram - Student Lifecycle API"}


@app.post("/api/auth/login")
def login(data: LoginIn, db: Session = Depends(get_db), request: Request = None):
    from .platform_routers import record_security_event
    ip = client_ip(request)
    rate_limiter.check(f"login:ip:{ip}", max_requests=20, window_seconds=60)
    identifier = data.username.strip().lower()
    throttle_key = f"{ip}:{identifier}"
    login_throttle.check_allowed(throttle_key)

    user = db.scalar(select(User).where(
        or_(User.username == identifier, func.lower(User.email) == identifier),
        User.active.is_(True),
    ))
    password_ok = safe_verify(data.password, user.password_hash if user else DUMMY_BCRYPT_HASH)
    if not user or not password_ok:
        failures = login_throttle.record_failure(throttle_key)
        record_security_event(
            db, "login_failed",
            severity="warning" if failures < 5 else "critical",
            actor_username=identifier, outcome="denied",
            details={"ip": ip, "failure_count": failures},
        )
        db.commit()
        raise HTTPException(401, "Email/username or password is incorrect")
    if data.role and user.role != data.role:
        record_security_event(db, "login_role_mismatch", severity="warning", user_id=user.id, actor_username=data.username, outcome="denied", details={"ip": ip})
        db.commit()
        raise HTTPException(403, "Choose the correct login type for this account")
    login_throttle.record_success(throttle_key)
    ua = (request.headers.get("user-agent") if request else "api") or "api"
    token = create_tracked_session(user, db, user_agent=ua)
    record_security_event(db, "login_success", severity="info", user_id=user.id, actor_username=user.username, outcome="success", details={"ip": ip})
    db.commit()
    return {"id": user.id, "username": user.username, "role": user.role, "display_name": user.display_name,
            "phone": user.phone, "access_token": token, "message": "Login successful"}


@app.post("/api/auth/register", status_code=201)
def register(data: RegisterIn, request: Request, db: Session = Depends(get_db)):
    from .platform_routers import get_setting_value, record_security_event
    ip = client_ip(request)
    rate_limiter.check(f"register:ip:{ip}", max_requests=10, window_seconds=300)
    general_cfg = get_setting_value(db, "general")
    if not bool(general_cfg.get("public_registration_enabled", True)):
        raise HTTPException(403, "Public self-registration is currently disabled. Contact an administrator.")
    if db.scalar(select(User).where(User.email == data.email)):
        raise HTTPException(409, "An account with this email already exists")
    if db.scalar(select(User).where(User.username == data.username)):
        raise HTTPException(409, "That username is already taken")
    if db.scalar(select(User).where(User.phone == data.phone)):
        raise HTTPException(409, "An account with this phone number already exists")

    user = User(
        username=data.username,
        email=data.email,
        display_name=data.full_name,
        phone=data.phone,
        password_hash=pwd.hash(data.password),
        role="student",
        active=True,
    )
    try:
        db.add(user)
        db.flush()
        db.add(Student(user_id=user.id, full_name=data.full_name, email=data.email, phone=data.phone))
        ua = request.headers.get("user-agent") or "api"
        token = create_tracked_session(user, db, user_agent=ua)
        record_security_event(db, "account_registered", severity="info", user_id=user.id, actor_username=user.username, outcome="success", details={"ip": ip})
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409, "An account with this username, email, or phone number already exists") from exc

    db.refresh(user)
    return {"id": user.id, "username": user.username, "role": user.role, "display_name": user.display_name,
            "phone": user.phone, "access_token": token, "message": "Student account created successfully"}


@app.get("/api/auth/google/status")
def google_auth_status():
    client_id = os.getenv("GOOGLE_CLIENT_ID", "").strip()
    client_secret = os.getenv("GOOGLE_CLIENT_SECRET", "").strip()
    return {"configured": bool(client_id and client_secret)}


@app.get("/api/auth/google/login")
def google_login(login_hint: str = Query(default="", max_length=160)):
    client_id = os.getenv("GOOGLE_CLIENT_ID", "").strip()
    client_secret = os.getenv("GOOGLE_CLIENT_SECRET", "").strip()
    if not client_id or not client_secret:
        raise HTTPException(
            503,
            "Google sign-in is not configured yet. Add GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET to backend/.env.",
        )
    state = secrets.token_urlsafe(32)
    params_dict = {
        "client_id": client_id,
        "redirect_uri": os.getenv("GOOGLE_REDIRECT_URI", "http://localhost:8000/api/auth/google/callback"),
        "response_type": "code",
        "scope": "openid email profile",
        "state": state,
        "prompt": "select_account",
        "access_type": "online",
    }
    hint = login_hint.strip().lower()
    if hint and "@" in hint and " " not in hint:
        params_dict["login_hint"] = hint
    params = urlencode(params_dict)
    response = RedirectResponse(f"https://accounts.google.com/o/oauth2/v2/auth?{params}", status_code=302)
    response.set_cookie(
        "google_oauth_state",
        state,
        httponly=True,
        samesite="lax",
        secure=_is_production(),
        max_age=600,
    )
    return response


@app.get("/api/auth/google/callback")
async def google_callback(
    request: Request,
    code: str = Query(default=""),
    state: str = Query(default=""),
    error: str = Query(default=""),
    db: Session = Depends(get_db),
):
    from .platform_routers import record_security_event
    frontend_url = os.getenv("GOOGLE_FRONTEND_URL", os.getenv("GITHUB_FRONTEND_URL", "http://localhost:5173")).rstrip("/")
    if error or not code:
        return RedirectResponse(f"{frontend_url}/?auth_error=cancelled", status_code=302)

    expected_state = request.cookies.get("google_oauth_state")
    if not expected_state or not state or not hmac.compare_digest(state, expected_state):
        raise HTTPException(400, "Invalid or expired Google sign-in state")

    client_id = os.getenv("GOOGLE_CLIENT_ID", "").strip()
    client_secret = os.getenv("GOOGLE_CLIENT_SECRET", "").strip()
    if not client_id or not client_secret:
        raise HTTPException(503, "Google sign-in is not configured")

    async with httpx.AsyncClient(timeout=15) as client:
        token_response = await client.post(
            "https://oauth2.googleapis.com/token",
            data={
                "client_id": client_id,
                "client_secret": client_secret,
                "code": code,
                "grant_type": "authorization_code",
                "redirect_uri": os.getenv("GOOGLE_REDIRECT_URI", "http://localhost:8000/api/auth/google/callback"),
            },
        )
        token_response.raise_for_status()
        access_token = token_response.json().get("access_token")
        if not access_token:
            raise HTTPException(401, "Google did not return an access token")

        userinfo_response = await client.get(
            "https://openidconnect.googleapis.com/v1/userinfo",
            headers={"Authorization": f"Bearer {access_token}"},
        )
        userinfo_response.raise_for_status()
        profile = userinfo_response.json()

    email = str(profile.get("email") or "").strip().lower()
    email_verified = bool(profile.get("email_verified"))
    if not email or not email_verified:
        record_security_event(db, "google_login_unverified", severity="warning", actor_username=email[:100], outcome="denied")
        db.commit()
        response = RedirectResponse(f"{frontend_url}/?auth_error=unverified", status_code=302)
        response.delete_cookie("google_oauth_state")
        return response

    user = db.scalar(select(User).where(func.lower(User.email) == email))
    if not user:
        record_security_event(db, "google_login_unregistered", severity="warning", actor_username=email[:100], outcome="denied")
        db.commit()
        response = RedirectResponse(f"{frontend_url}/?auth_error=unregistered", status_code=302)
        response.delete_cookie("google_oauth_state")
        return response
    if not user.active:
        record_security_event(db, "google_login_inactive", severity="warning", user_id=user.id, actor_username=user.username, outcome="denied")
        db.commit()
        response = RedirectResponse(f"{frontend_url}/?auth_error=inactive", status_code=302)
        response.delete_cookie("google_oauth_state")
        return response

    record_security_event(db, "google_login_success", severity="info", user_id=user.id, actor_username=user.username, outcome="success")
    db.commit()
    response = RedirectResponse(frontend_url, status_code=302)
    response.set_cookie(
        "google_session",
        github_session_token(user),
        httponly=True,
        samesite="lax",
        secure=_is_production(),
        max_age=60 * 60 * 8,
    )
    response.delete_cookie("google_oauth_state")
    return response


@app.get("/api/auth/google/session")
def google_session(request: Request, db: Session = Depends(get_db)) -> dict | None:
    session = read_github_session(request.cookies.get("google_session"))
    if not session:
        return None
    user = db.get(User, session["id"])
    if not user or not user.active:
        return None
    ua = request.headers.get("user-agent") or "google-oauth"
    token = create_tracked_session(user, db, user_agent=ua)
    db.commit()
    return {
        "id": user.id,
        "username": user.username,
        "role": user.role,
        "display_name": user.display_name,
        "phone": user.phone,
        "access_token": token,
        "message": "Google sign-in successful",
    }


@app.get("/api/auth/github/login")
def github_login(role: str = "student"):
    client_id = os.getenv("GITHUB_CLIENT_ID", "").strip()
    if not client_id:
        raise HTTPException(503, "GitHub sign-in is not configured")
    if role not in {"student", "alumni", "admin", "core"}:
        raise HTTPException(400, "Invalid account type")
    state = secrets.token_urlsafe(32)
    params = urlencode({
        "client_id": client_id,
        "redirect_uri": os.getenv("GITHUB_REDIRECT_URI", "http://localhost:8000/api/auth/github/callback"),
        "scope": "read:user user:email",
        "state": state,
    })
    response = RedirectResponse(f"https://github.com/login/oauth/authorize?{params}", status_code=302)
    secure_cookie = _is_production()
    response.set_cookie("github_oauth_state", state, httponly=True, samesite="lax", secure=secure_cookie, max_age=600)
    response.set_cookie("github_oauth_role", "student", httponly=True, samesite="lax", secure=secure_cookie, max_age=600)
    return response


@app.get("/api/auth/github/callback")
async def github_callback(request: Request, code: str, state: str, db: Session = Depends(get_db)):
    expected_state = request.cookies.get("github_oauth_state")
    if not expected_state or not hmac.compare_digest(state, expected_state):
        raise HTTPException(400, "Invalid or expired GitHub sign-in state")

    role = request.cookies.get("github_oauth_role", "student")
    if role not in {"student", "alumni", "admin", "core"}:
        raise HTTPException(400, "Invalid account type")

    client_id = os.getenv("GITHUB_CLIENT_ID", "").strip()
    client_secret = os.getenv("GITHUB_CLIENT_SECRET", "").strip()
    if not client_id or not client_secret:
        raise HTTPException(503, "GitHub sign-in is not configured")

    async with httpx.AsyncClient(timeout=15) as client:
        token_response = await client.post(
            "https://github.com/login/oauth/access_token",
            headers={"Accept": "application/json"},
            data={
                "client_id": client_id,
                "client_secret": client_secret,
                "code": code,
                "redirect_uri": os.getenv("GITHUB_REDIRECT_URI", "http://localhost:8000/api/auth/github/callback"),
            },
        )
        token_response.raise_for_status()
        token_data = token_response.json()
        access_token = token_data.get("access_token")
        if not access_token:
            raise HTTPException(401, "GitHub did not return an access token")

        headers = {"Authorization": f"Bearer {access_token}", "Accept": "application/json"}
        profile_response = await client.get("https://api.github.com/user", headers=headers)
        profile_response.raise_for_status()
        profile = profile_response.json()

        email = profile.get("email")
        if not email:
            emails_response = await client.get("https://api.github.com/user/emails", headers=headers)
            emails_response.raise_for_status()
            for item in emails_response.json():
                if item.get("verified") and item.get("primary"):
                    email = item.get("email")
                    break
            email = email or f"{profile['login']}@users.noreply.github.com"

    email = str(email).strip().lower()
    display_name = str(profile.get("name") or profile.get("login") or "GitHub User").strip()
    user = db.scalar(select(User).where(User.email == email))
    if user:
        if not user.active:
            raise HTTPException(403, "This account is deactivated. Contact an administrator.")
        user.display_name = display_name
    else:
        github_username = available_username(db, str(profile.get("login") or email.split("@", 1)[0]), User)
        user = User(
            username=github_username,
            email=email,
            password_hash=pwd.hash(secrets.token_urlsafe(32)),
            role="student",
            display_name=display_name,
            active=True,
        )
        db.add(user)
    db.commit()
    db.refresh(user)

    frontend_url = os.getenv("GITHUB_FRONTEND_URL", "http://localhost:5173").rstrip("/")
    response = RedirectResponse(frontend_url, status_code=302)
    response.set_cookie("github_session", github_session_token(user), httponly=True, samesite="lax", secure=_is_production(), max_age=60 * 60 * 8)
    response.delete_cookie("github_oauth_state")
    response.delete_cookie("github_oauth_role")
    return response


@app.get("/api/auth/github/session")
def github_session(request: Request, db: Session = Depends(get_db)) -> dict | None:
    session = read_github_session(request.cookies.get("github_session"))
    if not session:
        return None
    user = db.get(User, session["id"])
    if not user or not user.active:
        return None
    ua = request.headers.get("user-agent") or "github-oauth"
    token = create_tracked_session(user, db, user_agent=ua)
    db.commit()
    return {"id": user.id, "username": user.username, "role": user.role,
            "display_name": user.display_name, "phone": user.phone,
            "access_token": token, "message": "GitHub sign-in successful"}


@app.get("/api/auth/session")
def current_session(user: User = Depends(authenticated_user)):
    return {"id": user.id, "username": user.username, "role": user.role,
            "display_name": user.display_name, "phone": user.phone}


@app.post("/api/auth/logout")
def logout(
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
):
    from .platform_routers import hash_token, record_security_event
    from .models import UserSessionRecord
    scheme, _, token = (authorization or "").partition(" ")
    if scheme.lower() == "bearer" and token:
        sess = db.scalar(select(UserSessionRecord).where(UserSessionRecord.token_hash == hash_token(token)))
        if sess and sess.status == "Active":
            sess.status = "Revoked"
            sess.revoked_at = datetime.now()
            sess.revoked_by = sess.user_id
            record_security_event(db, "logout", severity="info", user_id=sess.user_id, outcome="success")
            db.commit()
    response = JSONResponse({"message": "Signed out successfully"})
    response.delete_cookie("github_session")
    response.delete_cookie("google_session")
    return response


@app.post("/api/auth/github/logout")
def github_logout(authorization: str | None = Header(default=None), db: Session = Depends(get_db)):
    from .platform_routers import hash_token
    from .models import UserSessionRecord
    scheme, _, token = (authorization or "").partition(" ")
    if scheme.lower() == "bearer" and token:
        sess = db.scalar(select(UserSessionRecord).where(UserSessionRecord.token_hash == hash_token(token)))
        if sess and sess.status == "Active":
            sess.status = "Revoked"
            sess.revoked_at = datetime.now()
            sess.revoked_by = sess.user_id
            db.commit()
    response = RedirectResponse("/api/health", status_code=302)
    response.delete_cookie("github_session")
    return response


@app.post("/api/auth/forgot-password")
def forgot_password(payload: dict, request: Request, db: Session = Depends(get_db)):
    ip = client_ip(request)
    rate_limiter.check(f"forgot:ip:{ip}", max_requests=10, window_seconds=300)
    phone = str(payload.get("phone", "")).strip()
    if len(phone) < 8 or len(phone) > 20:
        raise HTTPException(400, "Enter a valid phone number")
    rate_limiter.check(f"forgot:phone:{phone}", max_requests=5, window_seconds=600)
    user = db.scalar(select(User).where(User.phone == phone, User.active.is_(True)))
    if not user:
        # Generic response prevents phone-number account enumeration.
        return {"message": "If an active account matches that phone number, a one-time reset code has been generated."}
    otp = f"{secrets.randbelow(900000) + 100000}"
    _PENDING_RESET_OTPS[phone] = {
        "user_id": user.id,
        "otp_hash": hashlib.sha256(otp.encode("ascii")).hexdigest(),
        "expires_at": time.time() + 600,
        "attempts": 0,
    }
    if _is_production():
        return {"message": "If an active account matches that phone number, a one-time reset code has been generated. Configure SMS delivery to deliver codes in production."}
    return {"message": "Local test OTP generated (valid 10 minutes, single use). Configure SMS before production.", "demo_otp": otp}


@app.post("/api/auth/reset-password")
def reset_password(payload: dict, request: Request, db: Session = Depends(get_db)):
    from .platform_routers import record_security_event
    from .models import UserSessionRecord
    rate_limiter.check(f"reset:ip:{client_ip(request)}", max_requests=20, window_seconds=300)
    username = str(payload.get("username", "")).strip().lower()
    otp = str(payload.get("otp", "")).strip()
    phone = str(payload.get("phone", "")).strip()
    new_password = str(payload.get("new_password", ""))
    try:
        validate_password_strength(new_password)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    record = _PENDING_RESET_OTPS.get(phone)
    if not record or record["expires_at"] < time.time():
        _PENDING_RESET_OTPS.pop(phone, None)
        raise HTTPException(400, "Invalid or expired reset code")
    record["attempts"] += 1
    if record["attempts"] > 5:
        _PENDING_RESET_OTPS.pop(phone, None)
        raise HTTPException(429, "Too many invalid OTP attempts. Request a new code.")
    otp_hash = hashlib.sha256(otp.encode("ascii")).hexdigest()
    if not hmac.compare_digest(otp_hash, record["otp_hash"]):
        raise HTTPException(400, "Invalid or expired reset code")
    user = db.scalar(select(User).where(User.id == record["user_id"], User.username == username, User.active.is_(True)))
    if not user or user.phone != phone:
        raise HTTPException(400, "Invalid reset details")
    _PENDING_RESET_OTPS.pop(phone, None)
    user.password_hash = pwd.hash(new_password)
    for sess in db.scalars(select(UserSessionRecord).where(UserSessionRecord.user_id == user.id, UserSessionRecord.status == "Active")).all():
        sess.status = "Revoked"
        sess.revoked_at = datetime.now()
        sess.revoked_by = user.id
    record_security_event(db, "password_reset", severity="info", user_id=user.id, actor_username=user.username, outcome="success")
    db.commit()
    return {"message": "Password reset. Please sign in again."}


@app.post("/api/auth/change-password")
def change_password(payload: dict, user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
    from .platform_routers import record_security_event
    from .models import UserSessionRecord
    current_password = str(payload.get("current_password", ""))
    new_password = str(payload.get("new_password", ""))
    if not safe_verify(current_password, user.password_hash):
        record_security_event(db, "password_change_failed", severity="warning", user_id=user.id, actor_username=user.username, outcome="denied")
        db.commit()
        raise HTTPException(400, "Current password is incorrect")
    try:
        validate_password_strength(new_password)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    if current_password == new_password:
        raise HTTPException(400, "Choose a new password different from your current password")
    user.password_hash = pwd.hash(new_password)
    for sess in db.scalars(select(UserSessionRecord).where(UserSessionRecord.user_id == user.id, UserSessionRecord.status == "Active")).all():
        sess.status = "Revoked"
        sess.revoked_at = datetime.now()
        sess.revoked_by = user.id
    record_security_event(db, "password_changed", severity="info", user_id=user.id, actor_username=user.username, outcome="success")
    db.commit()
    return {"message": "Password updated successfully. Please sign in again."}


@app.get("/api/dashboard/{role}")
def dashboard(role: str, user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
    role = role.lower()
    if role not in {"student", "alumni", "admin", "core"}:
        raise HTTPException(404, "Unknown role")
    if user.role not in {"admin", "core"} and user.role != role:
        raise HTTPException(403, "You are not authorized to view this dashboard")
    if user.role == "student":
        own_student = db.scalar(select(Student).where(Student.user_id == user.id))
        return {
            "role": "student",
            "students": 1 if own_student else 0,
            "approved": 1 if own_student and (own_student.application_status or "").lower().startswith("approved") else 0,
            "waiting": 1 if own_student and own_student.application_status == "Waiting List" else 0,
            "course_completed": 1 if own_student and own_student.course_completion_status == "Completed" else 0,
        }
    recent_cutoff = datetime.now() - timedelta(days=30)
    return {
        "role": role,
        "students": db.scalar(select(func.count(Student.id))) or 0,
        "total_students": db.scalar(select(func.count(User.id)).where(User.role == "student", User.active.is_(True))) or 0,
        "approved": db.scalar(
            select(func.count(Student.id)).where(func.lower(Student.application_status).like("approved%"))
        ) or 0,
        "waiting": db.scalar(select(func.count(Student.id)).where(Student.application_status == "Waiting List")) or 0,
        "alumni": db.scalar(select(func.count(Alumni.id))) or 0,
        "total_alumni": db.scalar(select(func.count(User.id)).where(User.role == "alumni", User.active.is_(True))) or 0,
        "placed_alumni": db.scalar(select(func.count(Alumni.id)).where(Alumni.placed.is_(True))) or 0,
        "course_completed": db.scalar(select(func.count(Student.id)).where(Student.course_completion_status == "Completed")) or 0,
        "conversion_pending": db.scalar(select(func.count(Student.id)).where(
            Student.course_completion_status == "Completed",
            Student.alumni_conversion_status.in_(["Pending", "Approved"]),
        )) or 0,
        "recently_converted": db.scalar(select(func.count(AlumniConversionHistory.id)).where(
            AlumniConversionHistory.action == "converted",
            AlumniConversionHistory.created_at >= recent_cutoff,
        )) or 0,
    }


def conversion_event(db: Session, student: Student, actor: User, action: str, note: str = ""):
    db.add(AlumniConversionHistory(
        student_id=student.id,
        user_id=student.user_id,
        performed_by=actor.id,
        action=action,
        note=note.strip() or None,
    ))


@app.post("/api/students/me/course-completion")
def submit_course_completion(
    data: CourseCompletionIn,
    user: User = Depends(authenticated_user),
    db: Session = Depends(get_db),
):
    if user.role != "student":
        raise HTTPException(403, "Only student accounts can submit course completion details")
    student = db.scalar(select(Student).where(Student.user_id == user.id).with_for_update())
    if not student:
        raise HTTPException(404, "Your student profile could not be found")
    if student.alumni_conversion_status == "Converted":
        raise HTTPException(409, "This account has already been converted to alumni")
    student.course = data.course.strip()
    student.department = data.department.strip() or None
    student.course_completion_status = data.course_completion_status
    student.passed_out_year = data.passed_out_year or None
    student.passing_month = data.passing_month if data.course_completion_status == "Completed" else None
    student.course_completion_verified = False
    student.alumni_conversion_status = "Pending"
    conversion_event(
        db, student, user, "course_completion_submitted",
        f"Course completion status submitted as {data.course_completion_status}.",
    )
    db.commit()
    db.refresh(student)
    return {
        "course": student.course,
        "department": student.department,
        "course_completion_status": student.course_completion_status,
        "course_completion_verified": student.course_completion_verified,
        "passed_out_year": student.passed_out_year,
        "passing_month": student.passing_month,
        "alumni_conversion_status": student.alumni_conversion_status,
    }


@app.get("/api/admin/alumni-conversions")
def list_alumni_conversions(
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    students = db.scalars(
        select(Student)
        .where(Student.course_completion_status == "Completed")
        .order_by(Student.id.desc())
    ).all()
    return [student_dict(student) for student in students]


@app.post("/api/admin/alumni-conversions/{student_id}/verify")
def verify_course_completion(
    student_id: int,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    student = db.scalar(select(Student).where(Student.id == student_id).with_for_update())
    if not student:
        raise HTTPException(404, "Student not found")
    if student.course_completion_status != "Completed":
        raise HTTPException(409, "The student has not submitted course completion")
    if not student.passed_out_year or student.passing_month not in {"April", "September"}:
        raise HTTPException(422, "A valid year and month of passing are required before verification")
    if student.alumni_conversion_status == "Converted":
        raise HTTPException(409, "This student has already been converted")
    student.course_completion_verified = True
    student.alumni_conversion_status = "Pending"
    conversion_event(db, student, admin, "course_completion_verified", "Course completion verified by an administrator.")
    db.commit()
    db.refresh(student)
    return student_dict(student)


@app.post("/api/admin/alumni-conversions/{student_id}/decision")
def decide_alumni_conversion(
    student_id: int,
    data: ConversionDecisionIn,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    student = db.scalar(select(Student).where(Student.id == student_id).with_for_update())
    if not student:
        raise HTTPException(404, "Student not found")
    if student.course_completion_status != "Completed" or not student.course_completion_verified:
        raise HTTPException(409, "Verify course completion before deciding on alumni conversion")
    if student.alumni_conversion_status == "Converted":
        raise HTTPException(409, "This student has already been converted")
    if not student.user_id:
        raise HTTPException(409, "This student record is not linked to a login account")

    account = db.scalar(select(User).where(User.id == student.user_id).with_for_update())
    if not account or not account.active:
        raise HTTPException(409, "The student login account is unavailable")
    if account.role != "student":
        raise HTTPException(409, "Only student accounts can be converted")

    if data.decision == "Rejected":
        student.alumni_conversion_status = "Rejected"
        conversion_event(db, student, admin, "conversion_rejected", data.note)
        db.commit()
        db.refresh(student)
        return {"student": student_dict(student), "message": "Alumni conversion was rejected"}

    alumni = db.scalar(select(Alumni).where(Alumni.student_id == student.id).with_for_update())
    if alumni is None:
        alumni = Alumni(
            student_id=student.id,
            user_id=account.id,
            full_name=student.full_name,
            phone=student.phone,
            department=student.department,
            passing_year=student.passed_out_year,
            passing_month=student.passing_month,
        )
        db.add(alumni)
    else:
        alumni.user_id = account.id
        alumni.full_name = student.full_name
        alumni.phone = student.phone
        alumni.department = student.department
        alumni.passing_year = student.passed_out_year
        alumni.passing_month = student.passing_month
    student.alumni_conversion_status = "Approved"
    conversion_event(db, student, admin, "conversion_approved", data.note)
    account.role = "alumni"
    student.alumni_conversion_status = "Converted"
    conversion_event(db, student, admin, "converted", "Existing student account converted to alumni.")
    db.add(InAppNotification(
        user_id=account.id,
        title="Welcome to the Maatram Alumni community",
        message=f"Congratulations, {account.display_name}! Your student journey has grown into an alumni journey. Complete your alumni profile whenever you are ready.",
        notification_type="alumni_conversion",
        link="Alumni Onboarding",
    ))
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409, "An alumni profile already exists for this student") from exc
    db.refresh(student)
    return {"student": student_dict(student), "message": "Student account converted to alumni successfully"}


@app.get("/api/admin/alumni-conversions/history")
def alumni_conversion_history(
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    rows = db.scalars(
        select(AlumniConversionHistory).order_by(AlumniConversionHistory.created_at.desc()).limit(500)
    ).all()
    history = []
    for row in rows:
        student = db.get(Student, row.student_id)
        actor = db.get(User, row.performed_by) if row.performed_by else None
        history.append({
            "id": row.id,
            "student_id": row.student_id,
            "student_name": student.full_name if student else "Student record unavailable",
            "action": row.action,
            "note": row.note,
            "performed_by": actor.display_name if actor else "System",
            "created_at": row.created_at,
        })
    return history


@app.get("/api/notifications")
def get_notifications(user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
    rows = db.scalars(
        select(InAppNotification)
        .where(InAppNotification.user_id == user.id)
        .order_by(InAppNotification.created_at.desc())
        .limit(100)
    ).all()
    return [{
        "id": item.id,
        "title": item.title,
        "message": item.message,
        "notification_type": item.notification_type,
        "link": item.link,
        "read_at": item.read_at,
        "created_at": item.created_at,
    } for item in rows]


@app.post("/api/notifications/read-all")
def mark_all_notifications_read(
    user: User = Depends(authenticated_user),
    db: Session = Depends(get_db),
):
    rows = db.scalars(select(InAppNotification).where(
        InAppNotification.user_id == user.id,
        InAppNotification.read_at.is_(None),
    )).all()
    now = datetime.now()
    for item in rows:
        item.read_at = now
    db.commit()
    return {"message": "All notifications marked as read", "updated": len(rows)}


@app.post("/api/notifications/{notification_id}/read")
def mark_notification_read(
    notification_id: int,
    user: User = Depends(authenticated_user),
    db: Session = Depends(get_db),
):
    item = db.scalar(select(InAppNotification).where(
        InAppNotification.id == notification_id,
        InAppNotification.user_id == user.id,
    ))
    if not item:
        raise HTTPException(404, "Notification not found")
    if item.read_at is None:
        item.read_at = datetime.now()
        db.commit()
    return {"message": "Notification marked as read"}


def find_alumni_profile(user: User, db: Session) -> Alumni | None:
    alumni = db.scalar(select(Alumni).where(Alumni.user_id == user.id))
    if alumni:
        return alumni
    student = db.scalar(select(Student).where(Student.user_id == user.id))
    return db.scalar(select(Alumni).where(Alumni.student_id == student.id)) if student else None


def current_alumni_profile(user: User, db: Session) -> Alumni:
    if user.role != "alumni":
        raise HTTPException(403, "Alumni access is required")
    alumni = find_alumni_profile(user, db)
    if not alumni:
        raise HTTPException(404, "Your linked alumni profile could not be found")
    return alumni


@app.get("/api/alumni/onboarding")
def get_alumni_onboarding(user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
    profile = current_alumni_profile(user, db)
    return {key: getattr(profile, key) for key in (
        "full_name", "batch", "department", "passing_year", "phone", "personal_email",
        "current_city", "linkedin_profile", "career_status",
    )}


@app.put("/api/alumni/onboarding")
def save_alumni_onboarding(
    data: AlumniOnboardingIn,
    user: User = Depends(authenticated_user),
    db: Session = Depends(get_db),
):
    profile = current_alumni_profile(user, db)
    values = data.model_dump()
    values["passing_year"] = str(values["passing_year"])
    for key, value in values.items():
        setattr(profile, key, value or None)
    membership = db.scalar(select(AlumniMembership).where(AlumniMembership.user_id == user.id))
    if membership:
        for key, value in values.items():
            setattr(membership, key, value or "")
        membership.alumni_id = profile.id
        membership.updated_at = datetime.now()
    db.commit()
    db.refresh(profile)
    return {"message": "Alumni profile saved", "profile": {key: getattr(profile, key) for key in values}}


PERSONAL_PROFILE_FIELDS = {
    "full_name": "Full name",
    "profile_photo_data": "Profile photo",
    "batch": "Batch",
    "department": "Department",
    "passing_year": "Year of passing",
    "phone": "Phone number",
    "personal_email": "Personal email",
    "current_city": "Current city",
    "career_status": "Career status",
    "other_ngo_volunteering": "Other NGO volunteering",
    "extracurricular_activities": "Extracurricular activities",
    "event_emcee": "Event emcee experience",
    "volunteering_management": "Volunteering management",
    "other_programs": "Participation in other programs",
    "community_contributions": "Community contributions",
}

PROFESSIONAL_PROFILE_FIELDS = {
    "current_company": "Current company / organization",
    "designation": "Designation / job role",
    "industry": "Industry / domain",
    "years_experience": "Years of experience",
    "professional_skills": "Professional skills",
    "work_location": "Work location",
}

CAREER_LINK_FIELDS = {
    "linkedin_profile": "LinkedIn profile",
    "github_profile": "GitHub profile",
    "portfolio_website": "Portfolio website",
    "resume_data": "Resume",
}

ACHIEVEMENT_FIELDS = {
    "career_summary": "Career summary",
    "certifications": "Certifications",
    "professional_achievements": "Professional achievements",
}

TIMELINE_EVENT_TYPES = (
    "Graduation", "First Job", "Internship", "Career Change", "Promotion",
    "Higher Studies", "Certification", "Business Launch", "Major Achievement",
)


def current_alumni_user(user: User, db: Session) -> tuple[Alumni, Student | None]:
    if user.role != "alumni":
        raise HTTPException(403, "Alumni access is required")
    profile = find_alumni_profile(user, db)
    if not profile:
        raise HTTPException(404, "Your linked alumni profile could not be found")
    if profile.user_id is None:
        profile.user_id = user.id
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            raise HTTPException(409, "This Alumni profile is already linked to another account")
    student = db.scalar(select(Student).where(Student.user_id == user.id))
    return profile, student


def get_professional_profile(alumni: Alumni, db: Session, create: bool = False) -> AlumniProfessionalProfile | None:
    professional = db.scalar(
        select(AlumniProfessionalProfile).where(AlumniProfessionalProfile.alumni_id == alumni.id)
    )
    if professional is None and create:
        professional = AlumniProfessionalProfile(alumni_id=alumni.id)
        db.add(professional)
        db.flush()
    return professional


def profile_completion(alumni: Alumni, professional: AlumniProfessionalProfile | None) -> dict[str, Any]:
    groups = (
        ("Personal details", 30, PERSONAL_PROFILE_FIELDS, alumni),
        ("Professional details", 40, PROFESSIONAL_PROFILE_FIELDS, professional),
        ("Career links", 15, CAREER_LINK_FIELDS, professional),
        ("Achievements", 15, ACHIEVEMENT_FIELDS, professional),
    )
    missing: list[str] = []
    category_results = []
    total = 0.0
    for label, weight, fields, source in groups:
        completed_count = 0
        for field_name, field_label in fields.items():
            if label == "Career links" and field_name == "linkedin_profile":
                value = alumni.linkedin_profile
            else:
                value = getattr(source, field_name, None) if source else None
            is_complete = bool(value) if not isinstance(value, str) else bool(value.strip())
            if is_complete:
                completed_count += 1
            else:
                missing.append(field_label)
        category_score = round(weight * completed_count / len(fields))
        total += weight * completed_count / len(fields)
        category_results.append({"section": label, "percentage": category_score, "weight": weight})
    percentage = round(total)
    return {
        "percentage": percentage,
        "categories": category_results,
        "missing_details": missing,
        "is_complete": percentage == 100,
        "message": (
            "Your profile is complete. You’re ready to inspire the community."
            if percentage == 100 else
            "Every detail adds to your story. Keep going."
            if percentage >= 70 else
            "A few more details will help the community discover your experience."
            if percentage >= 35 else
            "Start with the essentials, and build your professional story as you go."
        ),
    }


def alumni_profile_payload(
    alumni: Alumni,
    professional: AlumniProfessionalProfile | None,
    student: Student | None,
    include_private: bool,
    db: Session,
) -> dict[str, Any]:
    payload = {
        "id": alumni.id,
        "full_name": alumni.full_name,
        "batch": alumni.batch or "",
        "department": alumni.department or (student.department if student else "") or "",
        "passing_year": alumni.passing_year or (student.passed_out_year if student else "") or "",
        "current_city": alumni.current_city or "",
        "linkedin_profile": alumni.linkedin_profile or "",
        "career_status": alumni.career_status or "Other",
        "profile_visibility": alumni.profile_visibility or "Private Profile",
        "volunteer_badges": volunteer_badges_for_user(alumni.user_id, db),
        "other_ngo_volunteering": alumni.other_ngo_volunteering or "",
        "extracurricular_activities": alumni.extracurricular_activities or "",
        "event_emcee": alumni.event_emcee or "",
        "volunteering_management": alumni.volunteering_management or "",
        "other_programs": alumni.other_programs or "",
        "community_contributions": alumni.community_contributions or "",
        "profile_photo_url": f"/api/alumni/{alumni.id}/photo" if alumni.profile_photo_data else "",
        "professional": {
            "current_company": professional.current_company or "" if professional else "",
            "designation": professional.designation or "" if professional else "",
            "industry": professional.industry or "" if professional else "",
            "years_experience": professional.years_experience if professional else None,
            "professional_skills": professional.professional_skills or [] if professional else [],
            "work_location": professional.work_location or "" if professional else "",
            "previous_company": professional.previous_company or "" if professional else "",
            "previous_job_role": professional.previous_job_role or "" if professional else "",
            "career_summary": professional.career_summary or "" if professional else "",
            "github_profile": professional.github_profile or "" if professional else "",
            "portfolio_website": professional.portfolio_website or "" if professional else "",
            "certifications": professional.certifications or "" if professional else "",
            "professional_achievements": professional.professional_achievements or "" if professional else "",
            "has_resume": bool(professional and professional.resume_data),
            "resume_filename": professional.resume_filename if professional else None,
            "resume_url": f"/api/alumni/{alumni.id}/resume" if professional and professional.resume_data else "",
        },
        "profile_completion": profile_completion(alumni, professional),
    }
    if include_private:
        payload["phone"] = alumni.phone or ""
        payload["personal_email"] = alumni.personal_email or ""
    else:
        payload["phone"] = None
        payload["personal_email"] = None
        payload["professional"]["resume_url"] = ""
        payload["professional"]["resume_filename"] = None
        payload["professional"]["has_resume"] = False
    if professional:
        payload["placed"] = alumni.placed
    return payload


def profile_view_allowed(alumni: Alumni, user: User, is_owner: bool = False) -> bool:
    if is_owner or user.role == "admin":
        return True
    if user.role == "core":
        return alumni.profile_visibility in {"Public to Alumni Community", "Admin and Core Team Only"}
    return user.role == "alumni" and alumni.profile_visibility == "Public to Alumni Community"


def require_profile_view(alumni: Alumni, user: User, is_owner: bool = False) -> None:
    if not profile_view_allowed(alumni, user, is_owner):
        raise HTTPException(404, "Alumni profile not found")


def timeline_event_payload(event: AlumniTimelineEvent) -> dict[str, Any]:
    return {
        "id": event.id,
        "alumni_id": event.alumni_id,
        "event_type": event.event_type,
        "title": event.title,
        "organization": event.organization or "",
        "description": event.description or "",
        "event_date": event.event_date.date().isoformat(),
        "visibility": event.visibility,
        "created_at": event.created_at,
        "updated_at": event.updated_at,
    }


def timeline_values(data: AlumniTimelineEventIn) -> dict[str, Any]:
    values = data.model_dump()
    values["event_date"] = datetime.combine(values["event_date"], datetime_time.min)
    return values


async def read_limited_upload(upload: UploadFile, allowed_extensions: dict[str, tuple[str, ...]]) -> tuple[bytes, str, str]:
    filename = os.path.basename(upload.filename or "").replace("\\", "/").split("/")[-1]
    extension = os.path.splitext(filename)[1].lower()
    if extension not in allowed_extensions:
        raise HTTPException(415, "Unsupported file type")
    data = await upload.read(5 * 1024 * 1024 + 1)
    if not data:
        raise HTTPException(400, "The uploaded file is empty")
    if len(data) > 5 * 1024 * 1024:
        raise HTTPException(413, "Uploads must be 5 MB or smaller")
    valid_signatures = allowed_extensions[extension]
    if not any(data.startswith(signature) for signature in valid_signatures):
        raise HTTPException(415, "The uploaded file content does not match its extension")
    content_type = {
        ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
        ".webp": "image/webp", ".pdf": "application/pdf",
        ".doc": "application/msword",
        ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    }[extension]
    safe_filename = "".join(char for char in filename if char.isalnum() or char in "._- ")[:180]
    return data, content_type, safe_filename or f"upload{extension}"


IMAGE_UPLOAD_TYPES = {
    ".png": (b"\x89PNG\r\n\x1a\n",),
    ".jpg": (b"\xff\xd8\xff",),
    ".jpeg": (b"\xff\xd8\xff",),
    ".webp": (b"RIFF",),
}

RESUME_UPLOAD_TYPES = {
    ".pdf": (b"%PDF-",),
    ".doc": (b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1",),
    ".docx": (b"PK\x03\x04",),
}


@app.get("/api/alumni/profile/me")
def get_my_alumni_profile(user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
    alumni, student = current_alumni_user(user, db)
    professional = get_professional_profile(alumni, db)
    db.commit()
    return alumni_profile_payload(alumni, professional, student, include_private=True, db=db)


@app.put("/api/alumni/profile/me")
def update_my_alumni_profile(
    data: AlumniProfileIn,
    user: User = Depends(authenticated_user),
    db: Session = Depends(get_db),
):
    alumni, student = current_alumni_user(user, db)
    values = data.model_dump()
    values["passing_year"] = str(values["passing_year"]) if values["passing_year"] is not None else None
    for field_name, value in values.items():
        setattr(alumni, field_name, value or None if isinstance(value, str) else value)
    user.display_name = values["full_name"]
    membership = db.scalar(select(AlumniMembership).where(AlumniMembership.user_id == user.id))
    if membership:
        for field_name in (
            "full_name", "batch", "department", "passing_year", "phone", "personal_email",
            "current_city", "linkedin_profile", "career_status",
        ):
            setattr(membership, field_name, getattr(alumni, field_name) or "")
            membership.updated_at = datetime.now()
    db.commit()
    professional = get_professional_profile(alumni, db)
    db.refresh(alumni)
    return {"message": "Alumni personal profile saved", "profile": alumni_profile_payload(alumni, professional, student, True, db)}


@app.put("/api/alumni/profile/professional")
def update_my_professional_profile(
    data: AlumniProfessionalProfileIn,
    user: User = Depends(authenticated_user),
    db: Session = Depends(get_db),
):
    alumni, student = current_alumni_user(user, db)
    professional = get_professional_profile(alumni, db, create=True)
    values = data.model_dump()
    for field_name, value in values.items():
        setattr(professional, field_name, value or None if isinstance(value, str) else value)
    alumni.current_company = values["current_company"] or None
    alumni.company_name = values["current_company"] or None
    alumni.job_title = values["designation"] or None
    alumni.job_role = values["designation"] or None
    alumni.work_location = values["work_location"] or None
    alumni.current_location = values["work_location"] or None
    alumni.placed = bool(values["current_company"] or values["designation"])
    alumni.placement_status = "placed" if alumni.placed else "not_placed"
    db.commit()
    db.refresh(professional)
    return {
        "message": "Professional profile saved",
        "professional": alumni_profile_payload(alumni, professional, student, True, db)["professional"],
        "profile_completion": profile_completion(alumni, professional),
    }


@app.post("/api/alumni/profile/photo")
async def upload_alumni_profile_photo(
    file: UploadFile = File(...),
    user: User = Depends(authenticated_user),
    db: Session = Depends(get_db),
):
    alumni, student = current_alumni_user(user, db)
    data, content_type, filename = await read_limited_upload(file, IMAGE_UPLOAD_TYPES)
    if content_type == "image/webp" and (len(data) < 12 or data[8:12] != b"WEBP"):
        raise HTTPException(415, "The uploaded WebP file is invalid")
    alumni.profile_photo_data = data
    alumni.profile_photo_content_type = content_type
    alumni.profile_photo_filename = filename
    db.commit()
    professional = get_professional_profile(alumni, db)
    return {"message": "Profile photo uploaded", "profile": alumni_profile_payload(alumni, professional, student, True, db)}


@app.get("/api/alumni/{alumni_id}/photo")
def get_alumni_profile_photo(
    alumni_id: int,
    user: User = Depends(authenticated_user),
    db: Session = Depends(get_db),
):
    alumni = db.get(Alumni, alumni_id)
    if not alumni or not alumni.profile_photo_data:
        raise HTTPException(404, "Profile photo not found")
    require_profile_view(alumni, user, alumni.user_id == user.id)
    return Response(
        content=alumni.profile_photo_data,
        media_type=alumni.profile_photo_content_type or "application/octet-stream",
        headers={"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"},
    )


@app.post("/api/alumni/profile/resume")
async def upload_alumni_resume(
    file: UploadFile = File(...),
    user: User = Depends(authenticated_user),
    db: Session = Depends(get_db),
):
    alumni, student = current_alumni_user(user, db)
    data, content_type, filename = await read_limited_upload(file, RESUME_UPLOAD_TYPES)
    professional = get_professional_profile(alumni, db, create=True)
    professional.resume_data = data
    professional.resume_content_type = content_type
    professional.resume_filename = filename
    db.commit()
    return {
        "message": "Resume uploaded",
        "professional": alumni_profile_payload(alumni, professional, student, True, db)["professional"],
        "profile_completion": profile_completion(alumni, professional),
    }


@app.get("/api/alumni/{alumni_id}/resume")
def get_alumni_resume(
    alumni_id: int,
    user: User = Depends(authenticated_user),
    db: Session = Depends(get_db),
):
    alumni = db.get(Alumni, alumni_id)
    if not alumni:
        raise HTTPException(404, "Alumni profile not found")
    require_profile_view(alumni, user, alumni.user_id == user.id)
    professional = get_professional_profile(alumni, db)
    if not professional or not professional.resume_data:
        raise HTTPException(404, "Resume not found")
    filename = professional.resume_filename or "resume"
    return Response(
        content=professional.resume_data,
        media_type=professional.resume_content_type or "application/octet-stream",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )


@app.get("/api/alumni/{alumni_id}/profile")
def get_alumni_public_profile(
    alumni_id: int,
    user: User = Depends(authenticated_user),
    db: Session = Depends(get_db),
):
    alumni = db.get(Alumni, alumni_id)
    if not alumni:
        raise HTTPException(404, "Alumni profile not found")
    is_owner = alumni.user_id == user.id
    require_profile_view(alumni, user, is_owner)
    student = db.get(Student, alumni.student_id) if alumni.student_id else None
    professional = get_professional_profile(alumni, db)
    return alumni_profile_payload(alumni, professional, student, include_private=is_owner, db=db)


@app.get("/api/alumni/timeline/me")
def get_my_alumni_timeline(user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
    alumni, _ = current_alumni_user(user, db)
    events = db.scalars(
        select(AlumniTimelineEvent)
        .where(AlumniTimelineEvent.alumni_id == alumni.id)
        .order_by(AlumniTimelineEvent.event_date.desc(), AlumniTimelineEvent.id.desc())
    ).all()
    return [timeline_event_payload(event) for event in events]


@app.post("/api/alumni/timeline")
def create_alumni_timeline_event(
    data: AlumniTimelineEventIn,
    user: User = Depends(authenticated_user),
    db: Session = Depends(get_db),
):
    alumni, _ = current_alumni_user(user, db)
    event = AlumniTimelineEvent(alumni_id=alumni.id, **timeline_values(data))
    db.add(event)
    db.commit()
    db.refresh(event)
    return timeline_event_payload(event)


@app.put("/api/alumni/timeline/{event_id}")
def update_alumni_timeline_event(
    event_id: int,
    data: AlumniTimelineEventIn,
    user: User = Depends(authenticated_user),
    db: Session = Depends(get_db),
):
    alumni, _ = current_alumni_user(user, db)
    event = db.scalar(select(AlumniTimelineEvent).where(
        AlumniTimelineEvent.id == event_id,
        AlumniTimelineEvent.alumni_id == alumni.id,
    ).with_for_update())
    if not event:
        raise HTTPException(404, "Timeline event not found")
    for key, value in timeline_values(data).items():
        setattr(event, key, value)
    event.updated_at = datetime.now()
    db.commit()
    db.refresh(event)
    return timeline_event_payload(event)


@app.delete("/api/alumni/timeline/{event_id}")
def delete_alumni_timeline_event(
    event_id: int,
    user: User = Depends(authenticated_user),
    db: Session = Depends(get_db),
):
    alumni, _ = current_alumni_user(user, db)
    event = db.scalar(select(AlumniTimelineEvent).where(
        AlumniTimelineEvent.id == event_id,
        AlumniTimelineEvent.alumni_id == alumni.id,
    ).with_for_update())
    if not event:
        raise HTTPException(404, "Timeline event not found")
    db.delete(event)
    db.commit()
    return {"message": "Timeline event deleted"}


@app.get("/api/alumni/{alumni_id}/timeline")
def get_alumni_public_timeline(
    alumni_id: int,
    user: User = Depends(authenticated_user),
    db: Session = Depends(get_db),
):
    alumni = db.get(Alumni, alumni_id)
    if not alumni:
        raise HTTPException(404, "Alumni profile not found")
    is_owner = alumni.user_id == user.id
    require_profile_view(alumni, user, is_owner)
    statement = select(AlumniTimelineEvent).where(AlumniTimelineEvent.alumni_id == alumni.id)
    if not is_owner and user.role not in {"admin", "core"}:
        statement = statement.where(AlumniTimelineEvent.visibility == "Public")
    events = db.scalars(statement.order_by(AlumniTimelineEvent.event_date.desc())).all()
    return [timeline_event_payload(event) for event in events]


@app.get("/api/admin/alumni-profiles")
def list_admin_alumni_profiles(
    search: str = Query(default="", max_length=120),
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    profiles = db.scalars(select(Alumni).order_by(Alumni.full_name)).all()
    term = search.strip().casefold()
    results = []
    for alumni in profiles:
        professional = get_professional_profile(alumni, db)
        student = db.get(Student, alumni.student_id) if alumni.student_id else None
        payload = alumni_profile_payload(alumni, professional, student, include_private=False, db=db)
        searchable = " ".join((
            payload["full_name"], payload["batch"], payload["department"], payload["current_city"],
            payload["professional"]["current_company"], payload["professional"]["designation"],
            payload["professional"]["industry"], " ".join(payload["professional"]["professional_skills"]),
        )).casefold()
        if term and term not in searchable:
            continue
        payload["seeking_opportunities"] = payload["career_status"] in {
            "Preparing for Opportunities", "Seeking Job", "Seeking opportunities",
        }
        results.append(payload)
    return results


def membership_profile_completion(values: dict[str, Any]) -> int:
    required = (
        "full_name", "batch", "department", "passing_year",
        "phone", "personal_email", "current_city", "career_status",
    )
    complete = sum(bool(str(values.get(field, "") or "").strip()) for field in required)
    return round(complete * 100 / len(required))


def alumni_membership_response(
    user: User,
    membership: AlumniMembership | None,
    profile: Alumni | None,
) -> dict[str, Any]:
    if membership:
        values = {field: getattr(membership, field) or "" for field in MEMBERSHIP_PROFILE_FIELDS}
        volunteer_interests = membership.volunteering_interests or []
        career_support_interests = membership.career_support_interests or []
    else:
        values = {
            "full_name": profile.full_name if profile else user.display_name,
            "batch": profile.batch if profile else "",
            "department": profile.department if profile else "",
            "passing_year": profile.passing_year if profile else "",
            "phone": (profile.phone if profile else None) or user.phone or "",
            "personal_email": profile.personal_email if profile else "",
            "current_city": profile.current_city if profile else "",
            "linkedin_profile": profile.linkedin_profile if profile else "",
            "career_status": profile.career_status if profile and profile.career_status else "Other",
        }
        volunteer_interests = []
        career_support_interests = []
    values["passing_year"] = str(values.get("passing_year") or "")
    return {
        **values,
        "volunteering_interests": volunteer_interests,
        "career_support_interests": career_support_interests,
        "membership_status": membership.membership_status if membership else "Not Joined",
        "profile_completion_percentage": membership_profile_completion(values),
        "submitted_at": membership.submitted_at if membership else None,
        "updated_at": membership.updated_at if membership else None,
    }


def apply_membership_profile(profile: Alumni | None, membership: AlumniMembership, values: dict[str, Any]) -> None:
    for field in MEMBERSHIP_PROFILE_FIELDS:
        setattr(membership, field, values[field])
        if profile and hasattr(profile, field):
            setattr(profile, field, values[field] or None)
    membership.alumni_id = profile.id if profile else None
    membership.volunteering_interests = values["volunteering_interests"]
    membership.career_support_interests = values["career_support_interests"]
    membership.updated_at = datetime.now()


def require_alumni_account(user: User) -> None:
    if user.role != "alumni":
        raise HTTPException(403, "Alumni access is required")


@app.get("/api/alumni/membership/benefits")
def get_alumni_membership_benefits(user: User = Depends(authenticated_user)):
    require_alumni_account(user)
    configured_video = os.getenv("ALUMNI_ASSOCIATION_INTRO_VIDEO_URL", "").strip()
    parsed_video = urlparse(configured_video)
    intro_video_url = None
    if parsed_video.scheme == "https" and parsed_video.netloc:
        intro_video_url = configured_video
    elif parsed_video.scheme == "http" and parsed_video.hostname in {"localhost", "127.0.0.1"}:
        intro_video_url = configured_video
    return {
        "benefits": ALUMNI_ASSOCIATION_BENEFITS,
        "highlights": ALUMNI_ASSOCIATION_HIGHLIGHTS,
        "volunteering_interest_options": ALUMNI_VOLUNTEERING_INTERESTS,
        "career_support_interest_options": ALUMNI_CAREER_SUPPORT_INTERESTS,
        "intro_video_url": intro_video_url,
    }


@app.get("/api/alumni/membership/me")
def get_my_alumni_membership(user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
    require_alumni_account(user)
    membership = db.scalar(select(AlumniMembership).where(AlumniMembership.user_id == user.id))
    return alumni_membership_response(user, membership, find_alumni_profile(user, db))


@app.post("/api/alumni/membership")
def register_alumni_membership(
    data: AlumniMembershipIn,
    user: User = Depends(authenticated_user),
    db: Session = Depends(get_db),
):
    require_alumni_account(user)
    membership = db.scalar(
        select(AlumniMembership)
        .where(AlumniMembership.user_id == user.id)
        .with_for_update()
    )
    if membership and membership.membership_status != "Not Joined":
        raise HTTPException(409, "You already have a membership registration; update your profile instead")
    profile = find_alumni_profile(user, db)
    values = data.model_dump()
    values["passing_year"] = str(values["passing_year"])
    if membership is None:
        membership = AlumniMembership(user_id=user.id)
        db.add(membership)
    apply_membership_profile(profile, membership, values)
    membership.membership_status = "Pending"
    membership.submitted_at = datetime.now()
    db.add(InAppNotification(
        user_id=user.id,
        title="Maatram Alumni Association registration received",
        message="Thank you for joining the community. Your membership registration is pending administrator review.",
        notification_type="alumni_membership",
        link="Alumni Association Membership",
    ))
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409, "A membership registration already exists for this account") from exc
    db.refresh(membership)
    return {
        "message": "Your Alumni Association registration has been received",
        "membership": alumni_membership_response(user, membership, profile),
    }


@app.put("/api/alumni/membership/me")
def update_my_alumni_membership(
    data: AlumniMembershipIn,
    user: User = Depends(authenticated_user),
    db: Session = Depends(get_db),
):
    require_alumni_account(user)
    membership = db.scalar(
        select(AlumniMembership)
        .where(AlumniMembership.user_id == user.id)
        .with_for_update()
    )
    if not membership:
        raise HTTPException(404, "Join the Alumni Association before updating membership details")
    profile = find_alumni_profile(user, db)
    values = data.model_dump()
    values["passing_year"] = str(values["passing_year"])
    apply_membership_profile(profile, membership, values)
    db.commit()
    db.refresh(membership)
    return {
        "message": "Your membership profile has been updated",
        "membership": alumni_membership_response(user, membership, profile),
    }


@app.get("/api/admin/alumni-memberships")
def list_alumni_memberships(
    search: str = Query(default="", max_length=120),
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    alumni_filter = (User.role == "alumni", User.active.is_(True))
    total_alumni = db.scalar(select(func.count(User.id)).where(*alumni_filter)) or 0
    status_counts = dict(db.execute(
        select(AlumniMembership.membership_status, func.count(AlumniMembership.id))
        .join(User, User.id == AlumniMembership.user_id)
        .where(*alumni_filter)
        .group_by(AlumniMembership.membership_status)
    ).all())
    statement = (
        select(User, AlumniMembership)
        .outerjoin(AlumniMembership, AlumniMembership.user_id == User.id)
        .where(*alumni_filter)
        .order_by(User.display_name)
    )
    term = search.strip()
    if term:
        pattern = f"%{term}%"
        statement = statement.where(or_(
            User.display_name.ilike(pattern),
            AlumniMembership.full_name.ilike(pattern),
            AlumniMembership.batch.ilike(pattern),
            AlumniMembership.department.ilike(pattern),
            AlumniMembership.current_city.ilike(pattern),
        ))
    members = []
    for account, membership in db.execute(statement).all():
        profile = find_alumni_profile(account, db)
        values = alumni_membership_response(account, membership, profile)
        members.append({
            "user_id": account.id,
            "full_name": values["full_name"],
            "batch": values["batch"],
            "department": values["department"],
            "passing_year": values["passing_year"],
            "phone": values["phone"],
            "personal_email": values["personal_email"],
            "current_city": values["current_city"],
            "career_status": values["career_status"],
            "membership_status": values["membership_status"],
            "profile_completion_percentage": values["profile_completion_percentage"],
            "volunteering_interests": values["volunteering_interests"],
            "career_support_interests": values["career_support_interests"],
            "submitted_at": values["submitted_at"],
            "updated_at": values["updated_at"],
        })
    active_members = status_counts.get("Active", 0)
    pending_members = status_counts.get("Pending", 0)
    return {
        "summary": {
            "total_alumni": total_alumni,
            "total_members": active_members + pending_members,
            "pending_members": pending_members,
            "active_members": active_members,
            "not_joined": max(total_alumni - active_members - pending_members, 0),
        },
        "members": members,
    }


@app.put("/api/admin/alumni-memberships/{user_id}/status")
def update_alumni_membership_status(
    user_id: int,
    data: AlumniMembershipStatusIn,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    account = db.scalar(
        select(User)
        .where(User.id == user_id, User.role == "alumni", User.active.is_(True))
        .with_for_update()
    )
    if not account:
        raise HTTPException(404, "Active alumni account not found")
    membership = db.scalar(
        select(AlumniMembership)
        .where(AlumniMembership.user_id == account.id)
        .with_for_update()
    )
    if not membership:
        if data.membership_status == "Not Joined":
            return {"user_id": account.id, "membership_status": "Not Joined"}
        raise HTTPException(409, "The alumni must register before membership can be activated")
    membership.membership_status = data.membership_status
    membership.updated_at = datetime.now()
    db.commit()
    db.refresh(membership)
    return {"user_id": account.id, "membership_status": membership.membership_status}


@app.get("/api/students")
def list_students(
    q: str = Query(default="", max_length=120),
    limit: int = Query(default=200, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    user: User = Depends(authenticated_user),
    db: Session = Depends(get_db),
):
    stmt = select(Student).order_by(Student.id.desc())
    if user.role == "student":
        stmt = stmt.where(Student.user_id == user.id)
    elif user.role not in {"admin", "core", "alumni"}:
        raise HTTPException(403, "You do not have access to student records")
    if q.strip():
        pattern = f"%{q.strip()}%"
        stmt = stmt.where(or_(
            Student.full_name.ilike(pattern),
            Student.application_number.ilike(pattern),
            Student.email.ilike(pattern),
            Student.registration_number.ilike(pattern),
            Student.college.ilike(pattern),
            Student.department.ilike(pattern),
        ))
    records = db.scalars(stmt.offset(offset).limit(limit)).all()
    return [student_response(s, user) for s in records]


@app.get("/api/students/{student_id}")
def get_student(student_id: int, user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
    student = db.get(Student, student_id)
    if not student:
        raise HTTPException(404, "Student not found")
    if user.role == "student" and student.user_id != user.id:
        raise HTTPException(403, "You can only view your own student profile")
    if user.role not in {"student", "admin", "core", "alumni"}:
        raise HTTPException(403, "You do not have access to student records")
    return student_response(student, user)


def student_payload(data: StudentIn) -> dict[str, Any]:
    values = data.model_dump()
    for key in values:
        if isinstance(values[key], str) and values[key] == "":
            values[key] = None
    values["full_name"] = data.full_name.strip()
    values["application_status"] = data.application_status or "Waiting List"
    values["admission_status"] = values["application_status"].lower().replace(" ", "_")
    values["certificate_files"] = data.certificate_files or "[]"
    # Keep the previous schema's columns populated for compatibility with older deployments.
    legacy_map = {
        "dob": "date_of_birth", "previous_school": "school_name",
        "tenth_mark": "tenth_marks", "twelfth_mark": "twelfth_marks",
        "applied_domain": "domain", "college": "college_name",
        "academic_details": "academic_performance", "self_learning_details": "self_learning",
        "zone_name": "zone",
    }
    for current, legacy in legacy_map.items():
        values[legacy] = values.get(current)
    fees_value = values.get("fees_details")
    try:
        values["fees"] = float(fees_value) if fees_value not in (None, "") else None
    except (TypeError, ValueError):
        values["fees"] = None
    return values


@app.post("/api/students")
def create_student(data: StudentIn, user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
    if user.role not in {"admin", "core"}:
        raise HTTPException(403, "Administrator or core-team access is required")
    fields = student_payload(data)
    if not fields["full_name"]:
        raise HTTPException(400, "Student name is required")
    if not fields["application_number"]:
        next_number = (db.scalar(select(func.count(Student.id))) or 0) + 1
        while db.scalar(select(Student.id).where(Student.application_number == f"MTR-2026-{next_number:04d}")):
            next_number += 1
        fields["application_number"] = f"MTR-2026-{next_number:04d}"
    if db.scalar(select(Student.id).where(Student.application_number == fields["application_number"])):
        raise HTTPException(409, "Application number already exists")
    student = Student(**fields)
    db.add(student)
    try:
        db.commit()
        db.refresh(student)
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Student record conflicts with an existing application number")
    return student_dict(student)


@app.put("/api/students/{student_id}")
def update_student(student_id: int, data: StudentIn, user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
    student = db.get(Student, student_id)
    if not student:
        raise HTTPException(404, "Student not found")
    is_owner = user.role == "student" and student.user_id == user.id
    if user.role not in {"admin", "core"} and not is_owner:
        raise HTTPException(403, "You can only update your own student profile")
    fields = student_payload(data)
    if is_owner:
        protected_owner_fields = (
            "application_number", "application_status", "admission_status",
            "application_details", "tele_verification_comment", "physical_verification_comment",
            "admission_date", "fees_details", "fees",
            "anchor_name", "mentor_name", "zone_incharge", "zone_name", "zone", "spoc_name",
            "passed_out_year", "passing_month", "course_completion_status",
            "course_completion_verified", "alumni_conversion_status",
        )
        for key in protected_owner_fields:
            fields[key] = getattr(student, key)
    for key, value in fields.items():
        setattr(student, key, value)
    try:
        db.commit()
        db.refresh(student)
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Application number is already assigned to another student")
    return student_dict(student)


@app.get("/api/alumni")
def list_alumni(user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
    if user.role == "student":
        return []
    if user.role not in {"admin", "core", "alumni"}:
        raise HTTPException(403, "You do not have access to alumni records")
    rows = db.scalars(select(Alumni).order_by(Alumni.id.desc())).all()
    visible_rows = [
        a for a in rows
        if not (user.role == "alumni" and a.profile_visibility != "Public to Alumni Community")
        and not (user.role == "core" and a.profile_visibility == "Private Profile")
    ]
    if not visible_rows:
        return []

    alumni_ids = [a.id for a in visible_rows]
    student_ids = [a.student_id for a in visible_rows if a.student_id is not None]
    user_ids = [a.user_id for a in visible_rows if a.user_id is not None]

    prof_by_alumni = {
        p.alumni_id: p
        for p in db.scalars(select(AlumniProfessionalProfile).where(AlumniProfessionalProfile.alumni_id.in_(alumni_ids))).all()
    }
    student_by_id = {
        s.id: s
        for s in db.scalars(select(Student).where(Student.id.in_(student_ids))).all()
    } if student_ids else {}
    badges_by_user: dict[int, list[dict[str, Any]]] = {}
    if user_ids:
        for badge in db.scalars(
            select(AlumniVolunteerBadge)
            .where(AlumniVolunteerBadge.user_id.in_(user_ids))
            .order_by(AlumniVolunteerBadge.earned_at.asc())
        ).all():
            badges_by_user.setdefault(badge.user_id, []).append({
                "id": badge.id,
                "badge_type": badge.badge_type,
                "earned_at": badge.earned_at,
            })

    result = []
    for alumni in visible_rows:
        professional = prof_by_alumni.get(alumni.id)
        student = student_by_id.get(alumni.student_id) if alumni.student_id else None
        result.append({
            "id": alumni.id,
            "student_id": alumni.student_id,
            "full_name": alumni.full_name,
            "placed": alumni.placed,
            "current_company": alumni.current_company or (professional.current_company if professional else None),
            "job_title": alumni.job_title or (professional.designation if professional else None),
            "work_location": alumni.work_location or (professional.work_location if professional else None),
            "department": alumni.department or (student.department if student else None),
            "passing_year": alumni.passing_year or (student.passed_out_year if student else None),
            "passing_month": alumni.passing_month or (student.passing_month if student else None),
            "career_status": alumni.career_status,
            "current_city": alumni.current_city,
            "profile_visibility": alumni.profile_visibility,
            "professional_skills": professional.professional_skills if professional else [],
            "industry": professional.industry if professional else None,
            "volunteer_badges": badges_by_user.get(alumni.user_id, []) if alumni.user_id else [],
        })
    return result


@app.post("/api/alumni")
def create_alumni(data: AlumniIn, user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
    if user.role not in {"admin", "core"}:
        raise HTTPException(403, "Administrator or core-team access is required")
    fields = data.model_dump()
    if not fields["student_id"]:
        raise HTTPException(400, "Link an alumni record to a student ID")
    linked_student = db.get(Student, fields["student_id"])
    if not linked_student:
        raise HTTPException(404, "Linked student not found")
    fields["user_id"] = linked_student.user_id
    if not fields["full_name"].strip():
        fields["full_name"] = linked_student.full_name
    fields["placement_status"] = "placed" if fields["placed"] else "not_placed"
    fields["company_name"] = fields["current_company"] or None
    fields["job_role"] = fields["job_title"] or None
    fields["current_location"] = fields["work_location"] or None
    alumni = Alumni(**fields)
    db.add(alumni)
    try:
        db.commit()
        db.refresh(alumni)
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "This student is already linked to an alumni record")
    return alumni_dict(alumni)


@app.put("/api/alumni/{alumni_id}")
def update_alumni(alumni_id: int, data: AlumniIn, user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
    if user.role not in {"admin", "core"}:
        raise HTTPException(403, "Administrator or core-team access is required")
    alumni = db.get(Alumni, alumni_id)
    if not alumni:
        raise HTTPException(404, "Alumni not found")
    fields = data.model_dump()
    if not fields["student_id"]:
        raise HTTPException(400, "Link an alumni record to a student ID")
    linked_student = db.get(Student, fields["student_id"])
    if not linked_student:
        raise HTTPException(404, "Linked student not found")
    if not fields["full_name"].strip():
        fields["full_name"] = linked_student.full_name
    fields["placement_status"] = "placed" if fields["placed"] else "not_placed"
    fields["company_name"] = fields["current_company"] or None
    fields["job_role"] = fields["job_title"] or None
    fields["current_location"] = fields["work_location"] or None
    for key, value in fields.items():
        setattr(alumni, key, value)
    try:
        db.commit()
        db.refresh(alumni)
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "This student is already linked to another alumni record")
    return alumni_dict(alumni)


@app.get("/api/informations")
def get_informations(
    zone: str = Query(default="", max_length=120),
    user: User = Depends(authenticated_user),
    db: Session = Depends(get_db),
):
    stmt = select(ZoneInformation).order_by(ZoneInformation.created_at.desc())
    if user.role == "student":
        student = db.scalar(select(Student).where(Student.user_id == user.id))
        own_zone = (student.zone_name or student.zone_incharge or "") if student else ""
        stmt = stmt.where((ZoneInformation.zone_name == own_zone) | (ZoneInformation.zone_name == ""))
    elif user.role == "alumni":
        from .models import MaatramZone
        assigned_zones = [
            z.name for z in db.scalars(select(MaatramZone).where(MaatramZone.incharge_user_id == user.id)).all()
        ]
        if zone.strip() and zone.strip() in assigned_zones:
            stmt = stmt.where((ZoneInformation.zone_name == zone.strip()) | (ZoneInformation.zone_name == ""))
        elif assigned_zones:
            stmt = stmt.where(or_(ZoneInformation.zone_name.in_(assigned_zones), ZoneInformation.zone_name == ""))
        else:
            stmt = stmt.where(ZoneInformation.zone_name == "")
    elif zone.strip():
        stmt = stmt.where((ZoneInformation.zone_name == zone.strip()) | (ZoneInformation.zone_name == ""))
    return [info_dict(x) for x in db.scalars(stmt.limit(200)).all()]


@app.post("/api/informations")
def post_information(payload: dict, user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
    if user.role not in {"admin", "core", "alumni"}:
        raise HTTPException(403, "You cannot publish zone information")
    title = str(payload.get("title", "")).strip()
    if not title or len(title) > 200:
        raise HTTPException(400, "A valid information title (1-200 characters) is required")
    zone_name = str(payload.get("zone_name", "")).strip()[:120]
    message = str(payload.get("message", ""))[:5000]
    link = str(payload.get("link", "")).strip()[:500]
    if link and not is_safe_external_url(link):
        raise HTTPException(400, "Shared links must use HTTPS")
    if user.role == "alumni":
        from .models import MaatramZone
        assigned_zones = {
            z.name for z in db.scalars(select(MaatramZone).where(MaatramZone.incharge_user_id == user.id)).all()
        }
        if not assigned_zones or not zone_name or zone_name not in assigned_zones:
            raise HTTPException(403, "Only assigned Zone In-Charges can publish information for their zone")
    attachment_name = str(payload.get("attachment_name", "")).strip()
    attachment_data = str(payload.get("attachment_data", "")).strip()
    if attachment_data:
        if not attachment_name:
            raise HTTPException(400, "Attachment filename is required")
        attachment_name = validate_base64_attachment(attachment_name, attachment_data)
    else:
        attachment_name = ""
    effective_role = "Admin" if user.role == "admin" else "Core Team" if user.role == "core" else "Zone Incharge"
    item = ZoneInformation(
        zone_name=zone_name,
        sender_name=user.display_name, sender_role=effective_role,
        title=title, message=message, link=link,
        attachment_name=attachment_name, attachment_data=attachment_data,
        zone_incharge=user.display_name, description=message, active=True,
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return info_dict(item)


@app.get("/api/feedback")
def get_feedback(
    zone: str = Query(default="", max_length=120),
    user: User = Depends(authenticated_user),
    db: Session = Depends(get_db),
):
    stmt = select(StudentFeedback).order_by(StudentFeedback.created_at.desc())
    if user.role == "student":
        student = db.scalar(select(Student).where(Student.user_id == user.id))
        if not student:
            return []
        stmt = stmt.where(StudentFeedback.student_id == student.id)
    elif user.role == "alumni":
        from .models import MaatramZone
        assigned_zones = [
            z.name for z in db.scalars(select(MaatramZone).where(MaatramZone.incharge_user_id == user.id)).all()
        ]
        if not assigned_zones:
            return []
        if zone.strip():
            if zone.strip() not in assigned_zones:
                raise HTTPException(403, "You can only view feedback for your assigned zone")
            stmt = stmt.where(StudentFeedback.zone_name == zone.strip())
        else:
            stmt = stmt.where(StudentFeedback.zone_name.in_(assigned_zones))
    elif user.role not in {"admin", "core"}:
        raise HTTPException(403, "You do not have access to student feedback")
    elif zone.strip():
        stmt = stmt.where(StudentFeedback.zone_name == zone.strip())
    return [feedback_dict(x) for x in db.scalars(stmt.limit(200)).all()]


@app.post("/api/feedback")
def post_feedback(payload: dict, user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
    if user.role != "student":
        raise HTTPException(403, "Only student accounts can submit feedback")
    message = str(payload.get("message", "")).strip()
    student_id = payload.get("student_id")
    if not message or not student_id:
        raise HTTPException(400, "Feedback message and student ID are required")
    try:
        student = db.get(Student, int(student_id))
    except (TypeError, ValueError):
        student = None
    if not student:
        raise HTTPException(404, "Student not found")
    if student.user_id != user.id:
        raise HTTPException(403, "You can only submit feedback for your own student profile")
    item = StudentFeedback(student_id=student.id, student_name=student.full_name,
                           zone_name=student.zone_name or student.zone_incharge or "", message=message,
                           feedback=message, feedback_type="general", submitted_by=student.full_name)
    db.add(item)
    db.commit()
    db.refresh(item)
    return {"id": item.id, "message": "Feedback sent to your zone team"}


@app.put("/api/students/{student_id}/assignment")
def assign_student(student_id: int, payload: dict, user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
    if user.role not in {"admin", "core"}:
        raise HTTPException(403, "Administrator or core-team access is required")
    student = db.get(Student, student_id)
    if not student:
        raise HTTPException(404, "Student not found")
    for key in ["zone_name", "zone_incharge", "college", "department", "anchor_name", "mentor_name", "spoc_name"]:
        if key in payload:
            value = str(payload[key] or "")
            setattr(student, key, value)
            if key == "zone_name":
                student.zone = value
    db.commit()
    db.refresh(student)
    return student_dict(student)


# Alumni community: project participation and availability for Maatram initiatives.
@app.get("/api/alumni/projects")
def get_alumni_projects(user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
    if user.role == "student":
        return []
    if user.role not in {"admin", "core", "alumni"}:
        raise HTTPException(403, "You do not have access to alumni projects")
    rows = db.scalars(select(AlumniProject).order_by(AlumniProject.created_at.desc())).all()
    return [{c.name: getattr(x, c.name) for c in x.__table__.columns} for x in rows]


@app.post("/api/alumni/projects")
def create_alumni_project(payload: dict, user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
    if user.role != "alumni":
        raise HTTPException(403, "Alumni access is required to submit a project")
    title = str(payload.get("title", "")).strip()
    project_type = str(payload.get("project_type", "")).strip()
    if not title or len(title) > 200 or not project_type or len(project_type) > 80:
        raise HTTPException(400, "A valid project type and title are required")
    photo_data = payload.get("photo_data") or None
    photo_name = None
    if photo_data:
        photo_str = str(photo_data).strip()
        validate_base64_image_data_uri(photo_str, max_decoded_bytes=3 * 1024 * 1024)
        photo_data = photo_str
        photo_name = sanitize_filename(str(payload.get("photo_name") or "activity-photo.png"), fallback="activity-photo.png")
    try:
        participant_count = int(payload.get("participant_count")) if payload.get("participant_count") not in (None, "") else None
    except (TypeError, ValueError):
        raise HTTPException(400, "Participant count must be a number")
    if participant_count is not None and (participant_count < 0 or participant_count > 1_000_000):
        raise HTTPException(400, "Participant count must be between 0 and 1,000,000")
    item = AlumniProject(
        project_type=project_type, title=title, alumni_user_id=user.id,
        alumni_name=user.display_name, activity_date=str(payload.get("activity_date") or "")[:30] or None,
        activity_time=str(payload.get("activity_time") or "")[:20] or None, place=str(payload.get("place") or "")[:255] or None,
        latitude=str(payload.get("latitude") or "")[:40] or None, longitude=str(payload.get("longitude") or "")[:40] or None,
        details=str(payload.get("details") or "")[:5000] or None, participant_count=participant_count,
        photo_data=photo_data, photo_name=photo_name,
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return {c.name: getattr(item, c.name) for c in item.__table__.columns}


@app.get("/api/alumni/availability")
def get_alumni_availability(user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
    if user.role == "student":
        return []
    if user.role not in {"admin", "core", "alumni"}:
        raise HTTPException(403, "You do not have access to alumni availability")
    rows = db.scalars(select(AlumniAvailability).order_by(AlumniAvailability.created_at.desc())).all()
    result = []
    for row in rows:
        item = {column.name: getattr(row, column.name) for column in row.__table__.columns}
        if user.role == "alumni" and row.alumni_user_id != user.id:
            item["contact_email"] = None
            item["contact_phone"] = None
        result.append(item)
    return result


@app.post("/api/alumni/availability")
def create_alumni_availability(payload: dict, user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
    if user.role != "alumni":
        raise HTTPException(403, "Alumni access is required to share availability")
    skill_area = str(payload.get("skill_area", "")).strip()
    available_for = str(payload.get("available_for", "")).strip()
    if not skill_area or len(skill_area) > 160 or not available_for or len(available_for) > 255:
        raise HTTPException(400, "A valid skill area and project availability are required")
    item = AlumniAvailability(
        alumni_user_id=user.id, alumni_name=user.display_name,
        skill_area=skill_area, available_for=available_for,
        availability_status=str(payload.get("availability_status") or "Available"),
        available_from=payload.get("available_from") or None,
        contact_email=payload.get("contact_email") or user.email,
        contact_phone=payload.get("contact_phone") or user.phone,
        notes=payload.get("notes") or None,
    )
    db.add(item)
    ensure_registered_volunteer_badge(user.id, db)
    db.commit()
    db.refresh(item)
    return {c.name: getattr(item, c.name) for c in item.__table__.columns}


def require_volunteering_manager(user: User) -> None:
    if user.role not in {"admin", "core"}:
        raise HTTPException(403, "Administrator or authorized core-team access is required")


def volunteer_profile_payload(profile: AlumniVolunteerProfile | None) -> dict[str, Any] | None:
    if profile is None:
        return None
    return {
        "id": profile.id,
        "interests": profile.interests or [],
        "other_interest": profile.other_interest or "",
        "availability": profile.availability,
        "preferred_days": profile.preferred_days or [],
        "preferred_time": profile.preferred_time or "",
        "available_hours": profile.available_hours,
        "preferred_location": profile.preferred_location or "",
        "participation_mode": profile.participation_mode,
        "contribution_description": profile.contribution_description or "",
        "registered_at": profile.registered_at,
        "updated_at": profile.updated_at,
    }


def volunteer_opportunity_payload(
    opportunity: AlumniVolunteerOpportunity,
    db: Session,
) -> dict[str, Any]:
    registration_count = db.scalar(
        select(func.count(AlumniVolunteerRegistration.id)).where(
            AlumniVolunteerRegistration.opportunity_id == opportunity.id,
            AlumniVolunteerRegistration.status.in_(("Pending", "Approved")),
        )
    ) or 0
    return {
        "id": opportunity.id,
        "title": opportunity.title,
        "description": opportunity.description,
        "project_name": opportunity.project_name,
        "category": opportunity.category,
        "required_skills": opportunity.required_skills or [],
        "location": opportunity.location,
        "participation_mode": opportunity.participation_mode,
        "required_volunteers": opportunity.required_volunteers,
        "registration_count": registration_count,
        "remaining_slots": max(0, opportunity.required_volunteers - registration_count),
        "start_date": opportunity.start_date,
        "end_date": opportunity.end_date,
        "registration_deadline": opportunity.registration_deadline,
        "contact_person": opportunity.contact_person,
        "status": opportunity.status,
        "created_at": opportunity.created_at,
        "updated_at": opportunity.updated_at,
    }


def volunteer_registration_payload(
    registration: AlumniVolunteerRegistration,
    db: Session,
    include_owner: bool = False,
) -> dict[str, Any]:
    opportunity = db.get(AlumniVolunteerOpportunity, registration.opportunity_id)
    payload = {
        "id": registration.id,
        "opportunity_id": registration.opportunity_id,
        "opportunity_title": opportunity.title if opportunity else "Opportunity unavailable",
        "project_name": opportunity.project_name if opportunity else "",
        "status": registration.status,
        "decision_note": registration.decision_note or "",
        "registered_at": registration.registered_at,
        "updated_at": registration.updated_at,
    }
    if include_owner:
        owner = db.get(User, registration.user_id)
        payload["user_id"] = registration.user_id
        payload["alumni_name"] = owner.display_name if owner else "Alumni account unavailable"
    return payload


def volunteer_contribution_payload(
    contribution: AlumniVolunteerContribution,
    db: Session,
    include_owner: bool = False,
) -> dict[str, Any]:
    opportunity = db.get(AlumniVolunteerOpportunity, contribution.opportunity_id) if contribution.opportunity_id else None
    payload = {
        "id": contribution.id,
        "opportunity_id": contribution.opportunity_id,
        "opportunity_title": opportunity.title if opportunity else "",
        "title": contribution.title,
        "category": contribution.category,
        "description": contribution.description,
        "contribution_date": contribution.contribution_date,
        "status": contribution.status,
        "verification_note": contribution.verification_note or "",
        "verified_at": contribution.verified_at,
        "created_at": contribution.created_at,
    }
    if include_owner:
        owner = db.get(User, contribution.user_id)
        payload["user_id"] = contribution.user_id
        payload["alumni_name"] = owner.display_name if owner else "Alumni account unavailable"
    return payload


def ensure_registered_volunteer_badge(user_id: int, db: Session) -> None:
    exists = db.scalar(
        select(AlumniVolunteerBadge.id).where(
            AlumniVolunteerBadge.user_id == user_id,
            AlumniVolunteerBadge.badge_type == "Registered Volunteer",
        )
    )
    if exists is None:
        db.add(AlumniVolunteerBadge(user_id=user_id, badge_type="Registered Volunteer"))


def career_notification(db: Session, user_id: int, title: str, message: str, link: str = "Alumni Connect") -> None:
    db.add(InAppNotification(
        user_id=user_id,
        title=title[:180],
        message=message,
        notification_type="career",
        link=link[:120],
    ))


def career_development_for(alumni: Alumni, user: User, db: Session, create: bool = False) -> AlumniCareerDevelopment | None:
    profile = db.scalar(
        select(AlumniCareerDevelopment).where(AlumniCareerDevelopment.alumni_id == alumni.id)
    )
    if profile is None and create:
        profile = AlumniCareerDevelopment(alumni_id=alumni.id, user_id=user.id)
        db.add(profile)
        db.flush()
    return profile


CAREER_COMPLETION_REQUIREMENTS = (
    ("career_goals", "Choose at least one career goal", 20),
    ("current_career_status", "Add your current career status", 10),
    ("domain", "Add a current or target domain", 15),
    ("designation", "Add a current or target designation", 10),
    ("skills", "Add skills or technologies to develop", 20),
    ("work_preference", "Add a preferred location or work mode", 15),
    ("career_path", "Add a certification, study, or business plan", 10),
)


def career_profile_completion(profile: AlumniCareerDevelopment) -> dict[str, Any]:
    values = {
        "career_goals": bool(profile.career_goals),
        "current_career_status": bool(profile.current_career_status),
        "domain": bool(profile.current_domain or profile.target_domain),
        "designation": bool(profile.current_designation or profile.target_designation),
        "skills": bool(profile.skills_to_improve or profile.technologies_to_learn),
        "work_preference": bool(profile.preferred_work_location or profile.work_mode_preference),
        "career_path": bool(
            profile.certifications_planned or profile.higher_studies_preferences
            or profile.business_startup_interests
        ),
    }
    checklist = [
        {"key": key, "label": label, "weight": weight, "complete": values[key]}
        for key, label, weight in CAREER_COMPLETION_REQUIREMENTS
    ]
    percentage = sum(item["weight"] for item in checklist if item["complete"])
    not_seeking = "Not Looking for Opportunities Currently" in (profile.career_goals or [])
    readiness_criteria = (
        values["career_goals"],
        values["domain"],
        values["skills"],
        values["work_preference"],
    )
    readiness = (
        "Not seeking opportunities" if not_seeking and len(profile.career_goals or []) == 1
        else "Ready to explore" if all(readiness_criteria)
        else "In progress"
    )
    return {
        "percentage": percentage,
        "checklist": checklist,
        "missing_details": [item["label"] for item in checklist if not item["complete"]],
        "readiness_status": readiness,
        "readiness_rules": (
            "Ready to explore requires at least one career goal, a current or target domain, "
            "skills or technologies to develop, and a preferred location or work mode. "
            "This is a checklist, not a predictive score."
        ),
    }


def career_development_payload(
    profile: AlumniCareerDevelopment | None,
    include_private: bool = False,
) -> dict[str, Any] | None:
    if profile is None:
        return None
    payload = {
        "id": profile.id,
        "career_goals": profile.career_goals or [],
        "current_career_status": profile.current_career_status or "",
        "current_job_education_status": profile.current_job_education_status or "",
        "current_domain": profile.current_domain or "",
        "target_domain": profile.target_domain or "",
        "current_designation": profile.current_designation or "",
        "target_designation": profile.target_designation or "",
        "current_company_institution": profile.current_company_institution or "",
        "preferred_companies": profile.preferred_companies or [],
        "preferred_job_roles": profile.preferred_job_roles or [],
        "preferred_work_location": profile.preferred_work_location or "",
        "work_mode_preference": profile.work_mode_preference or "",
        "skills_to_improve": profile.skills_to_improve or [],
        "technologies_to_learn": profile.technologies_to_learn or [],
        "certifications_planned": profile.certifications_planned or [],
        "higher_studies_preferences": profile.higher_studies_preferences or [],
        "study_abroad_countries": profile.study_abroad_countries or [],
        "business_startup_interests": profile.business_startup_interests or "",
        "profile_visibility": profile.profile_visibility,
        "updated_at": profile.updated_at,
        "completion": career_profile_completion(profile),
    }
    if include_private:
        payload.update({
            "expected_salary_range": profile.expected_salary_range or "",
            "career_challenges": profile.career_challenges or "",
            "guidance_or_mentorship_needed": profile.guidance_or_mentorship_needed or "",
            "preferred_contact_method": profile.preferred_contact_method or "",
        })
    return payload


def career_skill_payload(skill: AlumniCareerSkillPlan) -> dict[str, Any]:
    return {
        "id": skill.id,
        "skill_name": skill.skill_name,
        "status": skill.status,
        "target_completion_date": skill.target_completion_date,
        "resource_url": skill.resource_url or "",
        "progress_percent": skill.progress_percent,
        "has_certificate": bool(skill.certificate_data),
        "certificate_filename": skill.certificate_filename or "",
        "certificate_url": f"/api/alumni/career-growth/skills/{skill.id}/certificate" if skill.certificate_data else "",
        "created_at": skill.created_at,
        "updated_at": skill.updated_at,
        "completed_at": skill.completed_at,
    }


def career_guidance_payload(request: CareerGuidanceRequest, db: Session) -> dict[str, Any]:
    requester = db.get(User, request.requester_id)
    mentor = db.get(User, request.mentor_user_id) if request.mentor_user_id else None
    history = db.scalars(
        select(CareerGuidanceHistory)
        .where(CareerGuidanceHistory.request_id == request.id)
        .order_by(CareerGuidanceHistory.created_at.asc())
    ).all()
    return {
        "id": request.id,
        "requester_id": request.requester_id,
        "requester_name": requester.display_name if requester else "Alumni",
        "preferred_mentor_domain": request.preferred_mentor_domain,
        "guidance_type": request.guidance_type,
        "availability": request.availability,
        "problem_description": request.problem_description,
        "status": request.status,
        "mentor_user_id": request.mentor_user_id,
        "mentor_name": mentor.display_name if mentor else "",
        "meeting_notes": request.meeting_notes or "",
        "created_at": request.created_at,
        "updated_at": request.updated_at,
        "history": [{
            "action": item.action,
            "status": item.status,
            "note": item.note or "",
            "performed_by": item.performed_by,
            "created_at": item.created_at,
        } for item in history],
    }


def career_opportunity_payload(
    opportunity: CareerOpportunity,
    user_id: int | None = None,
    db: Session | None = None,
) -> dict[str, Any]:
    creator = db.get(User, opportunity.created_by) if db else None
    saved = bool(user_id and db and db.scalar(select(CareerSavedOpportunity.id).where(
        CareerSavedOpportunity.user_id == user_id,
        CareerSavedOpportunity.opportunity_id == opportunity.id,
    )))
    application = db.scalar(select(CareerOpportunityApplication).where(
        CareerOpportunityApplication.user_id == user_id,
        CareerOpportunityApplication.opportunity_id == opportunity.id,
    )) if user_id and db else None
    return {
        "id": opportunity.id,
        "title": opportunity.title,
        "opportunity_type": opportunity.opportunity_type,
        "company_organization": opportunity.company_organization,
        "description": opportunity.description,
        "required_skills": opportunity.required_skills or [],
        "eligibility": opportunity.eligibility or "",
        "location": opportunity.location or "",
        "work_mode": opportunity.work_mode,
        "experience_requirement": opportunity.experience_requirement or "",
        "application_deadline": opportunity.application_deadline,
        "external_application_url": opportunity.external_application_url or "",
        "contact_information": opportunity.contact_information or "",
        "status": opportunity.status,
        "published_by": creator.display_name if creator else "Maatram team",
        "published_at": opportunity.published_at,
        "created_at": opportunity.created_at,
        "is_saved": saved,
        "application": {
            "id": application.id,
            "status": application.status,
            "notes": application.notes or "",
            "updated_at": application.updated_at,
        } if application else None,
    }


def career_guidance_access_allowed(request: CareerGuidanceRequest, user: User) -> bool:
    return (
        user.role in {"admin", "core"}
        or request.requester_id == user.id
        or request.mentor_user_id == user.id
    )


def career_opportunity_access_allowed(opportunity: CareerOpportunity, user: User) -> bool:
    return (
        opportunity.status == "Published"
        or opportunity.created_by == user.id
        or user.role in {"admin", "core"}
    )


@app.get("/api/alumni/volunteering/me")
def get_my_volunteering_dashboard(user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
    alumni, _ = current_alumni_user(user, db)
    profile = db.scalar(
        select(AlumniVolunteerProfile).where(AlumniVolunteerProfile.alumni_id == alumni.id)
    )
    registrations = db.scalars(
        select(AlumniVolunteerRegistration)
        .where(AlumniVolunteerRegistration.user_id == user.id)
        .order_by(AlumniVolunteerRegistration.registered_at.desc())
        .limit(100)
    ).all()
    contributions = db.scalars(
        select(AlumniVolunteerContribution)
        .where(AlumniVolunteerContribution.user_id == user.id)
        .order_by(AlumniVolunteerContribution.contribution_date.desc())
        .limit(100)
    ).all()
    return {
        "profile": volunteer_profile_payload(profile),
        "badges": volunteer_badges_for_user(user.id, db),
        "interest_options": list(ALUMNI_VOLUNTEERING_AREAS),
        "badge_types": list(VOLUNTEER_BADGE_TYPES),
        "registrations": [volunteer_registration_payload(item, db) for item in registrations],
        "contributions": [volunteer_contribution_payload(item, db) for item in contributions],
    }


@app.put("/api/alumni/volunteering/profile")
def update_my_volunteering_profile(
    data: AlumniVolunteerProfileIn,
    user: User = Depends(authenticated_user),
    db: Session = Depends(get_db),
):
    alumni, _ = current_alumni_user(user, db)
    profile = db.scalar(
        select(AlumniVolunteerProfile).where(AlumniVolunteerProfile.alumni_id == alumni.id)
    )
    is_new_profile = profile is None
    if profile is None:
        profile = AlumniVolunteerProfile(alumni_id=alumni.id, user_id=user.id)
        db.add(profile)
    optional_fields = {
        "other_interest", "preferred_time", "preferred_location", "contribution_description",
    }
    for key, value in data.model_dump().items():
        if key in optional_fields and not value:
            value = None
        setattr(profile, key, value)
    ensure_registered_volunteer_badge(user.id, db)
    if is_new_profile:
        db.add(InAppNotification(
            user_id=user.id,
            title="Volunteer registration complete",
            message="Your volunteer interests and availability have been saved. Your Registered Volunteer badge is now on your profile.",
            notification_type="volunteer_registration",
            link="Volunteering",
        ))
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409, "A volunteering profile already exists for this Alumni account") from exc
    db.refresh(profile)
    return {
        "message": "Volunteering interests and availability saved",
        "profile": volunteer_profile_payload(profile),
        "badges": volunteer_badges_for_user(user.id, db),
    }


@app.get("/api/volunteering/opportunities")
def list_volunteering_opportunities(
    search: str = Query(default="", max_length=120),
    category: str = Query(default="", max_length=80),
    mode: str = Query(default="", max_length=20),
    status: str | None = Query(default=None, max_length=20),
    user: User = Depends(authenticated_user),
    db: Session = Depends(get_db),
):
    if user.role not in {"alumni", "admin", "core"}:
        raise HTTPException(403, "Alumni volunteering opportunities are not available to this account")
    stmt = select(AlumniVolunteerOpportunity)
    if user.role == "alumni":
        stmt = stmt.where(
            AlumniVolunteerOpportunity.status == "Open",
            AlumniVolunteerOpportunity.registration_deadline >= date.today(),
        )
    elif status:
        if status not in {"Open", "Closed", "Cancelled", "Completed"}:
            raise HTTPException(400, "Invalid opportunity status filter")
        stmt = stmt.where(AlumniVolunteerOpportunity.status == status)
    if category:
        stmt = stmt.where(AlumniVolunteerOpportunity.category == category)
    if mode:
        if mode not in {"Online", "Offline", "Hybrid"}:
            raise HTTPException(400, "Invalid opportunity mode filter")
        stmt = stmt.where(AlumniVolunteerOpportunity.participation_mode == mode)
    if search.strip():
        term = f"%{search.strip()}%"
        stmt = stmt.where(or_(
            AlumniVolunteerOpportunity.title.ilike(term),
            AlumniVolunteerOpportunity.project_name.ilike(term),
            AlumniVolunteerOpportunity.description.ilike(term),
            AlumniVolunteerOpportunity.location.ilike(term),
        ))
    rows = db.scalars(stmt.order_by(AlumniVolunteerOpportunity.start_date.asc()).limit(200)).all()
    return [volunteer_opportunity_payload(item, db) for item in rows]


@app.post("/api/volunteering/opportunities", status_code=201)
def create_volunteering_opportunity(
    data: AlumniVolunteerOpportunityIn,
    user: User = Depends(authenticated_user),
    db: Session = Depends(get_db),
):
    require_volunteering_manager(user)
    if data.status == "Open" and data.registration_deadline < date.today():
        raise HTTPException(400, "An open opportunity must have a future registration deadline")
    opportunity = AlumniVolunteerOpportunity(**data.model_dump(), created_by=user.id)
    db.add(opportunity)
    db.commit()
    db.refresh(opportunity)
    return volunteer_opportunity_payload(opportunity, db)


@app.put("/api/volunteering/opportunities/{opportunity_id}")
def update_volunteering_opportunity(
    opportunity_id: int,
    data: AlumniVolunteerOpportunityIn,
    user: User = Depends(authenticated_user),
    db: Session = Depends(get_db),
):
    require_volunteering_manager(user)
    opportunity = db.get(AlumniVolunteerOpportunity, opportunity_id)
    if not opportunity:
        raise HTTPException(404, "Volunteering opportunity not found")
    if data.status == "Open" and data.registration_deadline < date.today():
        raise HTTPException(400, "An open opportunity must have a future registration deadline")
    for key, value in data.model_dump().items():
        setattr(opportunity, key, value)
    db.commit()
    db.refresh(opportunity)
    return volunteer_opportunity_payload(opportunity, db)


@app.post("/api/volunteering/opportunities/{opportunity_id}/register", status_code=201)
def register_for_volunteering_opportunity(
    opportunity_id: int,
    user: User = Depends(authenticated_user),
    db: Session = Depends(get_db),
):
    if user.role != "alumni":
        raise HTTPException(403, "Only Alumni can register for volunteering opportunities")
    alumni, _ = current_alumni_user(user, db)
    opportunity = db.scalar(
        select(AlumniVolunteerOpportunity)
        .where(AlumniVolunteerOpportunity.id == opportunity_id)
        .with_for_update()
    )
    if not opportunity:
        raise HTTPException(404, "Volunteering opportunity not found")
    if opportunity.status != "Open" or opportunity.registration_deadline < date.today():
        raise HTTPException(409, "This opportunity is no longer accepting registrations")
    registration = db.scalar(select(AlumniVolunteerRegistration).where(
        AlumniVolunteerRegistration.opportunity_id == opportunity_id,
        AlumniVolunteerRegistration.user_id == user.id,
    ))
    if registration and registration.status in {"Pending", "Approved", "Completed"}:
        raise HTTPException(409, "You are already registered for this opportunity")
    active_count = db.scalar(select(func.count(AlumniVolunteerRegistration.id)).where(
        AlumniVolunteerRegistration.opportunity_id == opportunity_id,
        AlumniVolunteerRegistration.status.in_(("Pending", "Approved")),
    )) or 0
    if active_count >= opportunity.required_volunteers:
        raise HTTPException(409, "This opportunity has reached its volunteer limit")
    if registration is None:
        registration = AlumniVolunteerRegistration(opportunity_id=opportunity_id, user_id=user.id)
        db.add(registration)
    else:
        registration.status = "Pending"
        registration.decision_note = None
        registration.reviewed_by = None
        registration.registered_at = datetime.now()
    if db.scalar(select(AlumniVolunteerProfile.id).where(
        AlumniVolunteerProfile.alumni_id == alumni.id,
    )) is None:
        db.add(AlumniVolunteerProfile(alumni_id=alumni.id, user_id=user.id))
    ensure_registered_volunteer_badge(user.id, db)
    db.add(InAppNotification(
        user_id=user.id,
        title="Volunteering registration received",
        message=f"Your registration for {opportunity.title} is pending review.",
        notification_type="volunteer_registration",
        link="Volunteering",
    ))
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409, "You are already registered for this opportunity") from exc
    db.refresh(registration)
    return volunteer_registration_payload(registration, db)


@app.delete("/api/volunteering/registrations/{registration_id}")
def cancel_volunteering_registration(
    registration_id: int,
    user: User = Depends(authenticated_user),
    db: Session = Depends(get_db),
):
    if user.role != "alumni":
        raise HTTPException(403, "Only Alumni can cancel their volunteering registration")
    registration = db.scalar(
        select(AlumniVolunteerRegistration)
        .where(AlumniVolunteerRegistration.id == registration_id)
        .with_for_update()
    )
    if not registration:
        raise HTTPException(404, "Volunteering registration not found")
    if registration.user_id != user.id:
        raise HTTPException(403, "You can only cancel your own registration")
    opportunity = db.get(AlumniVolunteerOpportunity, registration.opportunity_id)
    if registration.status not in {"Pending", "Approved"} or (
        opportunity and opportunity.start_date <= date.today()
    ):
        raise HTTPException(409, "This registration can no longer be cancelled")
    registration.status = "Cancelled"
    db.add(InAppNotification(
        user_id=user.id,
        title="Volunteering registration cancelled",
        message=f"Your registration for {opportunity.title if opportunity else 'the opportunity'} was cancelled.",
        notification_type="volunteer_registration",
        link="Volunteering",
    ))
    db.commit()
    return {"message": "Volunteering registration cancelled"}


@app.patch("/api/volunteering/registrations/{registration_id}/status")
def review_volunteering_registration(
    registration_id: int,
    data: AlumniVolunteerRegistrationDecisionIn,
    user: User = Depends(authenticated_user),
    db: Session = Depends(get_db),
):
    require_volunteering_manager(user)
    registration = db.scalar(
        select(AlumniVolunteerRegistration)
        .where(AlumniVolunteerRegistration.id == registration_id)
        .with_for_update()
    )
    if not registration:
        raise HTTPException(404, "Volunteering registration not found")
    if registration.status != "Pending":
        raise HTTPException(409, "Only pending registrations can be approved or rejected")
    opportunity = db.get(AlumniVolunteerOpportunity, registration.opportunity_id)
    if data.status == "Approved" and opportunity:
        approved_count = db.scalar(select(func.count(AlumniVolunteerRegistration.id)).where(
            AlumniVolunteerRegistration.opportunity_id == opportunity.id,
            AlumniVolunteerRegistration.status == "Approved",
        )) or 0
        if approved_count >= opportunity.required_volunteers:
            raise HTTPException(409, "The opportunity already has the required number of approved volunteers")
    registration.status = data.status
    registration.decision_note = data.note or None
    registration.reviewed_by = user.id
    volunteer = db.get(User, registration.user_id)
    if volunteer:
        db.add(InAppNotification(
            user_id=volunteer.id,
            title=f"Volunteering registration {data.status.lower()}",
            message=f"Your registration for {opportunity.title if opportunity else 'the opportunity'} was {data.status.lower()}.",
            notification_type="volunteer_registration",
            link="Volunteering",
        ))
    db.commit()
    return volunteer_registration_payload(registration, db, include_owner=True)


@app.post("/api/alumni/volunteering/contributions", status_code=201)
def report_volunteering_contribution(
    data: AlumniVolunteerContributionIn,
    user: User = Depends(authenticated_user),
    db: Session = Depends(get_db),
):
    if user.role != "alumni":
        raise HTTPException(403, "Only Alumni can report their own volunteering contribution")
    if data.contribution_date > date.today():
        raise HTTPException(400, "Contribution date cannot be in the future")
    opportunity = None
    if data.opportunity_id:
        opportunity = db.get(AlumniVolunteerOpportunity, data.opportunity_id)
        if not opportunity:
            raise HTTPException(404, "Volunteering opportunity not found")
        registration = db.scalar(select(AlumniVolunteerRegistration).where(
            AlumniVolunteerRegistration.opportunity_id == opportunity.id,
            AlumniVolunteerRegistration.user_id == user.id,
            AlumniVolunteerRegistration.status == "Approved",
        ))
        if not registration:
            raise HTTPException(403, "An approved registration is required to report against this opportunity")
    contribution = AlumniVolunteerContribution(
        user_id=user.id,
        opportunity_id=opportunity.id if opportunity else None,
        **data.model_dump(exclude={"opportunity_id"}),
    )
    db.add(contribution)
    db.commit()
    db.refresh(contribution)
    return volunteer_contribution_payload(contribution, db)


@app.patch("/api/volunteering/contributions/{contribution_id}/review")
def review_volunteering_contribution(
    contribution_id: int,
    data: AlumniVolunteerContributionReviewIn,
    user: User = Depends(authenticated_user),
    db: Session = Depends(get_db),
):
    require_volunteering_manager(user)
    contribution = db.scalar(
        select(AlumniVolunteerContribution)
        .where(AlumniVolunteerContribution.id == contribution_id)
        .with_for_update()
    )
    if not contribution:
        raise HTTPException(404, "Volunteering contribution not found")
    if contribution.status != "Pending":
        raise HTTPException(409, "Only pending contributions can be verified or rejected")
    if data.status == "Rejected" and data.badge_types:
        raise HTTPException(400, "Volunteer badges can only be awarded for verified contributions")
    if data.status == "Verified":
        db.scalar(select(User.id).where(User.id == contribution.user_id).with_for_update())
    contribution.status = data.status
    contribution.verification_note = data.note or None
    contribution.verified_by = user.id
    if data.status == "Verified":
        contribution.verified_at = datetime.now()
        requested_badges = {"Active Volunteer", *data.badge_types}
        for badge_type in requested_badges:
            exists = db.scalar(select(AlumniVolunteerBadge.id).where(
                AlumniVolunteerBadge.user_id == contribution.user_id,
                AlumniVolunteerBadge.badge_type == badge_type,
            ))
            if exists is None:
                db.add(AlumniVolunteerBadge(
                    user_id=contribution.user_id,
                    badge_type=badge_type,
                    contribution_id=contribution.id,
                    awarded_by=user.id,
                ))
        if contribution.opportunity_id:
            registration = db.scalar(select(AlumniVolunteerRegistration).where(
                AlumniVolunteerRegistration.opportunity_id == contribution.opportunity_id,
                AlumniVolunteerRegistration.user_id == contribution.user_id,
                AlumniVolunteerRegistration.status == "Approved",
            ))
            if registration:
                registration.status = "Completed"
    volunteer = db.get(User, contribution.user_id)
    if volunteer:
        message = (
            "Your volunteering contribution was verified. Verified badges have been added to your profile."
            if data.status == "Verified" else
            "Your volunteering contribution was reviewed but could not be verified."
        )
        db.add(InAppNotification(
            user_id=volunteer.id,
            title=f"Volunteering contribution {data.status.lower()}",
            message=message,
            notification_type="volunteer_contribution",
            link="Volunteering",
        ))
    db.commit()
    return volunteer_contribution_payload(contribution, db, include_owner=True)


@app.get("/api/volunteering/management")
def get_volunteering_management(
    search: str = Query(default="", max_length=120),
    user: User = Depends(authenticated_user),
    db: Session = Depends(get_db),
):
    require_volunteering_manager(user)
    term = f"%{search.strip()}%" if search.strip() else None
    profile_stmt = select(AlumniVolunteerProfile, User.display_name).join(
        User, AlumniVolunteerProfile.user_id == User.id
    )
    registration_stmt = select(AlumniVolunteerRegistration).order_by(
        AlumniVolunteerRegistration.registered_at.desc()
    )
    contribution_stmt = select(AlumniVolunteerContribution).order_by(
        AlumniVolunteerContribution.created_at.desc()
    )
    if term:
        profile_stmt = profile_stmt.where(or_(User.display_name.ilike(term), User.email.ilike(term)))
        matching_users = select(User.id).where(or_(User.display_name.ilike(term), User.email.ilike(term)))
        registration_stmt = registration_stmt.where(AlumniVolunteerRegistration.user_id.in_(matching_users))
        contribution_stmt = contribution_stmt.where(AlumniVolunteerContribution.user_id.in_(matching_users))
    profiles = db.execute(profile_stmt.order_by(AlumniVolunteerProfile.updated_at.desc()).limit(200)).all()
    registrations = db.scalars(registration_stmt.limit(200)).all()
    contributions = db.scalars(contribution_stmt.limit(200)).all()
    opportunities = db.scalars(
        select(AlumniVolunteerOpportunity)
        .order_by(AlumniVolunteerOpportunity.created_at.desc())
        .limit(200)
    ).all()
    return {
        "stats": {
            "registered_volunteers": db.scalar(select(func.count(AlumniVolunteerProfile.id))) or 0,
            "open_opportunities": db.scalar(select(func.count(AlumniVolunteerOpportunity.id)).where(
                AlumniVolunteerOpportunity.status == "Open",
            )) or 0,
            "pending_registrations": db.scalar(select(func.count(AlumniVolunteerRegistration.id)).where(
                AlumniVolunteerRegistration.status == "Pending",
            )) or 0,
            "pending_contributions": db.scalar(select(func.count(AlumniVolunteerContribution.id)).where(
                AlumniVolunteerContribution.status == "Pending",
            )) or 0,
            "verified_contributions": db.scalar(select(func.count(AlumniVolunteerContribution.id)).where(
                AlumniVolunteerContribution.status == "Verified",
            )) or 0,
        },
        "profiles": [{
            **volunteer_profile_payload(profile),
            "user_id": profile.user_id,
            "alumni_name": display_name,
        } for profile, display_name in profiles],
        "opportunities": [volunteer_opportunity_payload(item, db) for item in opportunities],
        "registrations": [volunteer_registration_payload(item, db, include_owner=True) for item in registrations],
        "contributions": [volunteer_contribution_payload(item, db, include_owner=True) for item in contributions],
        "badge_types": list(VOLUNTEER_BADGE_TYPES),
        "badges": [{
            "user_id": badge.user_id,
            "alumni_name": db.get(User, badge.user_id).display_name if db.get(User, badge.user_id) else "",
            "badge_type": badge.badge_type,
            "earned_at": badge.earned_at,
        } for badge in db.scalars(
            select(AlumniVolunteerBadge).order_by(AlumniVolunteerBadge.earned_at.desc()).limit(300)
        ).all()],
    }


def career_opportunity_matches(opportunity: CareerOpportunity, profile: AlumniCareerDevelopment) -> list[str]:
    matches = []
    goal_type_map = {
        "Looking for a Job": {"Job"},
        "Switching to a Better Job": {"Job", "Referral"},
        "Seeking Internship Opportunities": {"Internship"},
        "Preparing for Higher Studies": {"Higher Studies", "Scholarship"},
        "Planning to Study Abroad": {"Higher Studies", "Scholarship"},
        "Starting a Business / Startup": {"Startup / Business Support", "Mentorship"},
        "Becoming a Freelancer": {"Freelance Opportunity", "Job"},
        "Seeking Career Guidance": {"Mentorship"},
    }
    relevant_types = set()
    for goal in profile.career_goals or []:
        relevant_types.update(goal_type_map.get(goal, set()))
    if opportunity.opportunity_type in relevant_types:
        matches.append("Career goal")
    desired_skills = {
        item.casefold()
        for item in (profile.skills_to_improve or []) + (profile.technologies_to_learn or [])
    }
    opportunity_skills = {item.casefold() for item in opportunity.required_skills or []}
    if desired_skills.intersection(opportunity_skills):
        matches.append("Skills")
    location = (profile.preferred_work_location or "").casefold()
    opportunity_location = (opportunity.location or "").casefold()
    if location and opportunity_location and (
        location in opportunity_location or opportunity_location in location
    ):
        matches.append("Location")
    return matches


def career_dashboard_reminders(user: User, profile: AlumniCareerDevelopment | None, db: Session) -> None:
    now = datetime.now()
    if profile is None or (
        profile.updated_at and profile.updated_at < now - timedelta(days=90)
    ):
        recent_reminder = db.scalar(select(InAppNotification.id).where(
            InAppNotification.user_id == user.id,
            InAppNotification.notification_type == "career",
            InAppNotification.title == "Refresh your career profile",
            InAppNotification.created_at >= now - timedelta(days=30),
        ))
        if recent_reminder is None:
            career_notification(
                db, user.id, "Refresh your career profile",
                "Review your goals, skills, and preferences so your career dashboard stays useful.",
            )
    upcoming = db.execute(
        select(CareerOpportunityApplication, CareerOpportunity)
        .join(CareerOpportunity, CareerOpportunity.id == CareerOpportunityApplication.opportunity_id)
        .where(
            CareerOpportunityApplication.user_id == user.id,
            CareerOpportunityApplication.status.notin_(["Withdrawn", "Rejected", "Offer"]),
            CareerOpportunity.status == "Published",
            CareerOpportunity.application_deadline >= date.today(),
            CareerOpportunity.application_deadline <= date.today() + timedelta(days=7),
        )
    ).all()
    for application, opportunity in upcoming:
        reminder_title = f"Deadline approaching: {opportunity.title}"[:180]
        recent_reminder = db.scalar(select(InAppNotification.id).where(
            InAppNotification.user_id == user.id,
            InAppNotification.notification_type == "career",
            InAppNotification.title == reminder_title,
            InAppNotification.created_at >= now - timedelta(days=7),
        ))
        if recent_reminder is None:
            career_notification(
                db, user.id, reminder_title,
                f"Your application deadline is {opportunity.application_deadline.isoformat()}.",
                "Alumni Connect",
            )


@app.get("/api/alumni/career-growth/dashboard")
def get_career_growth_dashboard(user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
    alumni, _ = current_alumni_user(user, db)
    profile = career_development_for(alumni, user, db)
    skills = db.scalars(
        select(AlumniCareerSkillPlan)
        .where(AlumniCareerSkillPlan.user_id == user.id)
        .order_by(AlumniCareerSkillPlan.updated_at.desc())
        .limit(100)
    ).all()
    guidance = db.scalars(
        select(CareerGuidanceRequest)
        .where(CareerGuidanceRequest.requester_id == user.id)
        .order_by(CareerGuidanceRequest.created_at.desc())
        .limit(50)
    ).all()
    announcements = db.scalars(
        select(CareerAnnouncement).order_by(CareerAnnouncement.created_at.desc()).limit(10)
    ).all()
    active_opportunities = db.scalars(
        select(CareerOpportunity).where(
            CareerOpportunity.status == "Published",
            or_(
                CareerOpportunity.application_deadline.is_(None),
                CareerOpportunity.application_deadline >= date.today(),
            ),
        ).order_by(CareerOpportunity.published_at.desc(), CareerOpportunity.created_at.desc()).limit(100)
    ).all()
    matched_opportunities = []
    if profile:
        for opportunity in active_opportunities:
            reasons = career_opportunity_matches(opportunity, profile)
            if reasons:
                matched_opportunities.append({
                    **career_opportunity_payload(opportunity, user.id, db),
                    "match_reasons": reasons,
                })
    timeline = []
    for event in db.scalars(
        select(AlumniTimelineEvent).where(AlumniTimelineEvent.alumni_id == alumni.id)
        .order_by(AlumniTimelineEvent.event_date.desc()).limit(50)
    ).all():
        if event.visibility == "Public" or event.alumni_id == alumni.id:
            timeline.append({
                "type": "career_event",
                "title": event.title,
                "date": event.event_date,
                "status": event.event_type,
            })
    for skill in skills:
        if skill.status != "Planned":
            timeline.append({
                "type": "learning",
                "title": skill.skill_name,
                "date": skill.completed_at or skill.updated_at,
                "status": skill.status,
                "progress_percent": skill.progress_percent,
            })
    for request_item in guidance:
        timeline.append({
            "type": "guidance",
            "title": request_item.guidance_type,
            "date": request_item.updated_at,
            "status": request_item.status,
        })
    timeline.sort(key=lambda item: item["date"] or datetime.min, reverse=True)
    career_dashboard_reminders(user, profile, db)
    db.commit()
    return {
        "profile": career_development_payload(profile, include_private=True),
        "completion": career_profile_completion(profile) if profile else {
            "percentage": 0,
            "checklist": [{"key": key, "label": label, "weight": weight, "complete": False}
                          for key, label, weight in CAREER_COMPLETION_REQUIREMENTS],
            "missing_details": [label for _, label, _ in CAREER_COMPLETION_REQUIREMENTS],
            "readiness_status": "In progress",
            "readiness_rules": (
                "Ready to explore requires a career goal, current or target domain, "
                "skills or technologies to develop, and preferred location or work mode."
            ),
        },
        "skills": [career_skill_payload(item) for item in skills],
        "learning_progress": {
            "total": len(skills),
            "completed": sum(item.status == "Completed" for item in skills),
            "average_percent": round(sum(item.progress_percent for item in skills) / len(skills)) if skills else 0,
        },
        "guidance_requests": [career_guidance_payload(item, db) for item in guidance],
        "matched_opportunities": matched_opportunities[:10],
        "upcoming_opportunities": [
            career_opportunity_payload(item, user.id, db) for item in active_opportunities[:10]
        ],
        "timeline": timeline[:50],
        "announcements": [{
            "id": item.id,
            "title": item.title,
            "message": item.message,
            "link": item.link or "",
            "created_at": item.created_at,
        } for item in announcements],
        "career_goals": list(ALUMNI_CAREER_GOALS),
        "opportunity_types": list(CAREER_OPPORTUNITY_TYPES),
    }


@app.put("/api/alumni/career-growth/profile")
def update_career_growth_profile(
    data: AlumniCareerDevelopmentIn,
    user: User = Depends(authenticated_user),
    db: Session = Depends(get_db),
):
    alumni, _ = current_alumni_user(user, db)
    profile = career_development_for(alumni, user, db, create=True)
    for key, value in data.model_dump().items():
        setattr(profile, key, value)
    profile.updated_at = datetime.now()
    db.commit()
    db.refresh(profile)
    return career_development_payload(profile, include_private=True)


@app.get("/api/alumni/career-growth/directory")
def list_public_career_profiles(
    search: str = Query(default="", max_length=120),
    domain: str = Query(default="", max_length=100),
    skill: str = Query(default="", max_length=100),
    user: User = Depends(authenticated_user),
    db: Session = Depends(get_db),
):
    if user.role != "alumni":
        raise HTTPException(403, "Alumni community access is required")
    term = f"%{search.strip()}%"
    domain_term = f"%{domain.strip()}%"
    profiles = db.scalars(
        select(AlumniCareerDevelopment).where(
            AlumniCareerDevelopment.profile_visibility == "Public to Alumni Community",
            or_(
                AlumniCareerDevelopment.current_domain.ilike(domain_term),
                AlumniCareerDevelopment.target_domain.ilike(domain_term),
            ) if domain.strip() else True,
        ).order_by(AlumniCareerDevelopment.updated_at.desc()).limit(200)
    ).all()
    results = []
    skill_term = skill.strip().casefold()
    for profile in profiles:
        alumni = db.get(Alumni, profile.alumni_id)
        owner = db.get(User, profile.user_id)
        if not alumni or not owner or profile.user_id == user.id:
            continue
        if search.strip() and term.strip("%").casefold() not in (
            f"{alumni.full_name} {alumni.department or ''} {alumni.batch or ''} "
            f"{profile.current_domain or ''} {profile.target_domain or ''}"
        ).casefold():
            continue
        public_skills = (profile.skills_to_improve or []) + (profile.technologies_to_learn or [])
        if skill_term and not any(skill_term in item.casefold() for item in public_skills):
            continue
        results.append({
            "alumni_id": alumni.id,
            "full_name": alumni.full_name,
            "batch": alumni.batch or "",
            "department": alumni.department or "",
            "career_goals": profile.career_goals or [],
            "current_domain": profile.current_domain or "",
            "target_domain": profile.target_domain or "",
            "current_designation": profile.current_designation or "",
            "target_designation": profile.target_designation or "",
            "skills_to_improve": profile.skills_to_improve or [],
            "technologies_to_learn": profile.technologies_to_learn or [],
            "profile_visibility": profile.profile_visibility,
        })
    return results


@app.get("/api/alumni/career-growth/skills")
def list_my_career_skills(user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
    current_alumni_user(user, db)
    skills = db.scalars(
        select(AlumniCareerSkillPlan).where(AlumniCareerSkillPlan.user_id == user.id)
        .order_by(AlumniCareerSkillPlan.updated_at.desc())
    ).all()
    return [career_skill_payload(item) for item in skills]


@app.post("/api/alumni/career-growth/skills", status_code=201)
def create_career_skill(
    data: AlumniCareerSkillPlanIn,
    user: User = Depends(authenticated_user),
    db: Session = Depends(get_db),
):
    current_alumni_user(user, db)
    duplicate = db.scalar(select(AlumniCareerSkillPlan.id).where(
        AlumniCareerSkillPlan.user_id == user.id,
        func.lower(AlumniCareerSkillPlan.skill_name) == data.skill_name.casefold(),
    ))
    if duplicate is not None:
        raise HTTPException(409, "This skill already exists in your learning plan")
    skill = AlumniCareerSkillPlan(
        user_id=user.id,
        **data.model_dump(),
        completed_at=datetime.now() if data.status == "Completed" else None,
    )
    db.add(skill)
    if data.status == "Completed":
        career_notification(
            db, user.id, "Learning milestone achieved",
            f"You marked {data.skill_name} as completed. Congratulations on your progress!",
        )
    db.commit()
    db.refresh(skill)
    return career_skill_payload(skill)


@app.put("/api/alumni/career-growth/skills/{skill_id}")
def update_career_skill(
    skill_id: int,
    data: AlumniCareerSkillPlanIn,
    user: User = Depends(authenticated_user),
    db: Session = Depends(get_db),
):
    current_alumni_user(user, db)
    skill = db.scalar(select(AlumniCareerSkillPlan).where(
        AlumniCareerSkillPlan.id == skill_id,
        AlumniCareerSkillPlan.user_id == user.id,
    ).with_for_update())
    if not skill:
        raise HTTPException(404, "Skill plan not found")
    duplicate = db.scalar(select(AlumniCareerSkillPlan.id).where(
        AlumniCareerSkillPlan.user_id == user.id,
        func.lower(AlumniCareerSkillPlan.skill_name) == data.skill_name.casefold(),
        AlumniCareerSkillPlan.id != skill.id,
    ))
    if duplicate is not None:
        raise HTTPException(409, "This skill already exists in your learning plan")
    was_completed = skill.status == "Completed"
    for key, value in data.model_dump().items():
        setattr(skill, key, value)
    skill.completed_at = skill.completed_at or datetime.now() if data.status == "Completed" else None
    skill.updated_at = datetime.now()
    if data.status == "Completed" and not was_completed:
        career_notification(
            db, user.id, "Learning milestone achieved",
            f"You marked {data.skill_name} as completed. Congratulations on your progress!",
        )
    db.commit()
    db.refresh(skill)
    return career_skill_payload(skill)


@app.delete("/api/alumni/career-growth/skills/{skill_id}")
def delete_career_skill(
    skill_id: int,
    user: User = Depends(authenticated_user),
    db: Session = Depends(get_db),
):
    current_alumni_user(user, db)
    skill = db.scalar(select(AlumniCareerSkillPlan).where(
        AlumniCareerSkillPlan.id == skill_id,
        AlumniCareerSkillPlan.user_id == user.id,
    ))
    if not skill:
        raise HTTPException(404, "Skill plan not found")
    db.delete(skill)
    db.commit()
    return {"message": "Skill plan deleted"}


@app.post("/api/alumni/career-growth/skills/{skill_id}/certificate")
async def upload_career_certificate(
    skill_id: int,
    file: UploadFile = File(...),
    user: User = Depends(authenticated_user),
    db: Session = Depends(get_db),
):
    current_alumni_user(user, db)
    skill = db.scalar(select(AlumniCareerSkillPlan).where(
        AlumniCareerSkillPlan.id == skill_id,
        AlumniCareerSkillPlan.user_id == user.id,
    ).with_for_update())
    if not skill:
        raise HTTPException(404, "Skill plan not found")
    content = await file.read(5 * 1024 * 1024 + 1)
    canonical_mime, safe_name = validate_upload_bytes(
        filename=file.filename or "certificate.pdf",
        content=content,
        allowed_extensions={".pdf", ".png", ".jpg", ".jpeg"},
        max_bytes=5 * 1024 * 1024,
        declared_content_type=file.content_type,
    )
    skill.certificate_data = content
    skill.certificate_content_type = canonical_mime
    skill.certificate_filename = safe_name
    skill.updated_at = datetime.now()
    db.commit()
    return career_skill_payload(skill)


@app.get("/api/alumni/career-growth/skills/{skill_id}/certificate")
def download_career_certificate(
    skill_id: int,
    user: User = Depends(authenticated_user),
    db: Session = Depends(get_db),
):
    current_alumni_user(user, db)
    skill = db.scalar(select(AlumniCareerSkillPlan).where(
        AlumniCareerSkillPlan.id == skill_id,
        AlumniCareerSkillPlan.user_id == user.id,
    ))
    if not skill or not skill.certificate_data:
        raise HTTPException(404, "Certificate not found")
    filename = sanitize_filename(skill.certificate_filename, fallback="certificate.pdf")
    return Response(
        content=skill.certificate_data,
        media_type=skill.certificate_content_type or "application/octet-stream",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )


@app.get("/api/alumni/career-guidance")
def list_career_guidance_requests(
    user: User = Depends(authenticated_user),
    db: Session = Depends(get_db),
):
    if user.role == "alumni":
        current_alumni_user(user, db)
        statement = select(CareerGuidanceRequest).where(CareerGuidanceRequest.requester_id == user.id)
    elif user.role in {"admin", "core"}:
        statement = select(CareerGuidanceRequest)
    else:
        raise HTTPException(403, "Alumni career guidance access is required")
    requests = db.scalars(statement.order_by(CareerGuidanceRequest.created_at.desc()).limit(200)).all()
    return [career_guidance_payload(item, db) for item in requests]


@app.post("/api/alumni/career-guidance", status_code=201)
def create_career_guidance_request(
    data: CareerGuidanceRequestIn,
    user: User = Depends(authenticated_user),
    db: Session = Depends(get_db),
):
    current_alumni_user(user, db)
    active = db.scalar(select(CareerGuidanceRequest.id).where(
        CareerGuidanceRequest.requester_id == user.id,
        CareerGuidanceRequest.status.in_(["Pending", "Under Review", "Mentor Assigned", "In Progress"]),
    ))
    if active is not None:
        raise HTTPException(409, "Complete or close your current guidance request before creating another")
    request_item = CareerGuidanceRequest(requester_id=user.id, **data.model_dump())
    db.add(request_item)
    db.flush()
    db.add(CareerGuidanceHistory(
        request_id=request_item.id,
        performed_by=user.id,
        action="Submitted",
        status=request_item.status,
    ))
    career_notification(
        db, user.id, "Career guidance request submitted",
        "Your request is saved. The Admin or Core Team will review it.",
    )
    db.commit()
    db.refresh(request_item)
    return career_guidance_payload(request_item, db)


@app.get("/api/alumni/career-guidance/{request_id}")
def get_career_guidance_request(
    request_id: int,
    user: User = Depends(authenticated_user),
    db: Session = Depends(get_db),
):
    request_item = db.get(CareerGuidanceRequest, request_id)
    if not request_item or not career_guidance_access_allowed(request_item, user):
        raise HTTPException(404, "Career guidance request not found")
    return career_guidance_payload(request_item, db)


@app.post("/api/admin/career-guidance/{request_id}/assign")
def assign_career_mentor(
    request_id: int,
    data: CareerGuidanceAssignmentIn,
    user: User = Depends(authenticated_user),
    db: Session = Depends(get_db),
):
    if user.role not in {"admin", "core"}:
        raise HTTPException(403, "Administrator or Core Team access is required")
    request_item = db.scalar(select(CareerGuidanceRequest).where(
        CareerGuidanceRequest.id == request_id,
    ).with_for_update())
    if not request_item:
        raise HTTPException(404, "Career guidance request not found")
    if request_item.status in {"Completed", "Rejected"}:
        raise HTTPException(409, "Closed guidance requests cannot be assigned")
    mentor = db.get(User, data.mentor_user_id)
    if not mentor or not mentor.active or mentor.role not in {"alumni", "core"}:
        raise HTTPException(404, "Choose an active Alumni or Core Team mentor")
    if mentor.id == request_item.requester_id:
        raise HTTPException(400, "A requester cannot mentor their own guidance request")
    request_item.mentor_user_id = mentor.id
    request_item.status = "Mentor Assigned"
    request_item.updated_at = datetime.now()
    db.add(CareerMentorAssignment(
        request_id=request_item.id,
        mentor_user_id=mentor.id,
        assigned_by=user.id,
        assignment_note=data.note,
    ))
    db.add(CareerGuidanceHistory(
        request_id=request_item.id,
        performed_by=user.id,
        action="Mentor assigned",
        status=request_item.status,
        note=data.note or None,
    ))
    career_notification(
        db, request_item.requester_id, "A career mentor has been assigned",
        f"{mentor.display_name} has been assigned to your {request_item.guidance_type.lower()} request.",
    )
    career_notification(
        db, mentor.id, "New career guidance assignment",
        f"You have been assigned to a {request_item.guidance_type.lower()} request.",
        "Career Growth Management" if mentor.role == "core" else "Alumni Connect",
    )
    db.commit()
    db.refresh(request_item)
    return career_guidance_payload(request_item, db)


@app.patch("/api/admin/career-guidance/{request_id}/status")
def update_career_guidance_status(
    request_id: int,
    data: CareerGuidanceStatusIn,
    user: User = Depends(authenticated_user),
    db: Session = Depends(get_db),
):
    request_item = db.scalar(select(CareerGuidanceRequest).where(
        CareerGuidanceRequest.id == request_id,
    ).with_for_update())
    if not request_item:
        raise HTTPException(404, "Career guidance request not found")
    is_manager = user.role in {"admin", "core"}
    if not is_manager and not (
        user.role == "alumni"
        and request_item.mentor_user_id == user.id
        and data.status in {"In Progress", "Completed"}
    ):
        raise HTTPException(403, "Only the assigned mentor or an administrator can update this request")
    if request_item.status in {"Completed", "Rejected"}:
        raise HTTPException(409, "This guidance request is already closed")
    old_status = request_item.status
    request_item.status = data.status
    request_item.meeting_notes = data.meeting_notes
    request_item.updated_at = datetime.now()
    db.add(CareerGuidanceHistory(
        request_id=request_item.id,
        performed_by=user.id,
        action="Status updated",
        status=request_item.status,
        note=data.note or None,
    ))
    career_notification(
        db, request_item.requester_id, f"Career guidance {data.status.lower()}",
        f"Your career guidance request status changed from {old_status} to {data.status}.",
    )
    db.commit()
    db.refresh(request_item)
    return career_guidance_payload(request_item, db)


@app.get("/api/admin/career-guidance/mentors")
def list_career_mentors(
    search: str = Query(default="", max_length=120),
    user: User = Depends(authenticated_user),
    db: Session = Depends(get_db),
):
    if user.role not in {"admin", "core"}:
        raise HTTPException(403, "Administrator or Core Team access is required")
    statement = select(User).where(User.active.is_(True), User.role.in_(["alumni", "core"]))
    if search.strip():
        term = f"%{search.strip()}%"
        statement = statement.where(or_(User.display_name.ilike(term), User.email.ilike(term)))
    mentors = db.scalars(statement.order_by(User.display_name).limit(200)).all()
    return [{
        "id": mentor.id,
        "name": mentor.display_name,
        "role": mentor.role,
    } for mentor in mentors]


@app.get("/api/career-growth/opportunities")
def list_career_opportunities(
    search: str = Query(default="", max_length=120),
    opportunity_type: str = Query(default="", max_length=50),
    location: str = Query(default="", max_length=120),
    work_mode: str = Query(default="", max_length=30),
    skill: str = Query(default="", max_length=80),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=12, ge=1, le=50),
    user: User = Depends(authenticated_user),
    db: Session = Depends(get_db),
):
    if user.role not in {"alumni", "admin", "core"}:
        raise HTTPException(403, "Alumni career opportunities are available to Alumni and authorized staff")
    statement = select(CareerOpportunity).where(CareerOpportunity.status == "Published")
    if opportunity_type:
        if opportunity_type not in CAREER_OPPORTUNITY_TYPES:
            raise HTTPException(400, "Invalid opportunity type")
        statement = statement.where(CareerOpportunity.opportunity_type == opportunity_type)
    if location.strip():
        statement = statement.where(CareerOpportunity.location.ilike(f"%{location.strip()}%"))
    if work_mode:
        statement = statement.where(CareerOpportunity.work_mode == work_mode)
    if search.strip():
        term = f"%{search.strip()}%"
        statement = statement.where(or_(
            CareerOpportunity.title.ilike(term),
            CareerOpportunity.company_organization.ilike(term),
            CareerOpportunity.description.ilike(term),
            CareerOpportunity.location.ilike(term),
        ))
    statement = statement.where(or_(
        CareerOpportunity.application_deadline.is_(None),
        CareerOpportunity.application_deadline >= date.today(),
    ))
    opportunities = db.scalars(
        statement.order_by(CareerOpportunity.published_at.desc(), CareerOpportunity.created_at.desc())
        .limit(500)
    ).all()
    if skill.strip():
        skill_term = skill.strip().casefold()
        opportunities = [
            item for item in opportunities
            if any(skill_term in value.casefold() for value in (item.required_skills or []))
        ]
    total = len(opportunities)
    start = (page - 1) * page_size
    items = opportunities[start:start + page_size]
    return {
        "items": [career_opportunity_payload(item, user.id, db) for item in items],
        "page": page,
        "page_size": page_size,
        "total": total,
        "pages": (total + page_size - 1) // page_size,
    }


@app.post("/api/career-growth/opportunities", status_code=201)
def create_career_opportunity(
    data: CareerOpportunityIn,
    user: User = Depends(authenticated_user),
    db: Session = Depends(get_db),
):
    if user.role not in {"alumni", "admin", "core"}:
        raise HTTPException(403, "Only Alumni or authorized staff can submit opportunities")
    status = data.status if user.role in {"admin", "core"} else "Pending Approval"
    values = data.model_dump()
    values["status"] = status
    if user.role == "alumni":
        values["contact_information"] = ""
    opportunity = CareerOpportunity(
        created_by=user.id,
        **values,
        published_at=datetime.now() if status == "Published" else None,
    )
    db.add(opportunity)
    db.flush()
    if user.role == "alumni":
        for manager in db.scalars(select(User).where(
            User.active.is_(True), User.role.in_(["admin", "core"]),
        )).all():
            career_notification(
                db, manager.id, "Career opportunity awaiting approval",
                f"{data.title} was submitted for review.",
                "Career Growth Management",
            )
    elif status == "Published":
        for profile in db.scalars(select(AlumniCareerDevelopment)).all():
            if profile.user_id != user.id and career_opportunity_matches(opportunity, profile):
                career_notification(
                    db, profile.user_id, f"New opportunity: {opportunity.title}",
                    f"A published opportunity may match your career profile.",
                )
    db.commit()
    db.refresh(opportunity)
    return career_opportunity_payload(opportunity, user.id, db)


@app.put("/api/career-growth/opportunities/{opportunity_id}")
def update_career_opportunity(
    opportunity_id: int,
    data: CareerOpportunityIn,
    user: User = Depends(authenticated_user),
    db: Session = Depends(get_db),
):
    opportunity = db.scalar(select(CareerOpportunity).where(
        CareerOpportunity.id == opportunity_id,
    ).with_for_update())
    if not opportunity or not career_opportunity_access_allowed(opportunity, user):
        raise HTTPException(404, "Career opportunity not found")
    if opportunity.created_by != user.id and user.role not in {"admin", "core"}:
        raise HTTPException(403, "Only the opportunity owner or authorized staff can edit it")
    if user.role == "alumni" and opportunity.status == "Published":
        raise HTTPException(403, "Published opportunities can only be edited by authorized staff")
    values = data.model_dump()
    if user.role == "alumni":
        values["status"] = "Pending Approval"
        values["contact_information"] = ""
    for key, value in values.items():
        setattr(opportunity, key, value)
    if opportunity.status != "Published":
        opportunity.published_at = None
    elif not opportunity.published_at:
        opportunity.published_at = datetime.now()
    opportunity.updated_at = datetime.now()
    db.commit()
    db.refresh(opportunity)
    return career_opportunity_payload(opportunity, user.id, db)


@app.patch("/api/admin/career-growth/opportunities/{opportunity_id}/status")
def moderate_career_opportunity(
    opportunity_id: int,
    data: CareerOpportunityStatusIn,
    user: User = Depends(authenticated_user),
    db: Session = Depends(get_db),
):
    if user.role not in {"admin", "core"}:
        raise HTTPException(403, "Administrator or Core Team access is required")
    opportunity = db.scalar(select(CareerOpportunity).where(
        CareerOpportunity.id == opportunity_id,
    ).with_for_update())
    if not opportunity:
        raise HTTPException(404, "Career opportunity not found")
    opportunity.status = data.status
    opportunity.published_at = datetime.now() if data.status == "Published" else None
    opportunity.updated_at = datetime.now()
    owner = db.get(User, opportunity.created_by)
    if owner:
        career_notification(
            db, owner.id, f"Opportunity {data.status.lower()}",
            data.note or f"Your opportunity “{opportunity.title}” is now {data.status.lower()}.",
            "Career Growth Management" if owner.role in {"admin", "core"} else "Alumni Connect",
        )
    if data.status == "Published":
        for profile in db.scalars(select(AlumniCareerDevelopment)).all():
            if profile.user_id != opportunity.created_by and career_opportunity_matches(opportunity, profile):
                career_notification(
                    db, profile.user_id, f"New opportunity: {opportunity.title}",
                    "A published opportunity may match your career profile.",
                )
    db.commit()
    db.refresh(opportunity)
    return career_opportunity_payload(opportunity, user.id, db)


@app.post("/api/career-growth/opportunities/{opportunity_id}/save", status_code=201)
def save_career_opportunity(
    opportunity_id: int,
    user: User = Depends(authenticated_user),
    db: Session = Depends(get_db),
):
    if user.role != "alumni":
        raise HTTPException(403, "Only Alumni can save career opportunities")
    current_alumni_user(user, db)
    opportunity = db.get(CareerOpportunity, opportunity_id)
    if not opportunity or opportunity.status != "Published":
        raise HTTPException(404, "Published career opportunity not found")
    saved = db.scalar(select(CareerSavedOpportunity).where(
        CareerSavedOpportunity.user_id == user.id,
        CareerSavedOpportunity.opportunity_id == opportunity.id,
    ))
    if saved is None:
        saved = CareerSavedOpportunity(user_id=user.id, opportunity_id=opportunity.id)
        db.add(saved)
        db.commit()
    return {"saved": True, "opportunity_id": opportunity.id}


@app.delete("/api/career-growth/opportunities/{opportunity_id}/save")
def unsave_career_opportunity(
    opportunity_id: int,
    user: User = Depends(authenticated_user),
    db: Session = Depends(get_db),
):
    if user.role != "alumni":
        raise HTTPException(403, "Only Alumni can save career opportunities")
    saved = db.scalar(select(CareerSavedOpportunity).where(
        CareerSavedOpportunity.user_id == user.id,
        CareerSavedOpportunity.opportunity_id == opportunity_id,
    ))
    if saved:
        db.delete(saved)
        db.commit()
    return {"saved": False, "opportunity_id": opportunity_id}


@app.get("/api/alumni/career-growth/saved")
def list_saved_career_opportunities(
    user: User = Depends(authenticated_user),
    db: Session = Depends(get_db),
):
    if user.role != "alumni":
        raise HTTPException(403, "Only Alumni can view saved opportunities")
    records = db.scalars(
        select(CareerSavedOpportunity).where(CareerSavedOpportunity.user_id == user.id)
        .order_by(CareerSavedOpportunity.saved_at.desc())
    ).all()
    results = []
    for record in records:
        opportunity = db.get(CareerOpportunity, record.opportunity_id)
        if (
            opportunity
            and opportunity.status == "Published"
            and (opportunity.application_deadline is None or opportunity.application_deadline >= date.today())
        ):
            results.append(career_opportunity_payload(opportunity, user.id, db))
    return results


@app.post("/api/career-growth/opportunities/{opportunity_id}/application")
def upsert_career_application(
    opportunity_id: int,
    data: CareerOpportunityApplicationIn,
    user: User = Depends(authenticated_user),
    db: Session = Depends(get_db),
):
    if user.role != "alumni":
        raise HTTPException(403, "Only Alumni can track career applications")
    current_alumni_user(user, db)
    opportunity = db.get(CareerOpportunity, opportunity_id)
    if not opportunity or opportunity.status != "Published":
        raise HTTPException(404, "Published career opportunity not found")
    if data.status == "Applied" and opportunity.application_deadline and opportunity.application_deadline < date.today():
        raise HTTPException(409, "The application deadline has passed")
    application = db.scalar(select(CareerOpportunityApplication).where(
        CareerOpportunityApplication.user_id == user.id,
        CareerOpportunityApplication.opportunity_id == opportunity.id,
    ).with_for_update())
    if application is None:
        application = CareerOpportunityApplication(
            user_id=user.id,
            opportunity_id=opportunity.id,
            status=data.status,
            notes=data.notes,
        )
        db.add(application)
    else:
        application.status = data.status
        application.notes = data.notes
        application.updated_at = datetime.now()
    db.commit()
    db.refresh(application)
    return {
        "id": application.id,
        "opportunity_id": opportunity.id,
        "status": application.status,
        "notes": application.notes or "",
        "updated_at": application.updated_at,
    }


@app.get("/api/alumni/career-growth/applications")
def list_my_career_applications(
    user: User = Depends(authenticated_user),
    db: Session = Depends(get_db),
):
    if user.role != "alumni":
        raise HTTPException(403, "Only Alumni can view career applications")
    records = db.scalars(
        select(CareerOpportunityApplication).where(CareerOpportunityApplication.user_id == user.id)
        .order_by(CareerOpportunityApplication.updated_at.desc())
    ).all()
    return [{
        "id": item.id,
        "opportunity": career_opportunity_payload(db.get(CareerOpportunity, item.opportunity_id), user.id, db),
        "status": item.status,
        "notes": item.notes or "",
        "updated_at": item.updated_at,
    } for item in records if db.get(CareerOpportunity, item.opportunity_id)]


@app.post("/api/career-growth/opportunities/{opportunity_id}/reports", status_code=201)
def report_career_opportunity(
    opportunity_id: int,
    data: CareerOpportunityReportIn,
    user: User = Depends(authenticated_user),
    db: Session = Depends(get_db),
):
    if user.role != "alumni":
        raise HTTPException(403, "Only Alumni can report career opportunities")
    opportunity = db.get(CareerOpportunity, opportunity_id)
    if not opportunity or opportunity.status != "Published":
        raise HTTPException(404, "Published career opportunity not found")
    duplicate = db.scalar(select(CareerOpportunityReport.id).where(
        CareerOpportunityReport.opportunity_id == opportunity.id,
        CareerOpportunityReport.reported_by == user.id,
        CareerOpportunityReport.status == "Pending",
    ))
    if duplicate:
        raise HTTPException(409, "You already have a pending report for this opportunity")
    report = CareerOpportunityReport(
        opportunity_id=opportunity.id,
        reported_by=user.id,
        reason=data.reason,
        details=data.details,
    )
    db.add(report)
    db.flush()
    for manager in db.scalars(select(User).where(
        User.active.is_(True), User.role.in_(["admin", "core"]),
    )).all():
        career_notification(
            db, manager.id, "Career opportunity reported",
            f"{opportunity.title} was reported for review.",
            "Career Growth Management",
        )
    db.commit()
    return {"id": report.id, "status": report.status, "message": "Report submitted for review"}


@app.get("/api/alumni/career-growth/announcements")
def list_career_announcements(
    user: User = Depends(authenticated_user),
    db: Session = Depends(get_db),
):
    if user.role != "alumni":
        raise HTTPException(403, "Alumni career announcements are available to Alumni")
    current_alumni_user(user, db)
    announcements = db.scalars(
        select(CareerAnnouncement).order_by(CareerAnnouncement.created_at.desc()).limit(100)
    ).all()
    return [{
        "id": item.id,
        "title": item.title,
        "message": item.message,
        "link": item.link or "",
        "created_at": item.created_at,
    } for item in announcements]


@app.post("/api/admin/career-growth/announcements", status_code=201)
def create_career_announcement(
    data: CareerAnnouncementIn,
    user: User = Depends(authenticated_user),
    db: Session = Depends(get_db),
):
    if user.role not in {"admin", "core"}:
        raise HTTPException(403, "Administrator or Core Team access is required")
    announcement = CareerAnnouncement(
        created_by=user.id,
        title=data.title,
        message=data.message,
        link=data.link or None,
    )
    db.add(announcement)
    db.flush()
    recipients = db.scalars(select(User).where(User.active.is_(True), User.role == "alumni")).all()
    for recipient in recipients:
        career_notification(
            db, recipient.id, data.title, data.message,
            "Alumni Connect",
        )
    db.commit()
    db.refresh(announcement)
    return {
        "id": announcement.id,
        "title": announcement.title,
        "message": announcement.message,
        "link": announcement.link or "",
        "created_at": announcement.created_at,
    }


@app.get("/api/admin/career-growth")
def get_career_growth_management(
    search: str = Query(default="", max_length=120),
    domain: str = Query(default="", max_length=100),
    goal: str = Query(default="", max_length=120),
    location: str = Query(default="", max_length=120),
    skill: str = Query(default="", max_length=100),
    career_status: str = Query(default="", max_length=100),
    user: User = Depends(authenticated_user),
    db: Session = Depends(get_db),
):
    if user.role not in {"admin", "core"}:
        raise HTTPException(403, "Administrator or Core Team access is required")
    profiles = db.scalars(
        select(AlumniCareerDevelopment).order_by(AlumniCareerDevelopment.updated_at.desc()).limit(1000)
    ).all()
    query = search.strip().casefold()
    domain_query = domain.strip().casefold()
    location_query = location.strip().casefold()
    skill_query = skill.strip().casefold()
    status_query = career_status.strip().casefold()
    goal_query = goal.strip()
    profile_results = []
    for profile in profiles:
        if user.role == "core" and profile.profile_visibility == "Private Profile":
            continue
        alumni = db.get(Alumni, profile.alumni_id)
        if not alumni:
            continue
        searchable = (
            f"{alumni.full_name} {alumni.batch or ''} {alumni.department or ''} "
            f"{profile.current_domain or ''} {profile.target_domain or ''} "
            f"{profile.current_company_institution or ''} {profile.current_designation or ''}"
        ).casefold()
        if query and query not in searchable:
            continue
        if domain_query and domain_query not in (
            f"{profile.current_domain or ''} {profile.target_domain or ''}".casefold()
        ):
            continue
        if goal_query and goal_query not in (profile.career_goals or []):
            continue
        if location_query and location_query not in (profile.preferred_work_location or "").casefold():
            continue
        profile_skills = (profile.skills_to_improve or []) + (profile.technologies_to_learn or [])
        if skill_query and not any(skill_query in item.casefold() for item in profile_skills):
            continue
        if status_query and status_query not in (profile.current_career_status or "").casefold():
            continue
        include_private = (
            user.role == "admin"
            or profile.profile_visibility == "Admin and Core Team Only"
        )
        completion = career_profile_completion(profile)
        profile_results.append({
            "alumni_id": alumni.id,
            "full_name": alumni.full_name,
            "batch": alumni.batch or "",
            "department": alumni.department or "",
            "career_status": profile.current_career_status or "",
            "current_company_institution": profile.current_company_institution or "",
            "career_profile": career_development_payload(profile, include_private=include_private),
            "profile_completion_percentage": completion["percentage"],
            "readiness_status": completion["readiness_status"],
        })
    requests = db.scalars(
        select(CareerGuidanceRequest).order_by(CareerGuidanceRequest.created_at.desc()).limit(300)
    ).all()
    opportunities = db.scalars(
        select(CareerOpportunity).order_by(CareerOpportunity.created_at.desc()).limit(300)
    ).all()
    reports = db.scalars(
        select(CareerOpportunityReport).order_by(CareerOpportunityReport.created_at.desc()).limit(300)
    ).all()
    return {
        "stats": {
            "career_profiles": len(profile_results),
            "seeking_guidance": sum(
                bool(profile.career_goals and "Seeking Career Guidance" in profile.career_goals)
                for profile in profiles
                if user.role == "admin" or profile.profile_visibility != "Private Profile"
            ),
            "open_guidance_requests": sum(item.status not in {"Completed", "Rejected"} for item in requests),
            "pending_opportunities": sum(item.status == "Pending Approval" for item in opportunities),
            "published_opportunities": sum(item.status == "Published" for item in opportunities),
            "pending_reports": sum(item.status == "Pending" for item in reports),
        },
        "profiles": profile_results[:500],
        "guidance_requests": [career_guidance_payload(item, db) for item in requests],
        "opportunities": [career_opportunity_payload(item, user.id, db) for item in opportunities],
        "reports": [{
            "id": item.id,
            "opportunity_id": item.opportunity_id,
            "opportunity_title": (
                db.get(CareerOpportunity, item.opportunity_id).title
                if db.get(CareerOpportunity, item.opportunity_id) else ""
            ),
            "reported_by": item.reported_by,
            "reporter_name": (
                db.get(User, item.reported_by).display_name if db.get(User, item.reported_by) else ""
            ),
            "reason": item.reason,
            "details": item.details or "",
            "status": item.status,
            "resolution_note": item.resolution_note or "",
            "created_at": item.created_at,
        } for item in reports],
    }


@app.patch("/api/admin/career-growth/reports/{report_id}")
def resolve_career_opportunity_report(
    report_id: int,
    data: CareerOpportunityReportResolutionIn,
    user: User = Depends(authenticated_user),
    db: Session = Depends(get_db),
):
    if user.role not in {"admin", "core"}:
        raise HTTPException(403, "Administrator or Core Team access is required")
    report = db.scalar(select(CareerOpportunityReport).where(
        CareerOpportunityReport.id == report_id,
    ).with_for_update())
    if not report:
        raise HTTPException(404, "Career opportunity report not found")
    report.status = data.status
    report.resolution_note = data.note or None
    report.resolved_by = user.id
    report.resolved_at = datetime.now()
    opportunity = db.get(CareerOpportunity, report.opportunity_id)
    reporter = db.get(User, report.reported_by)
    if reporter and opportunity:
        career_notification(
            db, reporter.id, "Career opportunity report reviewed",
            f"Your report about {opportunity.title} was {data.status.lower()}.",
        )
    db.commit()
    return {"id": report.id, "status": report.status, "resolution_note": report.resolution_note or ""}


# Alumni Connect community features backed by MySQL tables.
# Alumni Connect community features backed by MySQL tables.
@app.get("/api/alumni/community/posts")
def list_alumni_posts(
    user: User = Depends(authenticated_user),
    db: Session = Depends(get_db),
    page: int = 1,
    page_size: int = 20,
    category: str = "",
    achievement: bool = False,
):
    if user.role not in {"admin", "core", "alumni"}:
        raise HTTPException(403, "Alumni access is required")
    if page < 1:
        raise HTTPException(422, "Page must be at least 1")
    if page_size < 1 or page_size > 50:
        raise HTTPException(422, "Page size must be between 1 and 50")
    statement = select(AlumniCommunityPost).where(
        AlumniCommunityPost.moderation_status != "Removed",
        AlumniCommunityPost.moderation_status != "Hidden",
        or_(AlumniCommunityPost.visibility == "Alumni", AlumniCommunityPost.visibility == "Public", AlumniCommunityPost.user_id == user.id),
    )
    if category:
        statement = statement.where(AlumniCommunityPost.category == category)
    if achievement:
        statement = statement.where(AlumniCommunityPost.is_achievement.is_(True))
    rows = db.scalars(statement.order_by(AlumniCommunityPost.created_at.desc()).limit(500)).all()
    start = (page - 1) * page_size
    paged = rows[start:start + page_size]
    results = []
    for row in paged:
        reactions = db.scalars(select(CommunityReaction).where(CommunityReaction.post_id == row.id)).all()
        reaction_counts = {}
        my_reaction = None
        for reaction in reactions:
            reaction_counts[reaction.reaction_type] = reaction_counts.get(reaction.reaction_type, 0) + 1
            if reaction.user_id == user.id:
                my_reaction = reaction.reaction_type
        comment_count = db.scalar(select(func.count(CommunityComment.id)).where(CommunityComment.post_id == row.id)) or 0
        media = db.scalar(select(CommunityPostMedia).where(CommunityPostMedia.post_id == row.id))
        results.append({
            **{c.name: getattr(row, c.name) for c in row.__table__.columns if c.name not in {"image_url"}},
            "author_name": row.alumni_name,
            "volunteer_badges": volunteer_badges_for_user(row.user_id, db),
            "reaction_counts": reaction_counts,
            "my_reaction": my_reaction,
            "comment_count": comment_count,
            "has_media": bool(media),
            "media_url": f"/api/alumni/community/posts/{row.id}/media" if media else "",
            "can_edit": row.user_id == user.id or user.role in {"admin", "core"},
            "can_moderate": user.role in {"admin", "core"},
        })
    return {"items": results, "page": page, "page_size": page_size, "total": len(rows), "pages": (len(rows) + page_size - 1) // page_size}


@app.post("/api/alumni/community/posts", status_code=201)
def create_alumni_post(data: CommunityPostIn, user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
    if user.role != "alumni":
        raise HTTPException(403, "Alumni access is required to publish a community post")
    recent = db.scalar(select(func.count(AlumniCommunityPost.id)).where(
        AlumniCommunityPost.user_id == user.id,
        AlumniCommunityPost.created_at >= datetime.now() - timedelta(minutes=1),
    ))
    if recent and recent >= 5:
        raise HTTPException(429, "Please wait before publishing another community post")
    item = AlumniCommunityPost(user_id=user.id, alumni_name=user.display_name,
        category=data.category, title=data.title, body=data.body,
        external_link=data.external_link or None, visibility=data.visibility,
        achievement_date=data.achievement_date, is_achievement=data.is_achievement)
    db.add(item); db.commit(); db.refresh(item)
    return {c.name: getattr(item, c.name) for c in item.__table__.columns}


@app.put("/api/alumni/community/posts/{post_id}")
def update_alumni_post(post_id: int, data: CommunityPostIn, user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
    post = db.scalar(select(AlumniCommunityPost).where(AlumniCommunityPost.id == post_id).with_for_update())
    if not post or post.moderation_status == "Removed":
        raise HTTPException(404, "Community post not found")
    if post.user_id != user.id:
        raise HTTPException(403, "Only the post owner can edit this post")
    for key, value in data.model_dump().items():
        setattr(post, key, value)
    if not data.external_link:
        post.external_link = None
    post.updated_at = datetime.now()
    db.commit()
    db.refresh(post)
    return {c.name: getattr(post, c.name) for c in post.__table__.columns}


@app.delete("/api/alumni/community/posts/{post_id}")
def delete_alumni_post(post_id: int, user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
    post = db.scalar(select(AlumniCommunityPost).where(AlumniCommunityPost.id == post_id).with_for_update())
    if not post:
        raise HTTPException(404, "Community post not found")
    if post.user_id != user.id and user.role not in {"admin", "core"}:
        raise HTTPException(403, "Only the post owner or authorized moderator can delete this post")
    db.delete(post)
    db.commit()
    return {"message": "Community post deleted"}


@app.post("/api/alumni/community/posts/{post_id}/media")
async def upload_alumni_post_media(post_id: int, file: UploadFile = File(...), user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
    post = db.get(AlumniCommunityPost, post_id)
    if not post or post.user_id != user.id:
        raise HTTPException(404, "Community post not found")
    content = await file.read(5 * 1024 * 1024 + 1)
    canonical_mime, safe_name = validate_upload_bytes(
        filename=file.filename or "community-image.png",
        content=content,
        allowed_extensions={".png", ".jpg", ".jpeg", ".webp"},
        max_bytes=5 * 1024 * 1024,
        declared_content_type=file.content_type,
    )
    media = db.scalar(select(CommunityPostMedia).where(CommunityPostMedia.post_id == post_id))
    if media:
        media.file_name = safe_name
        media.content_type = canonical_mime
        media.file_data = content
    else:
        db.add(CommunityPostMedia(post_id=post_id, file_name=safe_name, content_type=canonical_mime, file_data=content))
    db.commit()
    return {"media_url": f"/api/alumni/community/posts/{post_id}/media"}


@app.get("/api/alumni/community/posts/{post_id}/media")
def get_alumni_post_media(post_id: int, user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
    post = db.get(AlumniCommunityPost, post_id)
    media = db.scalar(select(CommunityPostMedia).where(CommunityPostMedia.post_id == post_id))
    if not post or not media or post.moderation_status == "Removed":
        raise HTTPException(404, "Community post media not found")
    if post.visibility == "Private" and post.user_id != user.id and user.role not in {"admin", "core"}:
        raise HTTPException(404, "Community post media not found")
    safe_name = sanitize_filename(media.file_name, fallback="community-image")
    return Response(
        content=media.file_data,
        media_type=media.content_type,
        headers={
            "Content-Disposition": f'inline; filename="{safe_name}"',
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )


@app.post("/api/alumni/community/posts/{post_id}/reactions")
def set_alumni_post_reaction(post_id: int, data: CommunityReactionIn, user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
    if user.role not in {"alumni", "admin", "core"}:
        raise HTTPException(403, "Community reaction access is required")
    post = db.get(AlumniCommunityPost, post_id)
    if not post or post.moderation_status == "Removed":
        raise HTTPException(404, "Community post not found")
    existing = db.scalars(select(CommunityReaction).where(
        CommunityReaction.post_id == post_id,
        CommunityReaction.user_id == user.id,
    )).all()
    for reaction in existing:
        if reaction.reaction_type == data.reaction_type:
            db.delete(reaction)
            db.commit()
            return {"reacted": False, "reaction_type": data.reaction_type}
        db.delete(reaction)
    db.add(CommunityReaction(post_id=post_id, user_id=user.id, reaction_type=data.reaction_type))
    if post.user_id and post.user_id != user.id:
        pref = db.scalar(select(CommunityNotificationPreference).where(CommunityNotificationPreference.user_id == post.user_id))
        if pref is None or pref.reactions:
            db.add(InAppNotification(
                user_id=post.user_id,
                title="New reaction on your post",
                message=f"{user.display_name} reacted to “{post.title or post.category}”.",
                notification_type="community_reaction",
                link="Alumni Connect",
            ))
    db.commit()
    return {"reacted": True, "reaction_type": data.reaction_type}


@app.get("/api/alumni/community/posts/{post_id}/comments")
def list_alumni_post_comments(post_id: int, page: int = Query(default=1, ge=1), page_size: int = Query(default=20, ge=1, le=50), user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
    post = db.get(AlumniCommunityPost, post_id)
    if not post:
        raise HTTPException(404, "Community post not found")
    rows = db.scalars(select(CommunityComment).where(
        CommunityComment.post_id == post_id,
    ).order_by(CommunityComment.created_at.asc()).limit(500)).all()
    start = (page - 1) * page_size
    paged = rows[start:start + page_size]
    results = []
    for row in paged:
        author = db.get(User, row.user_id)
        results.append({
            "id": row.id,
            "post_id": row.post_id,
            "parent_id": row.parent_id,
            "body": row.body,
            "author_name": author.display_name if author else "Alumni",
            "created_at": row.created_at,
            "updated_at": row.updated_at,
            "can_edit": row.user_id == user.id,
        })
    return {"items": results, "page": page, "page_size": page_size, "total": len(rows), "pages": (len(rows) + page_size - 1) // page_size}


@app.post("/api/alumni/community/posts/{post_id}/comments", status_code=201)
def create_alumni_post_comment(post_id: int, data: CommunityCommentIn, user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
    if user.role not in {"alumni", "admin", "core"}:
        raise HTTPException(403, "Community comment access is required")
    post = db.get(AlumniCommunityPost, post_id)
    if not post or post.moderation_status == "Removed":
        raise HTTPException(404, "Community post not found")
    if data.parent_id:
        parent = db.scalar(select(CommunityComment).where(
            CommunityComment.id == data.parent_id,
            CommunityComment.post_id == post_id,
        ))
        if not parent:
            raise HTTPException(404, "Parent comment not found")
    recent = db.scalar(select(func.count(CommunityComment.id)).where(
        CommunityComment.user_id == user.id,
        CommunityComment.created_at >= datetime.now() - timedelta(minutes=1),
    ))
    if recent and recent >= 12:
        raise HTTPException(429, "Comment too quickly. Please wait before replying again.")
    item = CommunityComment(post_id=post_id, user_id=user.id, parent_id=data.parent_id, body=data.body)
    db.add(item)
    if post.user_id and post.user_id != user.id:
        pref = db.scalar(select(CommunityNotificationPreference).where(CommunityNotificationPreference.user_id == post.user_id))
        if pref is None or pref.comments:
            db.add(InAppNotification(
                user_id=post.user_id,
                title="New comment on your post",
                message=f"{user.display_name} {'replied to a comment' if data.parent_id else 'commented'} on “{post.title or post.category}”.",
                notification_type="community_comment",
                link="Alumni Connect",
            ))
    db.commit()
    db.refresh(item)
    return {"id": item.id, "post_id": item.post_id, "parent_id": item.parent_id, "body": item.body, "created_at": item.created_at}


@app.put("/api/alumni/community/comments/{comment_id}")
def update_alumni_comment(comment_id: int, data: CommunityCommentIn, user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
    comment = db.scalar(select(CommunityComment).where(CommunityComment.id == comment_id).with_for_update())
    if not comment:
        raise HTTPException(404, "Comment not found")
    if comment.user_id != user.id:
        raise HTTPException(403, "Only the comment owner can edit this comment")
    comment.body = data.body
    comment.updated_at = datetime.now()
    db.commit()
    db.refresh(comment)
    return {"id": comment.id, "body": comment.body, "updated_at": comment.updated_at}


@app.delete("/api/alumni/community/comments/{comment_id}")
def delete_alumni_comment(comment_id: int, user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
    comment = db.scalar(select(CommunityComment).where(CommunityComment.id == comment_id).with_for_update())
    if not comment:
        raise HTTPException(404, "Comment not found")
    if comment.user_id != user.id and user.role not in {"admin", "core"}:
        raise HTTPException(403, "Only the comment owner or authorized moderator can delete this comment")
    db.delete(comment)
    db.commit()
    return {"message": "Comment deleted"}


def connection_public_profile(user: User, db: Session) -> dict:
    alumni = find_alumni_profile(user, db)
    student = db.scalar(select(Student).where(Student.user_id == user.id)) if user else None
    profile = get_professional_profile(alumni, db) if alumni else None
    return {
        "user_id": user.id,
        "name": user.display_name,
        "batch": alumni.batch or "" if alumni else "",
        "department": alumni.department or (student.department if student else "") or "" if student or alumni else "",
        "current_city": alumni.current_city or "" if alumni else "",
        "current_company": profile.current_company or "" if profile else "",
        "designation": profile.designation or "" if profile else "",
        "industry": profile.industry or "" if profile else "",
        "professional_skills": profile.professional_skills or [] if profile else [],
        "profile_visibility": alumni.profile_visibility or "Private Profile" if alumni else "Private Profile",
    }


@app.get("/api/alumni/network/directory")
def alumni_network_directory(
    search: str = Query(default="", max_length=120),
    domain: str = Query(default="", max_length=100),
    company: str = Query(default="", max_length=120),
    designation: str = Query(default="", max_length=120),
    skill: str = Query(default="", max_length=100),
    location: str = Query(default="", max_length=100),
    interest: str = Query(default="", max_length=100),
    user: User = Depends(authenticated_user),
    db: Session = Depends(get_db),
):
    if user.role != "alumni":
        raise HTTPException(403, "Alumni networking access is required")
    alumni_rows = db.scalars(select(Alumni).where(Alumni.user_id.is_not(None)).order_by(Alumni.full_name)).all()
    results = []
    search_term = search.strip().casefold()
    for alumni in alumni_rows:
        if alumni.user_id == user.id:
            continue
        owner = db.get(User, alumni.user_id)
        if not owner or not owner.active:
            continue
        if alumni.profile_visibility not in {"Public to Alumni Community", "Admin and Core Team Only"}:
            continue
        professional = get_professional_profile(alumni, db)
        student = db.scalar(select(Student).where(Student.user_id == alumni.user_id))
        career = db.scalar(select(AlumniCareerDevelopment).where(AlumniCareerDevelopment.user_id == alumni.user_id))
        values = connection_public_profile(owner, db)
        searchable = (
            f"{values['name']} {values['department']} {values['current_company']} "
            f"{values['designation']} {values['industry']} {values['current_city']} "
            f"{' '.join(values['professional_skills'])}"
        ).casefold()
        if search_term and search_term not in searchable:
            continue
        if domain and domain.casefold() not in f"{values['industry']} {values['department']}".casefold():
            continue
        if company and company.casefold() not in values["current_company"].casefold():
            continue
        if designation and designation.casefold() not in values["designation"].casefold():
            continue
        if skill and skill.casefold() not in " ".join(values["professional_skills"]).casefold():
            continue
        if location and location.casefold() not in values["current_city"].casefold():
            continue
        if interest:
            interests = ((career.career_goals or []) if career else []) + ((career.skills_to_improve or []) if career else [])
            if interest.casefold() not in " ".join(interests).casefold():
                continue
        existing = db.scalar(select(AlumniConnection).where(
            or_(
                AlumniConnection.requester_id == user.id,
                AlumniConnection.recipient_id == user.id,
            ),
            or_(
                AlumniConnection.requester_id == owner.id,
                AlumniConnection.recipient_id == owner.id,
            ),
        ))
        values["connection"] = {
            "id": existing.id,
            "status": existing.status,
            "direction": "sent" if existing.requester_id == user.id else "received",
        } if existing else None
        results.append(values)
    return results


@app.post("/api/alumni/network/connections", status_code=201)
def send_alumni_connection(data: CommunityConnectionIn, user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
    if user.role != "alumni":
        raise HTTPException(403, "Alumni networking access is required")
    if data.recipient_id == user.id:
        raise HTTPException(400, "You cannot connect with yourself")
    recipient = db.get(User, data.recipient_id)
    if not recipient or recipient.role != "alumni" or not recipient.active:
        raise HTTPException(404, "Alumni account not found")
    reverse = db.scalar(select(AlumniConnection).where(
        AlumniConnection.requester_id == data.recipient_id,
        AlumniConnection.recipient_id == user.id,
    ))
    if reverse:
        if reverse.status == "Pending":
            raise HTTPException(409, "This Alumni has already sent you a connection request")
        reverse.status = "Cancelled"
    existing = db.scalar(select(AlumniConnection).where(
        AlumniConnection.requester_id == user.id,
        AlumniConnection.recipient_id == data.recipient_id,
    ))
    if existing:
        if existing.status in {"Pending", "Accepted"}:
            raise HTTPException(409, "A connection request already exists")
        existing.status = "Pending"
        existing.updated_at = datetime.now()
        db.commit()
        db.refresh(existing)
        connection = existing
    else:
        connection = AlumniConnection(requester_id=user.id, recipient_id=data.recipient_id)
        db.add(connection)
    pref = db.scalar(select(CommunityNotificationPreference).where(CommunityNotificationPreference.user_id == recipient.id))
    if pref is None or pref.connections:
        db.add(InAppNotification(
            user_id=recipient.id,
            title="New Alumni connection request",
            message=f"{user.display_name} sent you a professional connection request.",
            notification_type="community_connection",
            link="Alumni Connect",
        ))
    db.commit()
    db.refresh(connection)
    return {"id": connection.id, "status": connection.status, "recipient_id": connection.recipient_id}


@app.get("/api/alumni/network/connections")
def list_alumni_connections(user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
    if user.role != "alumni":
        raise HTTPException(403, "Alumni networking access is required")
    rows = db.scalars(select(AlumniConnection).where(
        or_(AlumniConnection.requester_id == user.id, AlumniConnection.recipient_id == user.id),
    ).order_by(AlumniConnection.updated_at.desc()).limit(500)).all()
    results = []
    for row in rows:
        other_id = row.recipient_id if row.requester_id == user.id else row.requester_id
        other = db.get(User, other_id)
        if not other:
            continue
        results.append({
            "id": row.id,
            "status": row.status,
            "direction": "sent" if row.requester_id == user.id else "received",
            "profile": connection_public_profile(other, db),
            "updated_at": row.updated_at,
        })
    return results


@app.patch("/api/alumni/network/connections/{connection_id}")
def update_alumni_connection(connection_id: int, data: CommunityConnectionStatusIn, user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
    connection = db.scalar(select(AlumniConnection).where(AlumniConnection.id == connection_id).with_for_update())
    if not connection:
        raise HTTPException(404, "Connection request not found")
    if data.status in {"Accepted", "Rejected"} and connection.recipient_id != user.id:
        raise HTTPException(403, "Only the recipient can accept or reject this request")
    if data.status == "Cancelled" and connection.requester_id != user.id:
        raise HTTPException(403, "Only the requester can cancel this request")
    connection.status = data.status
    connection.updated_at = datetime.now()
    if data.status == "Accepted":
        other_id = connection.requester_id
        other = db.get(User, other_id)
        if other:
            pref = db.scalar(select(CommunityNotificationPreference).where(CommunityNotificationPreference.user_id == other.id))
            if pref is None or pref.connections:
                db.add(InAppNotification(
                    user_id=other.id,
                    title="Alumni connection accepted",
                    message=f"{user.display_name} accepted your connection request.",
                    notification_type="community_connection",
                    link="Alumni Connect",
                ))
    db.commit()
    db.refresh(connection)
    return {"id": connection.id, "status": connection.status}


@app.delete("/api/alumni/network/connections/{connection_id}")
def remove_alumni_connection(connection_id: int, user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
    connection = db.scalar(select(AlumniConnection).where(AlumniConnection.id == connection_id).with_for_update())
    if not connection or user.id not in {connection.requester_id, connection.recipient_id}:
        raise HTTPException(404, "Connection not found")
    db.delete(connection)
    db.commit()
    return {"message": "Connection removed"}


@app.get("/api/alumni/groups")
def list_community_groups(search: str = Query(default="", max_length=100), user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
    if user.role not in {"alumni", "admin", "core"}:
        raise HTTPException(403, "Community groups access is required")
    statement = select(CommunityGroup).where(CommunityGroup.status == "Active")
    if search.strip():
        term = f"%{search.strip()}%"
        statement = statement.where(or_(CommunityGroup.name.ilike(term), CommunityGroup.description.ilike(term), CommunityGroup.interest_domain.ilike(term)))
    groups = db.scalars(statement.order_by(CommunityGroup.created_at.desc()).limit(200)).all()
    results = []
    for group in groups:
        membership = db.scalar(select(CommunityGroupMember).where(
            CommunityGroupMember.group_id == group.id,
            CommunityGroupMember.user_id == user.id,
        ))
        member_count = db.scalar(select(func.count(CommunityGroupMember.id)).where(
            CommunityGroupMember.group_id == group.id,
            CommunityGroupMember.status == "Joined",
        )) or 0
        results.append({
            "id": group.id,
            "name": group.name,
            "description": group.description,
            "interest_domain": group.interest_domain,
            "visibility": group.visibility,
            "approval_required": group.approval_required,
            "member_count": member_count,
            "membership_status": membership.status if membership else None,
            "membership_role": membership.role if membership else None,
        })
    return results


@app.post("/api/admin/community/groups", status_code=201)
def create_community_group(data: CommunityGroupIn, user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
    if user.role not in {"admin", "core"}:
        raise HTTPException(403, "Admin or Core Team access is required")
    existing = db.scalar(select(CommunityGroup.id).where(func.lower(CommunityGroup.name) == data.name.casefold()))
    if existing:
        raise HTTPException(409, "A community group with this name already exists")
    group = CommunityGroup(created_by=user.id, **data.model_dump())
    db.add(group)
    db.flush()
    db.add(CommunityGroupMember(group_id=group.id, user_id=user.id, role="Admin", status="Joined"))
    db.commit()
    db.refresh(group)
    return {"id": group.id, "name": group.name, "description": group.description, "interest_domain": group.interest_domain}


@app.post("/api/alumni/groups/{group_id}/join")
def join_community_group(group_id: int, user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
    if user.role not in {"alumni", "admin", "core"}:
        raise HTTPException(403, "Community membership access is required")
    group = db.get(CommunityGroup, group_id)
    if not group or group.status != "Active":
        raise HTTPException(404, "Community group not found")
    membership = db.scalar(select(CommunityGroupMember).where(
        CommunityGroupMember.group_id == group_id,
        CommunityGroupMember.user_id == user.id,
    ).with_for_update())
    if membership:
        if membership.status == "Joined":
            raise HTTPException(409, "You are already a member")
        membership.status = "Pending" if group.approval_required else "Joined"
        membership.role = "Member"
    else:
        membership = CommunityGroupMember(
            group_id=group_id,
            user_id=user.id,
            role="Member",
            status="Pending" if group.approval_required else "Joined",
        )
        db.add(membership)
    pref = db.scalar(select(CommunityNotificationPreference).where(CommunityNotificationPreference.user_id == user.id))
    if pref is None or pref.groups:
        db.add(InAppNotification(
            user_id=user.id,
            title="Community group membership updated",
            message=f"Your membership in {group.name} is {membership.status.lower()}.",
            notification_type="community_group",
            link="Alumni Connect",
        ))
    db.commit()
    db.refresh(membership)
    return {"group_id": group_id, "status": membership.status, "role": membership.role}


@app.delete("/api/alumni/groups/{group_id}/leave")
def leave_community_group(group_id: int, user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
    membership = db.scalar(select(CommunityGroupMember).where(
        CommunityGroupMember.group_id == group_id,
        CommunityGroupMember.user_id == user.id,
    ).with_for_update())
    if not membership:
        raise HTTPException(404, "Group membership not found")
    if membership.role == "Admin":
        raise HTTPException(409, "The group creator or Admin cannot leave through this action")
    db.delete(membership)
    db.commit()
    return {"message": "You left the community group"}


@app.get("/api/alumni/groups/{group_id}/posts")
def list_community_group_posts(group_id: int, user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
    group = db.get(CommunityGroup, group_id)
    if not group:
        raise HTTPException(404, "Community group not found")
    membership = db.scalar(select(CommunityGroupMember).where(
        CommunityGroupMember.group_id == group_id,
        CommunityGroupMember.user_id == user.id,
        CommunityGroupMember.status == "Joined",
    ))
    if group.visibility == "Private" and not membership and user.role not in {"admin", "core"}:
        raise HTTPException(404, "Community group not found")
    posts = db.scalars(select(CommunityGroupPost).where(
        CommunityGroupPost.group_id == group_id,
    ).order_by(CommunityGroupPost.created_at.desc()).limit(200)).all()
    return [{
        "id": post.id,
        "title": post.title,
        "body": post.body,
        "is_announcement": post.is_announcement,
        "author_name": db.get(User, post.user_id).display_name if db.get(User, post.user_id) else "Alumni",
        "created_at": post.created_at,
    } for post in posts]


@app.post("/api/alumni/groups/{group_id}/posts", status_code=201)
def create_community_group_post(group_id: int, data: CommunityGroupPostIn, user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
    group = db.get(CommunityGroup, group_id)
    if not group:
        raise HTTPException(404, "Community group not found")
    membership = db.scalar(select(CommunityGroupMember).where(
        CommunityGroupMember.group_id == group_id,
        CommunityGroupMember.user_id == user.id,
        CommunityGroupMember.status == "Joined",
    ))
    if not membership and user.role not in {"admin", "core"}:
        raise HTTPException(403, "Join this group before publishing")
    if data.is_announcement and not (
        user.role in {"admin", "core"} or membership.role in {"Admin", "Moderator"} if membership else False
    ):
        raise HTTPException(403, "Only group moderators or authorized staff can publish announcements")
    post = CommunityGroupPost(group_id=group_id, user_id=user.id, title=data.title, body=data.body, is_announcement=data.is_announcement)
    db.add(post)
    if data.is_announcement:
        members = db.scalars(select(CommunityGroupMember).where(
            CommunityGroupMember.group_id == group_id,
            CommunityGroupMember.status == "Joined",
        )).all()
        for member in members:
            pref = db.scalar(select(CommunityNotificationPreference).where(CommunityNotificationPreference.user_id == member.user_id))
            if member.user_id != user.id and (pref is None or pref.groups):
                db.add(InAppNotification(
                    user_id=member.user_id,
                    title=f"New announcement in {group.name}",
                    message=data.title or data.body[:180],
                    notification_type="community_group",
                    link="Alumni Connect",
                ))
    db.commit()
    db.refresh(post)
    return {"id": post.id, "title": post.title, "body": post.body, "is_announcement": post.is_announcement}


@app.get("/api/alumni/collaboration")
def list_collaboration_requests(
    category: str = Query(default="", max_length=80),
    status: str = Query(default="", max_length=20),
    search: str = Query(default="", max_length=120),
    user: User = Depends(authenticated_user),
    db: Session = Depends(get_db),
):
    if user.role not in {"alumni", "admin", "core"}:
        raise HTTPException(403, "Collaboration access is required")
    statement = select(CollaborationRequest).where(CollaborationRequest.visibility == "Public")
    if category:
        statement = statement.where(CollaborationRequest.category == category)
    if status:
        statement = statement.where(CollaborationRequest.status == status)
    if search.strip():
        term = f"%{search.strip()}%"
        statement = statement.where(or_(CollaborationRequest.title.ilike(term), CollaborationRequest.description.ilike(term)))
    requests = db.scalars(statement.order_by(CollaborationRequest.created_at.desc()).limit(300)).all()
    results = []
    for item in requests:
        owner = db.get(User, item.user_id)
        response_count = db.scalar(select(func.count(CollaborationResponse.id)).where(CollaborationResponse.request_id == item.id)) or 0
        results.append({
            "id": item.id,
            "title": item.title,
            "category": item.category,
            "description": item.description,
            "required_skills": item.required_skills or [],
            "preferred_contact_method": item.preferred_contact_method,
            "visibility": item.visibility,
            "status": item.status,
            "owner_name": owner.display_name if owner else "Alumni",
            "owner_id": item.user_id,
            "response_count": response_count,
            "created_at": item.created_at,
            "can_manage": item.user_id == user.id,
        })
    return results


@app.post("/api/alumni/collaboration", status_code=201)
def create_collaboration_request(data: CollaborationRequestIn, user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
    if user.role != "alumni":
        raise HTTPException(403, "Only Alumni can publish collaboration requests")
    item = CollaborationRequest(user_id=user.id, **data.model_dump())
    db.add(item)
    db.commit()
    db.refresh(item)
    return {"id": item.id, "title": item.title, "status": item.status, "created_at": item.created_at}


@app.patch("/api/alumni/collaboration/{request_id}/status")
def update_collaboration_status(request_id: int, data: CollaborationStatusIn, user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
    item = db.scalar(select(CollaborationRequest).where(CollaborationRequest.id == request_id).with_for_update())
    if not item:
        raise HTTPException(404, "Collaboration request not found")
    if item.user_id != user.id:
        raise HTTPException(403, "Only the request owner can update its status")
    item.status = data.status
    item.updated_at = datetime.now()
    db.commit()
    db.refresh(item)
    return {"id": item.id, "status": item.status}


@app.post("/api/alumni/collaboration/{request_id}/responses", status_code=201)
def respond_to_collaboration_request(request_id: int, data: CollaborationResponseIn, user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
    if user.role != "alumni":
        raise HTTPException(403, "Only Alumni can respond to collaboration requests")
    item = db.get(CollaborationRequest, request_id)
    if not item or item.status == "Closed":
        raise HTTPException(404, "Open collaboration request not found")
    if item.user_id == user.id:
        raise HTTPException(400, "You cannot respond to your own request")
    existing = db.scalar(select(CollaborationResponse).where(
        CollaborationResponse.request_id == request_id,
        CollaborationResponse.responder_id == user.id,
    ))
    if existing:
        raise HTTPException(409, "You have already offered support for this request")
    response = CollaborationResponse(
        request_id=request_id,
        responder_id=user.id,
        message=data.message,
        contact_method=data.contact_method,
    )
    db.add(response)
    pref = db.scalar(select(CommunityNotificationPreference).where(CommunityNotificationPreference.user_id == item.user_id))
    if pref is None or pref.collaboration:
        db.add(InAppNotification(
            user_id=item.user_id,
            title="Someone offered collaboration",
            message=f"{user.display_name} responded to “{item.title}”.",
            notification_type="community_collaboration",
            link="Alumni Connect",
        ))
    db.commit()
    db.refresh(response)
    return {"id": response.id, "request_id": request_id, "created_at": response.created_at}


@app.post("/api/alumni/community/posts/{post_id}/reports", status_code=201)
def report_community_post(post_id: int, data: CommunityReportIn, user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
    post = db.get(AlumniCommunityPost, post_id)
    if not post:
        raise HTTPException(404, "Community post not found")
    existing = db.scalar(select(CommunityReport.id).where(
        CommunityReport.post_id == post_id,
        CommunityReport.reporter_id == user.id,
        CommunityReport.reason == data.reason,
        CommunityReport.status == "Pending",
    ))
    if existing:
        raise HTTPException(409, "This post has already been reported for that reason")
    report = CommunityReport(post_id=post_id, reporter_id=user.id, reason=data.reason, details=data.details)
    db.add(report)
    db.flush()
    managers = db.scalars(select(User).where(User.active.is_(True), User.role.in_(["admin", "core"]))).all()
    for manager in managers:
        db.add(InAppNotification(
            user_id=manager.id,
            title="Community post reported",
            message=f"A post by {post.alumni_name} was reported for {data.reason.lower()}.",
            notification_type="community_moderation",
            link="Community Moderation",
        ))
    db.commit()
    return {"id": report.id, "status": report.status}


@app.get("/api/admin/community/moderation")
def community_moderation(user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
    if user.role not in {"admin", "core"}:
        raise HTTPException(403, "Community moderation access is required")
    posts = db.scalars(select(AlumniCommunityPost).order_by(AlumniCommunityPost.created_at.desc()).limit(300)).all()
    reports = db.scalars(select(CommunityReport).order_by(CommunityReport.created_at.desc()).limit(300)).all()
    groups = db.scalars(select(CommunityGroup).order_by(CommunityGroup.created_at.desc()).limit(200)).all()
    actions = db.scalars(select(CommunityModerationAction).order_by(CommunityModerationAction.created_at.desc()).limit(300)).all()
    return {
        "stats": {
            "posts": len(posts),
            "pending_reports": sum(report.status == "Pending" for report in reports),
            "hidden_posts": sum(post.moderation_status == "Hidden" for post in posts),
            "groups": len(groups),
        },
        "posts": [{
            "id": post.id,
            "title": post.title,
            "body": post.body,
            "category": post.category,
            "author_name": post.alumni_name,
            "status": post.moderation_status,
            "created_at": post.created_at,
        } for post in posts],
        "reports": [{
            "id": report.id,
            "post_id": report.post_id,
            "reason": report.reason,
            "details": report.details or "",
            "status": report.status,
            "created_at": report.created_at,
        } for report in reports],
        "groups": [{
            "id": group.id,
            "name": group.name,
            "status": group.status,
            "member_count": db.scalar(select(func.count(CommunityGroupMember.id)).where(
                CommunityGroupMember.group_id == group.id,
                CommunityGroupMember.status == "Joined",
            )) or 0,
        } for group in groups],
        "actions": [{
            "id": action.id,
            "post_id": action.post_id,
            "action": action.action,
            "note": action.note or "",
            "created_at": action.created_at,
        } for action in actions],
    }


@app.patch("/api/admin/community/posts/{post_id}/moderate")
def moderate_community_post(post_id: int, data: CommunityModerationIn, user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
    if user.role not in {"admin", "core"}:
        raise HTTPException(403, "Community moderation access is required")
    post = db.scalar(select(AlumniCommunityPost).where(AlumniCommunityPost.id == post_id).with_for_update())
    if not post:
        raise HTTPException(404, "Community post not found")
    post.moderation_status = "Hidden" if data.action == "Hide" else "Removed" if data.action == "Remove" else "Visible"
    db.add(CommunityModerationAction(
        post_id=post_id,
        actor_id=user.id,
        action=data.action,
        note=data.note,
    ))
    if data.action == "Remove":
        db.add(InAppNotification(
            user_id=post.user_id,
            title="Community post removed",
            message=data.note or "A post you published was removed by a Community moderator.",
            notification_type="community_moderation",
            link="Alumni Connect",
        ))
    db.commit()
    return {"id": post.id, "status": post.moderation_status}


@app.patch("/api/admin/community/groups/{group_id}/members/{member_id}")
def moderate_community_group_member(group_id: int, member_id: int, status: str = Query(..., pattern="^(Joined|Rejected)$"), role: str = Query(default="Member"), user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
    if user.role not in {"admin", "core"}:
        raise HTTPException(403, "Community group moderation access is required")
    group = db.get(CommunityGroup, group_id)
    member = db.scalar(select(CommunityGroupMember).where(
        CommunityGroupMember.id == member_id,
        CommunityGroupMember.group_id == group_id,
    ).with_for_update())
    if not group or not member:
        raise HTTPException(404, "Group membership not found")
    member.status = status
    if role in {"Member", "Moderator"}:
        member.role = role
    db.commit()
    return {"id": member.id, "status": member.status, "role": member.role}


@app.patch("/api/admin/community/reports/{report_id}")
def resolve_community_report(report_id: int, status: str = Query(..., pattern="^(Resolved|Dismissed)$"), note: str = Query(default="", max_length=1000), user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
    if user.role not in {"admin", "core"}:
        raise HTTPException(403, "Community moderation access is required")
    report = db.scalar(select(CommunityReport).where(CommunityReport.id == report_id).with_for_update())
    if not report:
        raise HTTPException(404, "Community report not found")
    report.status = status
    report.reviewed_by = user.id
    report.resolution_note = note or None
    report.resolved_at = datetime.now()
    db.commit()
    return {"id": report.id, "status": report.status}


@app.get("/api/alumni/community/notification-preferences")
def get_community_notification_preferences(user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
    preference = db.scalar(select(CommunityNotificationPreference).where(CommunityNotificationPreference.user_id == user.id))
    if not preference:
        return {"reactions": True, "comments": True, "connections": True, "groups": True, "collaboration": True}
    return {key: getattr(preference, key) for key in ("reactions", "comments", "connections", "groups", "collaboration")}


@app.put("/api/alumni/community/notification-preferences")
def update_community_notification_preferences(data: CommunityNotificationPreferenceIn, user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
    preference = db.scalar(select(CommunityNotificationPreference).where(CommunityNotificationPreference.user_id == user.id))
    if preference is None:
        preference = CommunityNotificationPreference(user_id=user.id)
        db.add(preference)
    for key, value in data.model_dump().items():
        setattr(preference, key, value)
    db.commit()
    db.refresh(preference)
    return {key: getattr(preference, key) for key in ("reactions", "comments", "connections", "groups", "collaboration")}


def special_team_payload(team: AlumniSpecialTeam, db: Session, user_id: int | None = None) -> dict[str, Any]:
    coordinator = db.get(User, team.coordinator_id) if team.coordinator_id else None
    members = db.scalar(select(func.count(SpecialTeamMember.id)).where(
        SpecialTeamMember.team_id == team.id,
        SpecialTeamMember.status == "Active",
    )) or 0
    membership = None
    application = None
    if user_id:
        membership = db.scalar(select(SpecialTeamMember).where(
            SpecialTeamMember.team_id == team.id,
            SpecialTeamMember.user_id == user_id,
        ))
        application = db.scalar(select(SpecialTeamApplication).where(
            SpecialTeamApplication.team_id == team.id,
            SpecialTeamApplication.user_id == user_id,
        ))
    return {
        "id": team.id,
        "name": team.name,
        "description": team.description,
        "objectives": team.objectives or "",
        "coordinator": coordinator.display_name if coordinator else "",
        "coordinator_id": team.coordinator_id,
        "required_skills": team.required_skills or [],
        "eligibility": team.eligibility or "",
        "opportunities": team.opportunities or "",
        "participation_guidelines": team.participation_guidelines or "",
        "status": team.status,
        "member_count": members,
        "membership": {
            "role": membership.role,
            "status": membership.status,
        } if membership else None,
        "application": {
            "id": application.id,
            "status": application.status,
            "preferred_role": application.preferred_role,
        } if application else None,
    }


def contribution_payload(item: ContributionRecord, db: Session, include_private: bool = False) -> dict[str, Any]:
    owner = db.get(User, item.user_id)
    team = db.get(AlumniSpecialTeam, item.team_id) if item.team_id else None
    evidence_count = db.scalar(select(func.count(ContributionEvidence.id)).where(
        ContributionEvidence.contribution_id == item.id,
    )) or 0
    payload = {
        "id": item.id,
        "reference_code": item.reference_code,
        "contribution_type": item.contribution_type,
        "title": item.title,
        "description": item.description,
        "activity_date": item.activity_date,
        "status": item.status,
        "location": item.location or "",
        "organization": item.organization or "",
        "tree_count": item.tree_count,
        "students_reached": item.students_reached,
        "volunteers_participated": item.volunteers_participated,
        "hours_contributed": item.hours_contributed,
        "participants": item.participants or [],
        "supporting_links": item.supporting_links or [],
        "details": item.details or {},
        "team_name": team.name if team else "",
        "owner_name": owner.display_name if owner else "",
        "evidence_count": evidence_count,
        "verification_note": item.verification_note or "",
        "verified_at": item.verified_at,
        "created_at": item.created_at,
        "updated_at": item.updated_at,
    }
    if include_private:
        payload.update({
            "gps_coordinates": item.gps_coordinates or "",
            "verifier_id": item.verifier_id,
            "verified_by": item.verified_by,
        })
    return payload


def require_contribution_manager(user: User) -> None:
    if user.role not in {"admin", "core"}:
        raise HTTPException(403, "Admin or authorized Core Team access is required")


def contribution_notification(db: Session, user_id: int, title: str, message: str) -> None:
    db.add(InAppNotification(
        user_id=user_id,
        title=title[:180],
        message=message,
        notification_type="contribution",
        link="Special Teams",
    ))


@app.get("/api/alumni/special-teams")
def list_special_teams(
    search: str = Query(default="", max_length=120),
    status: str = Query(default="Active", max_length=20),
    user: User = Depends(authenticated_user),
    db: Session = Depends(get_db),
):
    if user.role not in {"alumni", "admin", "core"}:
        raise HTTPException(403, "Alumni Special Teams access is required")
    statement = select(AlumniSpecialTeam)
    if status:
        statement = statement.where(AlumniSpecialTeam.status == status)
    if search.strip():
        term = f"%{search.strip()}%"
        statement = statement.where(or_(
            AlumniSpecialTeam.name.ilike(term),
            AlumniSpecialTeam.description.ilike(term),
        ))
    teams = db.scalars(statement.order_by(AlumniSpecialTeam.created_at.desc()).limit(200)).all()
    return [special_team_payload(team, db, user.id if user.role == "alumni" else None) for team in teams]


@app.post("/api/admin/special-teams", status_code=201)
def create_special_team(data: SpecialTeamIn, user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
    require_contribution_manager(user)
    duplicate = db.scalar(select(AlumniSpecialTeam.id).where(func.lower(AlumniSpecialTeam.name) == data.name.casefold()))
    if duplicate:
        raise HTTPException(409, "A special team with this name already exists")
    team = AlumniSpecialTeam(created_by=user.id, **data.model_dump())
    db.add(team)
    db.flush()
    if team.coordinator_id:
        coordinator = db.get(User, team.coordinator_id)
        if not coordinator or coordinator.role not in {"alumni", "admin", "core"}:
            raise HTTPException(400, "Choose a valid coordinator account")
    db.commit()
    db.refresh(team)
    return special_team_payload(team, db)


@app.put("/api/admin/special-teams/{team_id}")
def update_special_team(team_id: int, data: SpecialTeamIn, user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
    require_contribution_manager(user)
    team = db.scalar(select(AlumniSpecialTeam).where(AlumniSpecialTeam.id == team_id).with_for_update())
    if not team:
        raise HTTPException(404, "Special team not found")
    duplicate = db.scalar(select(AlumniSpecialTeam.id).where(
        func.lower(AlumniSpecialTeam.name) == data.name.casefold(),
        AlumniSpecialTeam.id != team_id,
    ))
    if duplicate:
        raise HTTPException(409, "A special team with this name already exists")
    if data.coordinator_id:
        coordinator = db.get(User, data.coordinator_id)
        if not coordinator or coordinator.role not in {"alumni", "admin", "core"}:
            raise HTTPException(400, "Choose a valid coordinator account")
    for key, value in data.model_dump().items():
        setattr(team, key, value)
    team.updated_at = datetime.now()
    db.commit()
    db.refresh(team)
    return special_team_payload(team, db)


@app.post("/api/alumni/special-teams/{team_id}/applications", status_code=201)
def apply_for_special_team(team_id: int, data: SpecialTeamApplicationIn, user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
    if user.role != "alumni":
        raise HTTPException(403, "Only Alumni can apply for special teams")
    team = db.get(AlumniSpecialTeam, team_id)
    if not team or team.status != "Active":
        raise HTTPException(404, "Active special team not found")
    existing = db.scalar(select(SpecialTeamApplication).where(
        SpecialTeamApplication.team_id == team_id,
        SpecialTeamApplication.user_id == user.id,
    ))
    if existing:
        raise HTTPException(409, "You already have an application for this team")
    active_member = db.scalar(select(SpecialTeamMember.id).where(
        SpecialTeamMember.team_id == team_id,
        SpecialTeamMember.user_id == user.id,
        SpecialTeamMember.status == "Active",
    ))
    if active_member:
        raise HTTPException(409, "You are already a member of this team")
    application = SpecialTeamApplication(team_id=team_id, user_id=user.id, **data.model_dump())
    db.add(application)
    contribution_notification(db, user.id, "Team application submitted", f"Your application to join {team.name} was submitted.")
    managers = db.scalars(select(User).where(User.active.is_(True), User.role.in_(["admin", "core"]))).all()
    for manager in managers:
        contribution_notification(db, manager.id, "Special team application submitted", f"{user.display_name} applied to {team.name}.")
    db.commit()
    db.refresh(application)
    return {"id": application.id, "team_id": team_id, "status": application.status}


@app.get("/api/admin/special-teams/applications")
def list_special_team_applications(
    team_id: int | None = Query(default=None),
    status: str = Query(default="", max_length=30),
    user: User = Depends(authenticated_user),
    db: Session = Depends(get_db),
):
    require_contribution_manager(user)
    statement = select(SpecialTeamApplication)
    if team_id:
        statement = statement.where(SpecialTeamApplication.team_id == team_id)
    if status:
        statement = statement.where(SpecialTeamApplication.status == status)
    applications = db.scalars(statement.order_by(SpecialTeamApplication.created_at.desc()).limit(500)).all()
    return [{
        "id": item.id,
        "team_id": item.team_id,
        "team_name": db.get(AlumniSpecialTeam, item.team_id).name if db.get(AlumniSpecialTeam, item.team_id) else "",
        "applicant_id": item.user_id,
        "applicant_name": db.get(User, item.user_id).display_name if db.get(User, item.user_id) else "",
        "preferred_role": item.preferred_role,
        "skills": item.skills,
        "motivation": item.motivation,
        "status": item.status,
        "review_note": item.review_note or "",
        "created_at": item.created_at,
    } for item in applications]


@app.patch("/api/admin/special-teams/applications/{application_id}")
def decide_special_team_application(application_id: int, data: SpecialTeamApplicationDecisionIn, user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
    require_contribution_manager(user)
    application = db.scalar(select(SpecialTeamApplication).where(
        SpecialTeamApplication.id == application_id,
    ).with_for_update())
    if not application:
        raise HTTPException(404, "Team application not found")
    if application.status in {"Approved", "Rejected"}:
        raise HTTPException(409, "This application has already been finalized")
    application.status = data.status
    application.review_note = data.review_note or None
    application.reviewed_by = user.id
    application.updated_at = datetime.now()
    applicant = db.get(User, application.user_id)
    team = db.get(AlumniSpecialTeam, application.team_id)
    if data.status == "Approved":
        existing = db.scalar(select(SpecialTeamMember).where(
            SpecialTeamMember.team_id == application.team_id,
            SpecialTeamMember.user_id == application.user_id,
        ))
        if existing:
            existing.role = data.role
            existing.status = "Active"
        else:
            db.add(SpecialTeamMember(
                team_id=application.team_id,
                user_id=application.user_id,
                role=data.role,
                status="Active",
            ))
        if applicant:
            contribution_notification(db, applicant.id, "Team membership approved", f"You were approved to join {team.name if team else 'the special team'}.")
    elif applicant:
        contribution_notification(
            db, applicant.id,
            "Team application rejected" if data.status == "Rejected" else "Team application updated",
            f"Your application to {team.name if team else 'the special team'} is now {data.status.lower()}.",
        )
    db.commit()
    db.refresh(application)
    return {"id": application.id, "status": application.status, "review_note": application.review_note or ""}


@app.delete("/api/alumni/special-teams/{team_id}/membership")
def leave_special_team(team_id: int, user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
    if user.role != "alumni":
        raise HTTPException(403, "Only Alumni can manage special team memberships")
    member = db.scalar(select(SpecialTeamMember).where(
        SpecialTeamMember.team_id == team_id,
        SpecialTeamMember.user_id == user.id,
    ).with_for_update())
    if not member:
        raise HTTPException(404, "Team membership not found")
    db.delete(member)
    db.commit()
    return {"message": "Team membership removed"}


@app.get("/api/alumni/contributions")
def list_my_contributions(
    contribution_type: str = Query(default="", max_length=50),
    status: str = Query(default="", max_length=30),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    user: User = Depends(authenticated_user),
    db: Session = Depends(get_db),
):
    if user.role not in {"alumni", "admin", "core"}:
        raise HTTPException(403, "Alumni contribution access is required")
    statement = select(ContributionRecord)
    if user.role == "alumni":
        statement = statement.where(ContributionRecord.user_id == user.id)
    else:
        if contribution_type:
            statement = statement.where(ContributionRecord.contribution_type == contribution_type)
        if status:
            statement = statement.where(ContributionRecord.status == status)
    if contribution_type and user.role == "alumni":
        statement = statement.where(ContributionRecord.contribution_type == contribution_type)
    if status and user.role == "alumni":
        statement = statement.where(ContributionRecord.status == status)
    rows = db.scalars(statement.order_by(ContributionRecord.created_at.desc()).limit(1000)).all()
    start = (page - 1) * page_size
    return {
        "items": [contribution_payload(item, db, include_private=True) for item in rows[start:start + page_size]],
        "total": len(rows),
        "page": page,
        "pages": (len(rows) + page_size - 1) // page_size,
    }


@app.post("/api/alumni/contributions", status_code=201)
def create_contribution(data: ContributionIn, user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
    if user.role != "alumni":
        raise HTTPException(403, "Only Alumni can submit contributions")
    if data.team_id:
        team = db.get(AlumniSpecialTeam, data.team_id)
        if not team:
            raise HTTPException(404, "Selected team not found")
    if data.event_id:
        event = db.get(CommunityEvent, data.event_id)
        if not event:
            raise HTTPException(404, "Selected event not found")
    reference = f"MTC-{datetime.now().strftime('%Y%m%d')}-{secrets.token_hex(5).upper()}"
    item = ContributionRecord(
        reference_code=reference,
        user_id=user.id,
        **data.model_dump(),
        status="Draft",
    )
    db.add(item)
    db.flush()
    db.add(ContributionAudit(
        contribution_id=item.id,
        actor_id=user.id,
        action="Created",
        status=item.status,
    ))
    db.commit()
    db.refresh(item)
    return contribution_payload(item, db, include_private=True)


@app.put("/api/alumni/contributions/{contribution_id}")
def update_contribution(contribution_id: int, data: ContributionIn, user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
    item = db.scalar(select(ContributionRecord).where(
        ContributionRecord.id == contribution_id,
        ContributionRecord.user_id == user.id,
    ).with_for_update())
    if not item:
        raise HTTPException(404, "Contribution not found")
    if item.status in {"Submitted", "Under Review", "Verified"}:
        raise HTTPException(409, "Submitted or verified contributions cannot be edited directly")
    for key, value in data.model_dump().items():
        setattr(item, key, value)
    if item.status == "Needs Correction":
        item.status = "Draft"
    item.updated_at = datetime.now()
    db.add(ContributionAudit(
        contribution_id=item.id,
        actor_id=user.id,
        action="Updated",
        status=item.status,
    ))
    db.commit()
    db.refresh(item)
    return contribution_payload(item, db, include_private=True)


@app.post("/api/alumni/contributions/{contribution_id}/submit")
def submit_contribution(contribution_id: int, user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
    item = db.scalar(select(ContributionRecord).where(
        ContributionRecord.id == contribution_id,
        ContributionRecord.user_id == user.id,
    ).with_for_update())
    if not item:
        raise HTTPException(404, "Contribution not found")
    if item.status == "Verified":
        raise HTTPException(409, "A verified contribution cannot be resubmitted")
    if item.status == "Submitted":
        raise HTTPException(409, "This contribution is already submitted")
    item.status = "Submitted"
    item.updated_at = datetime.now()
    db.add(ContributionAudit(
        contribution_id=item.id,
        actor_id=user.id,
        action="Submitted",
        status=item.status,
    ))
    managers = db.scalars(select(User).where(User.active.is_(True), User.role.in_(["admin", "core"]))).all()
    for manager in managers:
        contribution_notification(db, manager.id, "Contribution submitted", f"{item.title} is ready for verification.")
    db.commit()
    db.refresh(item)
    return contribution_payload(item, db, include_private=True)


@app.post("/api/alumni/contributions/{contribution_id}/evidence")
async def upload_contribution_evidence(
    contribution_id: int,
    file: UploadFile = File(...),
    user: User = Depends(authenticated_user),
    db: Session = Depends(get_db),
):
    item = db.scalar(select(ContributionRecord).where(
        ContributionRecord.id == contribution_id,
        ContributionRecord.user_id == user.id,
    ))
    if not item:
        raise HTTPException(404, "Contribution not found")
    if item.status == "Verified":
        raise HTTPException(409, "Verified contributions require re-verification before evidence changes")
    content = await file.read(10 * 1024 * 1024 + 1)
    canonical_mime, safe_name = validate_upload_bytes(
        filename=file.filename or "evidence.pdf",
        content=content,
        allowed_extensions={".pdf", ".png", ".jpg", ".jpeg", ".webp"},
        max_bytes=10 * 1024 * 1024,
        declared_content_type=file.content_type,
    )
    db.add(ContributionEvidence(
        contribution_id=item.id,
        file_name=safe_name,
        content_type=canonical_mime,
        file_data=content,
        uploaded_by=user.id,
    ))
    db.commit()
    return {"message": "Evidence uploaded", "contribution_id": item.id}


@app.get("/api/alumni/contributions/{contribution_id}/evidence/{evidence_id}")
def download_contribution_evidence(contribution_id: int, evidence_id: int, user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
    item = db.get(ContributionRecord, contribution_id)
    evidence = db.get(ContributionEvidence, evidence_id)
    if not item or not evidence or evidence.contribution_id != item.id:
        raise HTTPException(404, "Evidence not found")
    if item.user_id != user.id and user.role not in {"admin", "core"}:
        raise HTTPException(403, "You cannot view this evidence")
    safe_name = sanitize_filename(evidence.file_name, fallback="evidence")
    return Response(
        content=evidence.file_data,
        media_type=evidence.content_type,
        headers={
            "Content-Disposition": f'attachment; filename="{safe_name}"',
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )


@app.patch("/api/admin/contributions/{contribution_id}/verification")
def verify_contribution(contribution_id: int, data: ContributionVerificationIn, user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
    require_contribution_manager(user)
    item = db.scalar(select(ContributionRecord).where(
        ContributionRecord.id == contribution_id,
    ).with_for_update())
    if not item:
        raise HTTPException(404, "Contribution not found")
    if item.user_id == user.id:
        raise HTTPException(403, "A contribution owner cannot verify their own submission")
    item.status = data.status
    item.verification_note = data.verification_note
    item.verifier_id = data.verifier_id or user.id
    if data.status in {"Verified", "Rejected", "Needs Correction"}:
        item.verified_at = datetime.now()
        item.verified_by = user.id
    else:
        item.verified_at = None
        item.verified_by = None
    db.add(ContributionAudit(
        contribution_id=item.id,
        actor_id=user.id,
        action=data.status,
        status=item.status,
        note=data.verification_note,
    ))
    titles = {
        "Under Review": "Contribution under review",
        "Verified": "Contribution verified",
        "Rejected": "Contribution rejected",
        "Needs Correction": "Contribution needs correction",
    }
    contribution_notification(db, item.user_id, titles[data.status], f"{item.title}: {data.verification_note}")
    db.commit()
    db.refresh(item)
    return contribution_payload(item, db, include_private=True)


@app.get("/api/admin/contributions")
def list_admin_contributions(
    status: str = Query(default="", max_length=30),
    contribution_type: str = Query(default="", max_length=50),
    team_id: int | None = Query(default=None),
    user: User = Depends(authenticated_user),
    db: Session = Depends(get_db),
):
    require_contribution_manager(user)
    statement = select(ContributionRecord)
    if status:
        statement = statement.where(ContributionRecord.status == status)
    if contribution_type:
        statement = statement.where(ContributionRecord.contribution_type == contribution_type)
    if team_id:
        statement = statement.where(ContributionRecord.team_id == team_id)
    items = db.scalars(statement.order_by(ContributionRecord.created_at.desc()).limit(500)).all()
    return [contribution_payload(item, db, include_private=True) for item in items]


@app.get("/api/alumni/events")
def list_community_events(
    status: str = Query(default="", max_length=30),
    user: User = Depends(authenticated_user),
    db: Session = Depends(get_db),
):
    if user.role not in {"alumni", "admin", "core"}:
        raise HTTPException(403, "Community event access is required")
    statement = select(CommunityEvent)
    if user.role == "alumni":
        statement = statement.where(CommunityEvent.status.notin_(["Draft", "Cancelled"]))
    elif status:
        statement = statement.where(CommunityEvent.status == status)
    events = db.scalars(statement.order_by(CommunityEvent.event_date.asc()).limit(300)).all()
    result = []
    for event in events:
        registration = db.scalar(select(EventRegistration).where(
            EventRegistration.event_id == event.id,
            EventRegistration.user_id == user.id,
        )) if user.role == "alumni" else None
        participant_count = db.scalar(select(func.count(EventRegistration.id)).where(
            EventRegistration.event_id == event.id,
            EventRegistration.status != "Cancelled",
        )) or 0
        result.append({
            "id": event.id,
            "title": event.title,
            "event_type": event.event_type,
            "description": event.description,
            "event_date": event.event_date,
            "start_time": event.start_time or "",
            "end_time": event.end_time or "",
            "venue": event.venue or "",
            "participation_mode": event.participation_mode,
            "eligibility": event.eligibility or "",
            "max_participants": event.max_participants,
            "registration_deadline": event.registration_deadline,
            "organizer": event.organizer,
            "status": event.status,
            "supporting_material": event.supporting_material or "",
            "participant_count": participant_count,
            "registration": {
                "id": registration.id,
                "status": registration.status,
                "attendance_status": registration.attendance_status,
                "feedback": registration.feedback or "",
            } if registration else None,
        })
    return result


@app.post("/api/admin/community-events", status_code=201)
def create_community_event(data: CommunityEventIn, user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
    require_contribution_manager(user)
    event = CommunityEvent(created_by=user.id, **data.model_dump())
    db.add(event)
    db.commit()
    db.refresh(event)
    if data.status in {"Published", "Registration Open"}:
        alumni_users = db.scalars(select(User).where(User.active.is_(True), User.role == "alumni")).all()
        for alumni in alumni_users:
            contribution_notification(db, alumni.id, "New community event", f"{data.title} was published.")
    db.commit()
    return {"id": event.id, "title": event.title, "status": event.status}


@app.post("/api/alumni/events/{event_id}/register", status_code=201)
def register_community_event(event_id: int, user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
    if user.role != "alumni":
        raise HTTPException(403, "Only Alumni can register for community events")
    event = db.get(CommunityEvent, event_id)
    if not event or event.status not in {"Published", "Registration Open"}:
        raise HTTPException(404, "Event registration is not open")
    if event.registration_deadline and event.registration_deadline < date.today():
        raise HTTPException(409, "The event registration deadline has passed")
    existing = db.scalar(select(EventRegistration).where(
        EventRegistration.event_id == event_id,
        EventRegistration.user_id == user.id,
    ))
    if existing:
        if existing.status != "Cancelled":
            raise HTTPException(409, "You are already registered for this event")
        existing.status = "Registered"
        existing.updated_at = datetime.now()
        db.commit()
        db.refresh(existing)
        registration = existing
    else:
        count = db.scalar(select(func.count(EventRegistration.id)).where(
            EventRegistration.event_id == event_id,
            EventRegistration.status != "Cancelled",
        )) or 0
        if event.max_participants and count >= event.max_participants:
            raise HTTPException(409, "This event has reached participant capacity")
        registration = EventRegistration(event_id=event_id, user_id=user.id)
        db.add(registration)
    contribution_notification(db, user.id, "Event registration confirmed", f"You are registered for {event.title}.")
    db.commit()
    db.refresh(registration)
    return {"id": registration.id, "event_id": event_id, "status": registration.status}


@app.delete("/api/alumni/events/{event_id}/registration")
def cancel_event_registration(event_id: int, user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
    if user.role != "alumni":
        raise HTTPException(403, "Only Alumni can cancel event registrations")
    registration = db.scalar(select(EventRegistration).where(
        EventRegistration.event_id == event_id,
        EventRegistration.user_id == user.id,
    ).with_for_update())
    if not registration:
        raise HTTPException(404, "Event registration not found")
    if registration.status == "Cancelled":
        raise HTTPException(409, "This registration is already cancelled")
    registration.status = "Cancelled"
    registration.updated_at = datetime.now()
    db.commit()
    return {"message": "Event registration cancelled"}


@app.patch("/api/alumni/events/{event_id}/feedback")
def submit_event_feedback(event_id: int, data: EventFeedbackIn, user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
    if user.role != "alumni":
        raise HTTPException(403, "Only Alumni can submit event feedback")
    registration = db.scalar(select(EventRegistration).where(
        EventRegistration.event_id == event_id,
        EventRegistration.user_id == user.id,
    ).with_for_update())
    if not registration:
        raise HTTPException(404, "Event registration not found")
    registration.feedback = data.feedback
    registration.attendance_status = data.attendance_status
    registration.updated_at = datetime.now()
    db.commit()
    return {"event_id": event_id, "attendance_status": registration.attendance_status}


@app.get("/api/alumni/contribution-dashboard")
def alumni_contribution_dashboard(user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
    if user.role not in {"alumni", "admin", "core"}:
        raise HTTPException(403, "Contribution dashboard access is required")
    statement = select(ContributionRecord)
    if user.role == "alumni":
        statement = statement.where(ContributionRecord.user_id == user.id)
    records = db.scalars(statement).all()
    verified = [item for item in records if item.status == "Verified"]
    pending = [item for item in records if item.status in {"Submitted", "Under Review", "Needs Correction"}]
    teams = db.scalars(select(AlumniSpecialTeam).where(AlumniSpecialTeam.status == "Active")).all()
    team_comparison = []
    for team in teams:
        team_records = [item for item in verified if item.team_id == team.id]
        team_comparison.append({
            "team": team.name,
            "verified_contributions": len(team_records),
            "verified_trees": sum(item.tree_count for item in team_records),
            "verified_students": sum(item.students_reached for item in team_records),
        })
    timeline = {}
    for item in verified:
        month = item.activity_date.strftime("%Y-%m")
        timeline[month] = timeline.get(month, 0) + 1
    return {
        "total_verified_contributions": len(verified),
        "pending_contributions": len(pending),
        "verified_tree_count": sum(item.tree_count for item in verified if item.contribution_type == "Tree Plantation"),
        "verified_school_visits": sum(1 for item in verified if item.contribution_type == "School Visit"),
        "verified_students_reached": sum(item.students_reached for item in verified if item.contribution_type == "School Visit"),
        "verified_volunteers": sum(item.volunteers_participated for item in verified),
        "technical_contributions": sum(1 for item in verified if item.contribution_type == "Technical Contribution"),
        "event_participation": sum(1 for item in verified if item.contribution_type == "Event Participation"),
        "active_special_teams": len(teams),
        "team_comparison": team_comparison,
        "contribution_timeline": [{"month": key, "count": value} for key, value in sorted(timeline.items())],
    }


@app.post("/api/admin/contributions/{contribution_id}/certificate")
def issue_contribution_certificate(contribution_id: int, data: CertificateIssueIn, user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
    require_contribution_manager(user)
    item = db.scalar(select(ContributionRecord).where(
        ContributionRecord.id == contribution_id,
    ).with_for_update())
    if not item:
        raise HTTPException(404, "Contribution not found")
    if item.status != "Verified":
        raise HTTPException(409, "Certificates can only be issued for verified contributions")
    existing = db.scalar(select(ContributionCertificate).where(
        ContributionCertificate.contribution_id == contribution_id,
    ))
    if existing:
        raise HTTPException(409, "A certificate already exists for this contribution")
    owner = db.get(User, item.user_id)
    if not owner:
        raise HTTPException(404, "Certificate recipient not found")
    certificate_number = f"MF-{datetime.now().strftime('%Y')}-{secrets.token_hex(5).upper()}"
    public_api_base = os.getenv("PUBLIC_API_URL", "http://127.0.0.1:8000").rstrip("/")
    qr_payload = f"{public_api_base}/api/public/certificates/{certificate_number}"
    pdf_bytes = b""
    if canvas is not None:
        buffer = io.BytesIO()
        pdf = canvas.Canvas(buffer, pagesize=A4)
        width, height = A4
        pdf.setFillColor(colors.HexColor("#173c35"))
        pdf.rect(0, 0, width, height, fill=1, stroke=0)
        pdf.setFillColor(colors.white)
        pdf.setFont("Helvetica-Bold", 24)
        pdf.drawCentredString(width / 2, height - 130, "MAATRAM FOUNDATION")
        pdf.setFont("Helvetica", 15)
        pdf.drawCentredString(width / 2, height - 180, "Contribution Certificate")
        pdf.setFont("Helvetica-Bold", 18)
        pdf.drawCentredString(width / 2, height - 250, owner.display_name)
        pdf.setFont("Helvetica", 12)
        pdf.drawCentredString(width / 2, height - 290, item.contribution_type)
        pdf.drawCentredString(width / 2, height - 320, item.title)
        pdf.drawCentredString(width / 2, height - 350, f"Activity Date: {item.activity_date.isoformat()}")
        pdf.drawCentredString(width / 2, height - 390, f"Certificate: {certificate_number}")
        pdf.drawCentredString(width / 2, height - 420, f"Status: VERIFIED")
        pdf.setFont("Helvetica", 9)
        pdf.drawCentredString(width / 2, 60, qr_payload)
        if qrcode is not None:
            qr = qrcode.make(qr_payload)
            qr_buffer = io.BytesIO()
            qr.save(qr_buffer, format="PNG")
            qr_buffer.seek(0)
            try:
                from reportlab.lib.utils import ImageReader
                pdf.drawImage(ImageReader(qr_buffer), width - 170, 80, 100, 100)
            except Exception:
                pass
        pdf.save()
        pdf_bytes = buffer.getvalue()
    certificate = ContributionCertificate(
        certificate_number=certificate_number,
        contribution_id=item.id,
        user_id=item.user_id,
        template_name=data.template_name,
        certificate_pdf=pdf_bytes or None,
        qr_payload=qr_payload,
        issued_by=user.id,
    )
    db.add(certificate)
    db.flush()
    contribution_notification(db, item.user_id, "Contribution certificate issued", f"Certificate {certificate_number} was issued for {item.title}.")
    db.commit()
    db.refresh(certificate)
    return {
        "id": certificate.id,
        "certificate_number": certificate.certificate_number,
        "status": certificate.status,
        "qr_payload": certificate.qr_payload,
        "issued_at": certificate.issued_at,
        "download_url": f"/api/alumni/certificates/{certificate.certificate_number}/download",
    }


@app.get("/api/alumni/certificates")
def list_my_certificates(user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
    if user.role not in {"alumni", "admin", "core"}:
        raise HTTPException(403, "Certificate access is required")
    statement = select(ContributionCertificate)
    if user.role == "alumni":
        statement = statement.where(ContributionCertificate.user_id == user.id)
    certificates = db.scalars(statement.order_by(ContributionCertificate.issued_at.desc()).limit(500)).all()
    return [{
        "id": certificate.id,
        "certificate_number": certificate.certificate_number,
        "status": certificate.status,
        "issued_at": certificate.issued_at,
        "revoked_at": certificate.revoked_at,
        "qr_payload": certificate.qr_payload,
        "download_url": f"/api/alumni/certificates/{certificate.certificate_number}/download",
    } for certificate in certificates]


@app.get("/api/alumni/certificates/{certificate_number}/download")
def download_certificate(certificate_number: str, user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
    certificate = db.scalar(select(ContributionCertificate).where(
        ContributionCertificate.certificate_number == certificate_number,
    ))
    if not certificate:
        raise HTTPException(404, "Certificate not found")
    if certificate.user_id != user.id and user.role not in {"admin", "core"}:
        raise HTTPException(404, "Certificate not found")
    if not certificate.certificate_pdf:
        raise HTTPException(404, "Certificate PDF is unavailable")
    return Response(
        content=certificate.certificate_pdf,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{sanitize_filename(certificate.certificate_number, fallback="certificate")}.pdf"',
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )


@app.post("/api/admin/certificates/{certificate_number}/revoke")
def revoke_certificate(certificate_number: str, data: CertificateRevokeIn, user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
    require_contribution_manager(user)
    certificate = db.scalar(select(ContributionCertificate).where(
        ContributionCertificate.certificate_number == certificate_number,
    ).with_for_update())
    if not certificate:
        raise HTTPException(404, "Certificate not found")
    if certificate.status == "Revoked":
        raise HTTPException(409, "This certificate is already revoked")
    certificate.status = "Revoked"
    certificate.revoked_at = datetime.now()
    certificate.revoked_by = user.id
    certificate.revoke_note = data.revoke_note
    contribution_notification(db, certificate.user_id, "Contribution certificate revoked", f"Certificate {certificate.certificate_number} was revoked.")
    db.commit()
    return {"certificate_number": certificate.certificate_number, "status": certificate.status}


@app.get("/api/public/certificates/{certificate_number}")
def public_verify_certificate(certificate_number: str, request: Request, db: Session = Depends(get_db)):
    certificate = db.scalar(select(ContributionCertificate).where(
        ContributionCertificate.certificate_number == certificate_number,
    ))
    if not certificate:
        raise HTTPException(404, "Certificate not found")
    contribution = db.get(ContributionRecord, certificate.contribution_id)
    ip_hash = hashlib.sha256((request.client.host if request.client else "").encode()).hexdigest()
    db.add(CertificateVerificationLog(
        certificate_id=certificate.id,
        verified_ip_hash=ip_hash,
        user_agent=(request.headers.get("user-agent") or "")[:255],
        result=certificate.status,
    ))
    db.commit()
    return {
        "certificate_number": certificate.certificate_number,
        "official_status": certificate.status,
        "verification_result": "Valid" if certificate.status == "Issued" and contribution and contribution.status == "Verified" else "Revoked",
        "contribution_type": contribution.contribution_type if contribution else "",
        "contribution_reference": contribution.reference_code if contribution else "",
        "activity_date": contribution.activity_date if contribution else None,
        "issued_at": certificate.issued_at,
        "issuing_organization": "Maatram Foundation",
        "public_profile": False,
    }


@app.get("/api/alumni/community/jobs")
def list_alumni_jobs(user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
    if user.role not in {"admin", "core", "alumni"}:
        raise HTTPException(403, "Alumni access is required")
    rows = db.scalars(select(AlumniJobOpportunity).order_by(AlumniJobOpportunity.created_at.desc()).limit(100)).all()
    return [{c.name: getattr(row, c.name) for c in row.__table__.columns} for row in rows]


@app.post("/api/alumni/community/jobs", status_code=201)
def create_alumni_job(payload: dict, user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
    if user.role != "alumni":
        raise HTTPException(403, "Alumni access is required to publish a job")
    required = ["posted_by", "company", "role", "location"]
    if any(not str(payload.get(k, "")).strip() for k in required):
        raise HTTPException(400, "Poster, company, role and location are required")
    apply_link = str(payload.get("apply_link") or "").strip()[:500]
    if apply_link and not is_safe_external_url(apply_link):
        raise HTTPException(400, "Job application links must use HTTPS")
    item = AlumniJobOpportunity(user_id=user.id, posted_by=user.display_name,
        company=str(payload["company"]).strip()[:200], role=str(payload["role"]).strip()[:180],
        location=str(payload["location"]).strip()[:180], experience=str(payload.get("experience") or "Any")[:80],
        skills=(str(payload.get("skills"))[:2000] if payload.get("skills") else None),
        deadline=(str(payload.get("deadline"))[:30] if payload.get("deadline") else None),
        apply_link=apply_link or None, referral=bool(payload.get("referral", False)))
    db.add(item); db.commit(); db.refresh(item)
    return {c.name: getattr(item, c.name) for c in item.__table__.columns}


@app.post("/api/alumni/community/help", status_code=201)
def create_alumni_help(payload: dict, user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
    if user.role != "alumni":
        raise HTTPException(403, "Alumni access is required to send a help request")
    message = str(payload.get("message", "")).strip()
    if not message or len(message) > 5000:
        raise HTTPException(400, "A valid help request is required")
    item = AlumniHelpRequest(user_id=user.id, alumni_name=user.display_name,
        category=str(payload.get("category") or "Career Guidance"), message=message)
    db.add(item); db.commit(); db.refresh(item)
    return {"id": item.id, "status": item.status, "created_at": item.created_at}


from .platform_routers import build_mentorship_router  # noqa: E402
from .platform_routers import build_lifecycle_router  # noqa: E402
from .platform_routers import build_admin_control_router  # noqa: E402
from .platform_routers import build_system_control_router, get_setting_value  # noqa: E402
from .models import SystemErrorRecord  # noqa: E402
from starlette.responses import JSONResponse  # noqa: E402

app.include_router(build_mentorship_router(authenticated_user))
app.include_router(build_lifecycle_router(authenticated_user))
app.include_router(build_admin_control_router(authenticated_user))
app.include_router(build_system_control_router(authenticated_user))


_MAINTENANCE_CACHE: dict[str, Any] = {"value": None, "expires_at": 0.0, "override_id": None}


def _check_maintenance_sync(authorization: str) -> dict[str, Any] | None:
    """Return 503 payload dict if maintenance blocks this request; cached for 3s to keep API fast."""
    override_fn = app.dependency_overrides.get(get_db)
    override_id = id(override_fn) if override_fn is not None else None
    now = time.monotonic()
    use_cache = override_fn is None
    if use_cache and _MAINTENANCE_CACHE["value"] is not None and now < _MAINTENANCE_CACHE["expires_at"] and _MAINTENANCE_CACHE["override_id"] == override_id:
        maint = _MAINTENANCE_CACHE["value"]
    else:
        db_gen = (override_fn or get_db)()
        db = next(db_gen)
        try:
            maint = get_setting_value(db, "maintenance")
            if use_cache:
                _MAINTENANCE_CACHE["value"] = maint
                _MAINTENANCE_CACHE["expires_at"] = now + 3.0
                _MAINTENANCE_CACHE["override_id"] = override_id
        except Exception:
            return None
        finally:
            try:
                next(db_gen, None)
            except Exception:
                db.close()

    if not maint.get("enabled"):
        return None
    scheme, _, token = authorization.partition(" ")
    uid = api_session_user_id(token) if scheme.lower() == "bearer" else None
    if uid is None:
        return {"detail": maint.get("message") or "MAATRAM is undergoing scheduled maintenance."}
    db_gen = (override_fn or get_db)()
    db = next(db_gen)
    try:
        acct = db.get(User, uid)
        if acct and acct.active and acct.role == "admin" and maint.get("allow_admin_access", True):
            return None
    except Exception:
        return None
    finally:
        try:
            next(db_gen, None)
        except Exception:
            db.close()
    return {"detail": maint.get("message") or "MAATRAM is undergoing scheduled maintenance."}


@app.middleware("http")
async def security_and_maintenance_middleware(request: Request, call_next):
    import anyio
    path = request.url.path
    content_length = request.headers.get("content-length")
    if content_length and path.startswith("/api/"):
        try:
            body_size = int(content_length)
        except ValueError:
            return JSONResponse(status_code=400, content={"detail": "Invalid Content-Length header"})
        content_type = (request.headers.get("content-type") or "").lower()
        is_multipart = "multipart/form-data" in content_type
        max_allowed = 15 * 1024 * 1024 if (is_multipart or path in {"/api/informations", "/api/alumni/projects"} or path.startswith("/api/students")) else 2 * 1024 * 1024
        if body_size > max_allowed:
            return JSONResponse(status_code=413, content={"detail": "Request payload is too large"})

    allow_paths = (
        "/api/health",
        "/api/system/maintenance",
        "/api/system/public-config",
        "/api/system/errors/report",
        "/api/auth/login",
        "/api/auth/logout",
        "/api/auth/session",
        "/api/auth/github/",
        "/api/auth/google/",
        "/api/admin/system/",
    )
    if path.startswith("/api/") and not any(path.startswith(p) for p in allow_paths):
        blocked = await anyio.to_thread.run_sync(
            _check_maintenance_sync, request.headers.get("authorization", "")
        )
        if blocked is not None:
            return JSONResponse(status_code=503, content=blocked)

    try:
        response = await call_next(request)
    except Exception as exc:
        db_gen = app.dependency_overrides.get(get_db, get_db)()
        db = next(db_gen)
        try:
            db.add(SystemErrorRecord(category="backend", severity="error", path=path[:255], summary=f"Unhandled {type(exc).__name__}", status="Open"))
            db.commit()
        except Exception:
            db.rollback()
        finally:
            try:
                next(db_gen, None)
            except Exception:
                db.close()
        return JSONResponse(status_code=500, content={"detail": "An internal error occurred. The incident has been logged."})

    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=(self)")
    response.headers.setdefault("Cross-Origin-Opener-Policy", "same-origin")
    if path.startswith("/api/"):
        response.headers.setdefault(
            "Content-Security-Policy",
            "default-src 'none'; frame-ancestors 'none'; base-uri 'none'",
        )
    if _is_production():
        response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
    return response


