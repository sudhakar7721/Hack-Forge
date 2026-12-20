from datetime import date, datetime

from sqlalchemy import String, Integer, Float, Boolean, Date, DateTime, Text, ForeignKey, JSON, LargeBinary, UniqueConstraint, func
from sqlalchemy.dialects.mysql import LONGBLOB, LONGTEXT
from sqlalchemy.orm import Mapped, mapped_column, synonym

from .database import Base

LargeText = Text().with_variant(LONGTEXT(), "mysql")


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    display_name: Mapped[str] = mapped_column("full_name", String(160), default="", nullable=False)
    email: Mapped[str] = mapped_column(String(160), unique=True, index=True, nullable=False)
    username: Mapped[str] = mapped_column(String(100), unique=True, index=True, default="", nullable=False)
    phone: Mapped[str | None] = mapped_column(String(20), unique=True, nullable=True)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    password_hash = synonym("hashed_password")
    role: Mapped[str] = mapped_column(String(30), default="student", nullable=False)
    active: Mapped[bool] = mapped_column("is_active", Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)


class Student(Base):
    __tablename__ = "students"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True, index=True)
    full_name: Mapped[str] = mapped_column(String(160), default="", nullable=False)
    age: Mapped[int | None] = mapped_column(Integer, nullable=True)
    dob: Mapped[str | None] = mapped_column(String(20), nullable=True)
    phone: Mapped[str | None] = mapped_column(String(20), nullable=True)
    email: Mapped[str | None] = mapped_column(String(160), nullable=True, index=True)
    parent_name: Mapped[str | None] = mapped_column(String(160), nullable=True)
    address: Mapped[str | None] = mapped_column(Text, nullable=True)
    blood_group: Mapped[str | None] = mapped_column(String(10), nullable=True)
    previous_school: Mapped[str | None] = mapped_column(String(200), nullable=True)
    tenth_mark: Mapped[float | None] = mapped_column(Float, nullable=True)
    tenth_percentage: Mapped[float | None] = mapped_column(Float, nullable=True)
    twelfth_mark: Mapped[float | None] = mapped_column(Float, nullable=True)
    twelfth_percentage: Mapped[float | None] = mapped_column(Float, nullable=True)
    higher_secondary_group: Mapped[str | None] = mapped_column(String(150), nullable=True)
    applied_domain: Mapped[str | None] = mapped_column(String(100), nullable=True)
    application_number: Mapped[str | None] = mapped_column(String(50), unique=True, index=True, nullable=True)
    application_details: Mapped[str | None] = mapped_column(Text, nullable=True)
    tele_verification_comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    physical_verification_comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    application_status: Mapped[str] = mapped_column(String(30), default="Waiting List", nullable=False)
    admission_date: Mapped[str | None] = mapped_column(String(20), nullable=True)
    college: Mapped[str | None] = mapped_column(String(200), nullable=True)
    course: Mapped[str | None] = mapped_column(String(150), nullable=True)
    academic_year: Mapped[str | None] = mapped_column(String(30), nullable=True)
    residence_type: Mapped[str | None] = mapped_column(String(50), nullable=True)
    fees_details: Mapped[str | None] = mapped_column(Text, nullable=True)
    anchor_name: Mapped[str | None] = mapped_column(String(160), nullable=True)
    mentor_name: Mapped[str | None] = mapped_column(String(160), nullable=True)
    zone_incharge: Mapped[str | None] = mapped_column(String(160), nullable=True)
    academic_details: Mapped[str | None] = mapped_column(Text, nullable=True)
    self_learning_details: Mapped[str | None] = mapped_column(Text, nullable=True)
    activities: Mapped[str | None] = mapped_column(Text, nullable=True)
    pv_volunteering: Mapped[str | None] = mapped_column(Text, nullable=True)
    tv_volunteering: Mapped[str | None] = mapped_column(Text, nullable=True)
    school_visits: Mapped[str | None] = mapped_column(Text, nullable=True)
    other_volunteering: Mapped[str | None] = mapped_column(Text, nullable=True)
    registration_number: Mapped[str | None] = mapped_column(String(80), nullable=True)
    department: Mapped[str | None] = mapped_column(String(150), nullable=True)
    passed_out_year: Mapped[str | None] = mapped_column(String(20), nullable=True)
    passing_month: Mapped[str | None] = mapped_column(String(10), nullable=True)
    course_completion_status: Mapped[str] = mapped_column(String(30), default="In Progress", nullable=False)
    course_completion_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    alumni_conversion_status: Mapped[str] = mapped_column(String(30), default="Pending", nullable=False)
    semester_details: Mapped[str | None] = mapped_column(Text, nullable=True)
    current_cgpa: Mapped[str | None] = mapped_column(String(20), nullable=True)
    completed_courses: Mapped[str | None] = mapped_column(Text, nullable=True)
    certificate_files: Mapped[str | None] = mapped_column(LargeText, nullable=True)
    internship_details: Mapped[str | None] = mapped_column(Text, nullable=True)
    skills: Mapped[str | None] = mapped_column(Text, nullable=True)
    resume_url: Mapped[str | None] = mapped_column(LargeText, nullable=True)
    project_details: Mapped[str | None] = mapped_column(Text, nullable=True)
    linkedin_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    github_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    volunteering_details: Mapped[str | None] = mapped_column(Text, nullable=True)
    zone_name: Mapped[str | None] = mapped_column(String(100), nullable=True)
    spoc_name: Mapped[str | None] = mapped_column(String(150), nullable=True)
    # Legacy column compatibility for existing databases created by earlier versions.
    date_of_birth: Mapped[str | None] = mapped_column(String(20), nullable=True)
    gender: Mapped[str | None] = mapped_column(String(20), nullable=True)
    parent_phone: Mapped[str | None] = mapped_column(String(20), nullable=True)
    district: Mapped[str | None] = mapped_column(String(100), nullable=True)
    school_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    tenth_marks: Mapped[float | None] = mapped_column(Float, nullable=True)
    twelfth_marks: Mapped[float | None] = mapped_column(Float, nullable=True)
    domain: Mapped[str | None] = mapped_column(String(100), nullable=True)
    college_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    admission_status: Mapped[str] = mapped_column(String(30), default="pending", nullable=False)
    verification_type: Mapped[str | None] = mapped_column(String(50), nullable=True)
    verification_comments: Mapped[str | None] = mapped_column(Text, nullable=True)
    accommodation_type: Mapped[str | None] = mapped_column(String(50), nullable=True)
    fees: Mapped[float | None] = mapped_column(Float, nullable=True)
    zone: Mapped[str | None] = mapped_column(String(100), nullable=True)
    academic_performance: Mapped[str | None] = mapped_column(Text, nullable=True)
    self_learning: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)


class Alumni(Base):
    __tablename__ = "alumni"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    student_id: Mapped[int | None] = mapped_column(ForeignKey("students.id"), unique=True, nullable=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), unique=True, nullable=True, index=True)
    full_name: Mapped[str] = mapped_column(String(160), default="", nullable=False)
    placed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    current_company: Mapped[str | None] = mapped_column(String(200), nullable=True)
    job_title: Mapped[str | None] = mapped_column(String(150), nullable=True)
    work_location: Mapped[str | None] = mapped_column(String(150), nullable=True)
    phone: Mapped[str | None] = mapped_column(String(20), nullable=True)
    department: Mapped[str | None] = mapped_column(String(150), nullable=True)
    # Legacy columns remain writable for databases with their original NOT NULL constraints.
    placement_status: Mapped[str] = mapped_column(String(50), default="not_placed", nullable=False)
    company_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    job_role: Mapped[str | None] = mapped_column(String(150), nullable=True)
    current_location: Mapped[str | None] = mapped_column(String(150), nullable=True)
    package: Mapped[float | None] = mapped_column(Float, nullable=True)
    batch: Mapped[str | None] = mapped_column(String(80), nullable=True)
    personal_email: Mapped[str | None] = mapped_column(String(160), nullable=True)
    current_city: Mapped[str | None] = mapped_column(String(120), nullable=True)
    linkedin_profile: Mapped[str | None] = mapped_column(String(500), nullable=True)
    career_status: Mapped[str | None] = mapped_column(String(80), nullable=True)
    passing_year: Mapped[str | None] = mapped_column(String(4), nullable=True)
    passing_month: Mapped[str | None] = mapped_column(String(10), nullable=True)
    profile_visibility: Mapped[str] = mapped_column(String(30), default="Private Profile", nullable=False)
    other_ngo_volunteering: Mapped[str | None] = mapped_column(Text, nullable=True)
    extracurricular_activities: Mapped[str | None] = mapped_column(Text, nullable=True)
    event_emcee: Mapped[str | None] = mapped_column(Text, nullable=True)
    volunteering_management: Mapped[str | None] = mapped_column(Text, nullable=True)
    other_programs: Mapped[str | None] = mapped_column(Text, nullable=True)
    community_contributions: Mapped[str | None] = mapped_column(Text, nullable=True)
    profile_photo_data: Mapped[bytes | None] = mapped_column(LargeBinary().with_variant(LONGBLOB(), "mysql"), nullable=True)
    profile_photo_content_type: Mapped[str | None] = mapped_column(String(80), nullable=True)
    profile_photo_filename: Mapped[str | None] = mapped_column(String(180), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)


class AlumniProfessionalProfile(Base):
    __tablename__ = "alumni_professional_profiles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    alumni_id: Mapped[int] = mapped_column(ForeignKey("alumni.id"), unique=True, nullable=False, index=True)
    current_company: Mapped[str | None] = mapped_column(String(200), nullable=True)
    designation: Mapped[str | None] = mapped_column(String(150), nullable=True)
    industry: Mapped[str | None] = mapped_column(String(150), nullable=True)
    years_experience: Mapped[float | None] = mapped_column(Float, nullable=True)
    professional_skills: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    work_location: Mapped[str | None] = mapped_column(String(20), nullable=True)
    previous_company: Mapped[str | None] = mapped_column(String(200), nullable=True)
    previous_job_role: Mapped[str | None] = mapped_column(String(150), nullable=True)
    career_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    github_profile: Mapped[str | None] = mapped_column(String(500), nullable=True)
    portfolio_website: Mapped[str | None] = mapped_column(String(500), nullable=True)
    certifications: Mapped[str | None] = mapped_column(Text, nullable=True)
    professional_achievements: Mapped[str | None] = mapped_column(Text, nullable=True)
    resume_data: Mapped[bytes | None] = mapped_column(LargeBinary().with_variant(LONGBLOB(), "mysql"), nullable=True)
    resume_content_type: Mapped[str | None] = mapped_column(String(80), nullable=True)
    resume_filename: Mapped[str | None] = mapped_column(String(180), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now(), nullable=False)


class AlumniTimelineEvent(Base):
    __tablename__ = "alumni_timeline_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    alumni_id: Mapped[int] = mapped_column(ForeignKey("alumni.id"), nullable=False, index=True)
    event_type: Mapped[str] = mapped_column(String(40), nullable=False)
    title: Mapped[str] = mapped_column(String(180), nullable=False)
    organization: Mapped[str | None] = mapped_column(String(200), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    event_date: Mapped[datetime] = mapped_column(DateTime, nullable=False, index=True)
    visibility: Mapped[str] = mapped_column(String(10), default="Private", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now(), nullable=False)


class AlumniMembership(Base):
    __tablename__ = "alumni_memberships"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), unique=True, nullable=False, index=True)
    alumni_id: Mapped[int | None] = mapped_column(ForeignKey("alumni.id"), unique=True, nullable=True)
    membership_status: Mapped[str] = mapped_column(String(20), default="Pending", nullable=False, index=True)
    full_name: Mapped[str] = mapped_column(String(160), default="", nullable=False)
    batch: Mapped[str] = mapped_column(String(80), default="", nullable=False)
    department: Mapped[str] = mapped_column(String(150), default="", nullable=False)
    passing_year: Mapped[str] = mapped_column(String(4), default="", nullable=False)
    phone: Mapped[str] = mapped_column(String(20), default="", nullable=False)
    personal_email: Mapped[str] = mapped_column(String(160), default="", nullable=False)
    current_city: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    linkedin_profile: Mapped[str] = mapped_column(String(500), default="", nullable=False)
    career_status: Mapped[str] = mapped_column(String(80), default="", nullable=False)
    volunteering_interests: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    career_support_interests: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now(), nullable=False)


class AlumniConversionHistory(Base):
    __tablename__ = "alumni_conversion_history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id"), nullable=False, index=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True, index=True)
    performed_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    action: Mapped[str] = mapped_column(String(40), nullable=False)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)


class InAppNotification(Base):
    __tablename__ = "in_app_notifications"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(180), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    notification_type: Mapped[str] = mapped_column(String(40), default="general", nullable=False)
    link: Mapped[str | None] = mapped_column(String(120), nullable=True)
    read_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)


class AlumniCommunityPost(Base):
    __tablename__ = "alumni_community_posts"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True, index=True)
    alumni_name: Mapped[str] = mapped_column(String(160), default="", nullable=False)
    category: Mapped[str] = mapped_column(String(50), default="Small Win", nullable=False)
    title: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    body: Mapped[str] = mapped_column(Text, default="", nullable=False)
    image_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    visibility: Mapped[str] = mapped_column(String(30), default="Alumni", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now(), nullable=False)
    external_link: Mapped[str | None] = mapped_column(Text, nullable=True)
    achievement_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    moderation_status: Mapped[str] = mapped_column(String(20), default="Visible", server_default="Visible", nullable=False, index=True)
    is_achievement: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0", nullable=False)


class CommunityPostMedia(Base):
    __tablename__ = "community_post_media"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    post_id: Mapped[int] = mapped_column(ForeignKey("alumni_community_posts.id"), nullable=False, index=True)
    file_name: Mapped[str] = mapped_column(String(255), nullable=False)
    content_type: Mapped[str] = mapped_column(String(100), nullable=False)
    file_data: Mapped[bytes] = mapped_column(LargeBinary().with_variant(LONGBLOB(), "mysql"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)


class CommunityReaction(Base):
    __tablename__ = "community_reactions"
    __table_args__ = (UniqueConstraint("post_id", "user_id", "reaction_type", name="uq_community_post_reaction"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    post_id: Mapped[int] = mapped_column(ForeignKey("alumni_community_posts.id"), nullable=False, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    reaction_type: Mapped[str] = mapped_column(String(20), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)


class CommunityComment(Base):
    __tablename__ = "community_comments"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    post_id: Mapped[int] = mapped_column(ForeignKey("alumni_community_posts.id"), nullable=False, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    parent_id: Mapped[int | None] = mapped_column(ForeignKey("community_comments.id"), nullable=True, index=True)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now(), nullable=False)


class AlumniConnection(Base):
    __tablename__ = "alumni_connections"
    __table_args__ = (UniqueConstraint("requester_id", "recipient_id", name="uq_alumni_connection_pair"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    requester_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    recipient_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(20), default="Pending", nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now(), nullable=False)


class CommunityGroup(Base):
    __tablename__ = "community_groups"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(160), unique=True, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    interest_domain: Mapped[str] = mapped_column(String(100), nullable=False)
    visibility: Mapped[str] = mapped_column(String(20), default="Public", nullable=False)
    approval_required: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="Active", nullable=False)
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)


class CommunityGroupMember(Base):
    __tablename__ = "community_group_members"
    __table_args__ = (UniqueConstraint("group_id", "user_id", name="uq_community_group_member"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    group_id: Mapped[int] = mapped_column(ForeignKey("community_groups.id"), nullable=False, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    role: Mapped[str] = mapped_column(String(20), default="Member", nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="Joined", nullable=False)
    joined_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)


class CommunityGroupPost(Base):
    __tablename__ = "community_group_posts"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    group_id: Mapped[int] = mapped_column(ForeignKey("community_groups.id"), nullable=False, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    is_announcement: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)


class CollaborationRequest(Base):
    __tablename__ = "collaboration_requests"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    category: Mapped[str] = mapped_column(String(80), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    required_skills: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    preferred_contact_method: Mapped[str] = mapped_column(String(30), nullable=False)
    visibility: Mapped[str] = mapped_column(String(30), default="Public", nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="Open", nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now(), nullable=False)


class CollaborationResponse(Base):
    __tablename__ = "collaboration_responses"
    __table_args__ = (UniqueConstraint("request_id", "responder_id", name="uq_collaboration_response"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    request_id: Mapped[int] = mapped_column(ForeignKey("collaboration_requests.id"), nullable=False, index=True)
    responder_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    contact_method: Mapped[str | None] = mapped_column(String(30), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)


class CommunityReport(Base):
    __tablename__ = "community_reports"
    __table_args__ = (UniqueConstraint("post_id", "reporter_id", "reason", name="uq_community_post_report"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    post_id: Mapped[int] = mapped_column(ForeignKey("alumni_community_posts.id"), nullable=False, index=True)
    reporter_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    reason: Mapped[str] = mapped_column(String(80), nullable=False)
    details: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="Pending", nullable=False, index=True)
    reviewed_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    resolution_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class CommunityModerationAction(Base):
    __tablename__ = "community_moderation_actions"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    post_id: Mapped[int | None] = mapped_column(ForeignKey("alumni_community_posts.id"), nullable=True, index=True)
    group_id: Mapped[int | None] = mapped_column(ForeignKey("community_groups.id"), nullable=True, index=True)
    actor_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    action: Mapped[str] = mapped_column(String(40), nullable=False)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)


class CommunityNotificationPreference(Base):
    __tablename__ = "community_notification_preferences"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), unique=True, nullable=False)
    reactions: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    comments: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    connections: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    groups: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    collaboration: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now(), nullable=False)


class AlumniSpecialTeam(Base):
    __tablename__ = "alumni_special_teams"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(180), unique=True, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    objectives: Mapped[str | None] = mapped_column(Text, nullable=True)
    coordinator_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True, index=True)
    required_skills: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    eligibility: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    opportunities: Mapped[str | None] = mapped_column(Text, nullable=True)
    participation_guidelines: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="Active", nullable=False)
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now(), nullable=False)


class SpecialTeamMember(Base):
    __tablename__ = "special_team_members"
    __table_args__ = (UniqueConstraint("team_id", "user_id", name="uq_special_team_member"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    team_id: Mapped[int] = mapped_column(ForeignKey("alumni_special_teams.id"), nullable=False, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    role: Mapped[str] = mapped_column(String(100), default="Member", nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="Active", nullable=False)
    joined_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)


class SpecialTeamApplication(Base):
    __tablename__ = "special_team_applications"
    __table_args__ = (UniqueConstraint("team_id", "user_id", name="uq_special_team_application"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    team_id: Mapped[int] = mapped_column(ForeignKey("alumni_special_teams.id"), nullable=False, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    preferred_role: Mapped[str] = mapped_column(String(100), nullable=False)
    skills: Mapped[str] = mapped_column(Text, nullable=False)
    motivation: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="Pending", nullable=False, index=True)
    review_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    reviewed_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now(), nullable=False)


class ContributionRecord(Base):
    __tablename__ = "contribution_records"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    reference_code: Mapped[str] = mapped_column(String(40), unique=True, index=True, nullable=False)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    team_id: Mapped[int | None] = mapped_column(ForeignKey("alumni_special_teams.id"), nullable=True, index=True)
    event_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    contribution_type: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(180), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    activity_date: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="Draft", nullable=False, index=True)
    location: Mapped[str | None] = mapped_column(String(255), nullable=True)
    gps_coordinates: Mapped[str | None] = mapped_column(String(100), nullable=True)
    organization: Mapped[str | None] = mapped_column(String(180), nullable=True)
    participants: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    tree_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    students_reached: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    volunteers_participated: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    hours_contributed: Mapped[float | None] = mapped_column(Float, nullable=True)
    supporting_links: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    details: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    verifier_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    verification_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    verified_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now(), nullable=False)


class ContributionEvidence(Base):
    __tablename__ = "contribution_evidence"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    contribution_id: Mapped[int] = mapped_column(ForeignKey("contribution_records.id"), nullable=False, index=True)
    file_name: Mapped[str] = mapped_column(String(255), nullable=False)
    content_type: Mapped[str] = mapped_column(String(100), nullable=False)
    file_data: Mapped[bytes] = mapped_column(LargeBinary().with_variant(LONGBLOB(), "mysql"), nullable=False)
    uploaded_by: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)


class ContributionAudit(Base):
    __tablename__ = "contribution_audit"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    contribution_id: Mapped[int] = mapped_column(ForeignKey("contribution_records.id"), nullable=False, index=True)
    actor_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    action: Mapped[str] = mapped_column(String(40), nullable=False)
    status: Mapped[str] = mapped_column(String(30), nullable=False)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)


class CommunityEvent(Base):
    __tablename__ = "community_events"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    title: Mapped[str] = mapped_column(String(180), nullable=False)
    event_type: Mapped[str] = mapped_column(String(80), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    event_date: Mapped[date] = mapped_column(Date, nullable=False)
    start_time: Mapped[str | None] = mapped_column(String(20), nullable=True)
    end_time: Mapped[str | None] = mapped_column(String(20), nullable=True)
    venue: Mapped[str | None] = mapped_column(String(255), nullable=True)
    participation_mode: Mapped[str] = mapped_column(String(20), default="Offline", nullable=False)
    eligibility: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    max_participants: Mapped[int | None] = mapped_column(Integer, nullable=True)
    registration_deadline: Mapped[date | None] = mapped_column(Date, nullable=True)
    organizer: Mapped[str] = mapped_column(String(180), nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="Draft", nullable=False)
    supporting_material: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now(), nullable=False)


class EventRegistration(Base):
    __tablename__ = "event_registrations"
    __table_args__ = (UniqueConstraint("event_id", "user_id", name="uq_event_registration"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    event_id: Mapped[int] = mapped_column(ForeignKey("community_events.id"), nullable=False, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(30), default="Registered", nullable=False)
    attendance_status: Mapped[str] = mapped_column(String(30), default="Not Marked", nullable=False)
    feedback: Mapped[str | None] = mapped_column(Text, nullable=True)
    evidence_contribution_id: Mapped[int | None] = mapped_column(ForeignKey("contribution_records.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now(), nullable=False)


class ContributionCertificate(Base):
    __tablename__ = "contribution_certificates"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    certificate_number: Mapped[str] = mapped_column(String(40), unique=True, index=True, nullable=False)
    contribution_id: Mapped[int] = mapped_column(ForeignKey("contribution_records.id"), nullable=False, unique=True, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    template_name: Mapped[str] = mapped_column(String(80), default="Maatram Official", nullable=False)
    certificate_pdf: Mapped[bytes | None] = mapped_column(LargeBinary().with_variant(LONGBLOB(), "mysql"), nullable=True)
    qr_payload: Mapped[str] = mapped_column(String(500), nullable=False)
    issued_by: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    issued_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="Issued", nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    revoked_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    revoke_note: Mapped[str | None] = mapped_column(Text, nullable=True)


class CertificateVerificationLog(Base):
    __tablename__ = "certificate_verification_logs"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    certificate_id: Mapped[int] = mapped_column(ForeignKey("contribution_certificates.id"), nullable=False, index=True)
    verified_ip_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    user_agent: Mapped[str | None] = mapped_column(String(255), nullable=True)
    result: Mapped[str] = mapped_column(String(30), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)


class AlumniJobOpportunity(Base):
    __tablename__ = "alumni_job_opportunities"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True, index=True)
    posted_by: Mapped[str] = mapped_column(String(160), default="", nullable=False)
    company: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    role: Mapped[str] = mapped_column(String(180), default="", nullable=False)
    location: Mapped[str] = mapped_column(String(180), default="", nullable=False)
    experience: Mapped[str] = mapped_column(String(80), default="Any", nullable=False)
    skills: Mapped[str | None] = mapped_column(Text, nullable=True)
    deadline: Mapped[str | None] = mapped_column(String(30), nullable=True)
    apply_link: Mapped[str | None] = mapped_column(Text, nullable=True)
    referral: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)


class AlumniHelpRequest(Base):
    __tablename__ = "alumni_help_requests"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True, index=True)
    alumni_name: Mapped[str] = mapped_column(String(160), default="", nullable=False)
    category: Mapped[str] = mapped_column(String(80), default="Career Guidance", nullable=False)
    message: Mapped[str] = mapped_column(Text, default="", nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="Open", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)


class AlumniCareerDevelopment(Base):
    __tablename__ = "alumni_career_development"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    alumni_id: Mapped[int] = mapped_column(ForeignKey("alumni.id"), unique=True, nullable=False, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), unique=True, nullable=False, index=True)
    career_goals: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    current_career_status: Mapped[str | None] = mapped_column(String(80), nullable=True)
    current_job_education_status: Mapped[str | None] = mapped_column(String(180), nullable=True)
    current_domain: Mapped[str | None] = mapped_column(String(150), nullable=True)
    target_domain: Mapped[str | None] = mapped_column(String(150), nullable=True)
    current_designation: Mapped[str | None] = mapped_column(String(150), nullable=True)
    target_designation: Mapped[str | None] = mapped_column(String(150), nullable=True)
    current_company_institution: Mapped[str | None] = mapped_column(String(200), nullable=True)
    preferred_companies: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    preferred_job_roles: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    preferred_work_location: Mapped[str | None] = mapped_column(String(180), nullable=True)
    work_mode_preference: Mapped[str | None] = mapped_column(String(20), nullable=True)
    expected_salary_range: Mapped[str | None] = mapped_column(String(120), nullable=True)
    skills_to_improve: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    technologies_to_learn: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    certifications_planned: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    higher_studies_preferences: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    study_abroad_countries: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    business_startup_interests: Mapped[str | None] = mapped_column(Text, nullable=True)
    career_challenges: Mapped[str | None] = mapped_column(Text, nullable=True)
    guidance_or_mentorship_needed: Mapped[str | None] = mapped_column(Text, nullable=True)
    preferred_contact_method: Mapped[str | None] = mapped_column(String(30), nullable=True)
    profile_visibility: Mapped[str] = mapped_column(String(40), default="Private Profile", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now(), nullable=False)


class AlumniCareerSkillPlan(Base):
    __tablename__ = "alumni_career_skill_plans"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    skill_name: Mapped[str] = mapped_column(String(120), nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="Planned", nullable=False, index=True)
    target_completion_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    resource_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    progress_percent: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    certificate_data: Mapped[bytes | None] = mapped_column(LargeBinary().with_variant(LONGBLOB(), "mysql"), nullable=True)
    certificate_content_type: Mapped[str | None] = mapped_column(String(80), nullable=True)
    certificate_filename: Mapped[str | None] = mapped_column(String(180), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now(), nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class CareerGuidanceRequest(Base):
    __tablename__ = "career_guidance_requests"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    requester_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    preferred_mentor_domain: Mapped[str] = mapped_column(String(150), nullable=False)
    guidance_type: Mapped[str] = mapped_column(String(50), nullable=False)
    availability: Mapped[str] = mapped_column(String(500), nullable=False)
    problem_description: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="Pending", nullable=False, index=True)
    mentor_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True, index=True)
    meeting_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now(), nullable=False)


class CareerMentorAssignment(Base):
    __tablename__ = "career_mentor_assignments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    request_id: Mapped[int] = mapped_column(ForeignKey("career_guidance_requests.id"), nullable=False, index=True)
    mentor_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    assigned_by: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    assignment_note: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    assigned_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)


class CareerGuidanceHistory(Base):
    __tablename__ = "career_guidance_history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    request_id: Mapped[int] = mapped_column(ForeignKey("career_guidance_requests.id"), nullable=False, index=True)
    performed_by: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    action: Mapped[str] = mapped_column(String(40), nullable=False)
    status: Mapped[str] = mapped_column(String(30), nullable=False)
    note: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)


class CareerOpportunity(Base):
    __tablename__ = "career_opportunities"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(180), nullable=False)
    opportunity_type: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    company_organization: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    required_skills: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    eligibility: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    location: Mapped[str] = mapped_column(String(180), nullable=False)
    work_mode: Mapped[str] = mapped_column(String(20), nullable=False)
    experience_requirement: Mapped[str | None] = mapped_column(String(180), nullable=True)
    application_deadline: Mapped[date | None] = mapped_column(Date, nullable=True, index=True)
    external_application_url: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    contact_information: Mapped[str | None] = mapped_column(String(500), nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="Pending Approval", nullable=False, index=True)
    published_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now(), nullable=False)


class CareerSavedOpportunity(Base):
    __tablename__ = "career_saved_opportunities"
    __table_args__ = (
        UniqueConstraint("user_id", "opportunity_id", name="uq_career_saved_opportunity_user"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    opportunity_id: Mapped[int] = mapped_column(ForeignKey("career_opportunities.id"), nullable=False, index=True)
    saved_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)


class CareerOpportunityApplication(Base):
    __tablename__ = "career_opportunity_applications"
    __table_args__ = (
        UniqueConstraint("user_id", "opportunity_id", name="uq_career_application_user"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    opportunity_id: Mapped[int] = mapped_column(ForeignKey("career_opportunities.id"), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(30), default="Interested", nullable=False, index=True)
    notes: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now(), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)


class CareerOpportunityReport(Base):
    __tablename__ = "career_opportunity_reports"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    opportunity_id: Mapped[int] = mapped_column(ForeignKey("career_opportunities.id"), nullable=False, index=True)
    reported_by: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    reason: Mapped[str] = mapped_column(String(100), nullable=False)
    details: Mapped[str | None] = mapped_column(String(1500), nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="Pending", nullable=False, index=True)
    resolution_note: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    resolved_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class CareerAnnouncement(Base):
    __tablename__ = "career_announcements"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(180), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    link: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)


class ZoneInformation(Base):
    __tablename__ = "zone_information"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    zone_name: Mapped[str] = mapped_column(String(100), default="", nullable=False, index=True)
    sender_name: Mapped[str | None] = mapped_column(String(160), nullable=True)
    sender_role: Mapped[str | None] = mapped_column(String(100), nullable=True)
    title: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    message: Mapped[str | None] = mapped_column(Text, nullable=True)
    link: Mapped[str | None] = mapped_column(Text, nullable=True)
    attachment_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    attachment_data: Mapped[str | None] = mapped_column(LargeText, nullable=True)
    zone_incharge: Mapped[str | None] = mapped_column(String(160), nullable=True)
    contact_number: Mapped[str | None] = mapped_column(String(20), nullable=True)
    district: Mapped[str | None] = mapped_column(String(100), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)


class StudentFeedback(Base):
    __tablename__ = "student_feedback"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id"), nullable=False)
    student_name: Mapped[str] = mapped_column(String(160), default="", nullable=False)
    zone_name: Mapped[str | None] = mapped_column(String(100), nullable=True, index=True)
    message: Mapped[str] = mapped_column(Text, default="", nullable=False)
    feedback_type: Mapped[str] = mapped_column(String(100), default="general", nullable=False)
    feedback: Mapped[str] = mapped_column(Text, default="", nullable=False)
    rating: Mapped[int | None] = mapped_column(Integer, nullable=True)
    submitted_by: Mapped[str | None] = mapped_column(String(160), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)


class AlumniProject(Base):
    __tablename__ = "alumni_projects"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    project_type: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    alumni_user_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    alumni_name: Mapped[str] = mapped_column(String(160), default="", nullable=False)
    activity_date: Mapped[str | None] = mapped_column(String(30), nullable=True)
    activity_time: Mapped[str | None] = mapped_column(String(30), nullable=True)
    place: Mapped[str | None] = mapped_column(String(255), nullable=True)
    latitude: Mapped[str | None] = mapped_column(String(40), nullable=True)
    longitude: Mapped[str | None] = mapped_column(String(40), nullable=True)
    details: Mapped[str | None] = mapped_column(LargeText, nullable=True)
    participant_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    photo_data: Mapped[str | None] = mapped_column(LargeText, nullable=True)
    photo_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)


class AlumniAvailability(Base):
    __tablename__ = "alumni_availability"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    alumni_user_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    alumni_name: Mapped[str] = mapped_column(String(160), default="", nullable=False)
    skill_area: Mapped[str] = mapped_column(String(160), default="", nullable=False)
    available_for: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    availability_status: Mapped[str] = mapped_column(String(40), default="Available", nullable=False)
    available_from: Mapped[str | None] = mapped_column(String(30), nullable=True)
    contact_email: Mapped[str | None] = mapped_column(String(160), nullable=True)
    contact_phone: Mapped[str | None] = mapped_column(String(30), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)


class AlumniVolunteerProfile(Base):
    __tablename__ = "alumni_volunteer_profiles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    alumni_id: Mapped[int] = mapped_column(ForeignKey("alumni.id"), unique=True, nullable=False, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), unique=True, nullable=False, index=True)
    interests: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    other_interest: Mapped[str | None] = mapped_column(String(500), nullable=True)
    availability: Mapped[str] = mapped_column(String(30), default="When Needed", nullable=False)
    preferred_days: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    preferred_time: Mapped[str | None] = mapped_column(String(120), nullable=True)
    available_hours: Mapped[float | None] = mapped_column(Float, nullable=True)
    preferred_location: Mapped[str | None] = mapped_column(String(160), nullable=True)
    participation_mode: Mapped[str] = mapped_column(String(20), default="Both", nullable=False)
    contribution_description: Mapped[str | None] = mapped_column(Text, nullable=True)
    registered_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now(), nullable=False)


class AlumniVolunteerOpportunity(Base):
    __tablename__ = "alumni_volunteer_opportunities"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    title: Mapped[str] = mapped_column(String(180), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    project_name: Mapped[str] = mapped_column(String(180), nullable=False)
    category: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    required_skills: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    location: Mapped[str] = mapped_column(String(180), nullable=False)
    participation_mode: Mapped[str] = mapped_column(String(20), nullable=False)
    required_volunteers: Mapped[int] = mapped_column(Integer, nullable=False)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    registration_deadline: Mapped[date] = mapped_column(Date, nullable=False)
    contact_person: Mapped[str] = mapped_column(String(160), nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="Open", nullable=False, index=True)
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now(), nullable=False)


class AlumniVolunteerRegistration(Base):
    __tablename__ = "alumni_volunteer_registrations"
    __table_args__ = (
        UniqueConstraint("opportunity_id", "user_id", name="uq_volunteer_registration_opportunity_user"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    opportunity_id: Mapped[int] = mapped_column(ForeignKey("alumni_volunteer_opportunities.id"), nullable=False, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(20), default="Pending", nullable=False, index=True)
    decision_note: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    reviewed_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    registered_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now(), nullable=False)


class AlumniVolunteerContribution(Base):
    __tablename__ = "alumni_volunteer_contributions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    opportunity_id: Mapped[int | None] = mapped_column(ForeignKey("alumni_volunteer_opportunities.id"), nullable=True, index=True)
    title: Mapped[str] = mapped_column(String(180), nullable=False)
    category: Mapped[str] = mapped_column(String(80), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    contribution_date: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="Pending", nullable=False, index=True)
    verification_note: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    verified_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)


class AlumniVolunteerBadge(Base):
    __tablename__ = "alumni_volunteer_badges"
    __table_args__ = (
        UniqueConstraint("user_id", "badge_type", name="uq_volunteer_badge_user_type"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    badge_type: Mapped[str] = mapped_column(String(50), nullable=False)
    contribution_id: Mapped[int | None] = mapped_column(ForeignKey("alumni_volunteer_contributions.id"), nullable=True)
    awarded_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    earned_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)


class WorkbookRecord(Base):
    __tablename__ = "workbook_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    source_sheet: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    external_id: Mapped[str] = mapped_column(String(80), nullable=False)
    zone: Mapped[str | None] = mapped_column(String(100), nullable=True)
    payload_json: Mapped[str] = mapped_column(LargeText, nullable=False)
