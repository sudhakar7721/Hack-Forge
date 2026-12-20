import re
from datetime import date
from typing import Literal, Optional
from urllib.parse import urlparse
from pydantic import BaseModel, ConfigDict, Field, field_validator

from .account_utils import normalize_username


def valid_https_url(value: str) -> bool:
    if any(character.isspace() for character in value):
        return False
    try:
        parsed = urlparse(value)
        parsed.port
    except ValueError:
        return False
    return (
        parsed.scheme.lower() == "https"
        and bool(parsed.hostname)
        and parsed.username is None
        and parsed.password is None
    )


COMMUNITY_POST_CATEGORIES = (
    "Career Achievement", "Small Win", "New Job", "Promotion", "Certification",
    "Course Completion", "Project Launch", "Startup Update", "Business Achievement",
    "Technical Learning", "Volunteering Contribution", "Maatram Community Activity",
    "Career Advice", "Inspirational Story", "Help and Collaboration",
)


class CommunityPostIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    title: str = Field(default="", max_length=200)
    body: str = Field(min_length=1, max_length=5000)
    category: str = Field(default="Small Win", max_length=80)
    external_link: str = Field(default="", max_length=500)
    visibility: Literal["Alumni", "Public", "Private"] = "Alumni"
    achievement_date: date | None = None
    is_achievement: bool = False

    @field_validator("category")
    @classmethod
    def validate_category(cls, value: str) -> str:
        if value not in COMMUNITY_POST_CATEGORIES:
            raise ValueError("Choose a valid community post category")
        return value

    @field_validator("title", "body")
    @classmethod
    def strip_post_text(cls, value: str) -> str:
        value = value.strip()
        if not value and cls is not CommunityPostIn:
            raise ValueError("Post text cannot be blank")
        return value

    @field_validator("external_link")
    @classmethod
    def validate_external_link(cls, value: str) -> str:
        value = value.strip()
        if value and not valid_https_url(value):
            raise ValueError("External links must use HTTPS")
        return value


class CommunityReactionIn(BaseModel):
    reaction_type: Literal["Celebrate", "Support", "Inspire", "Appreciate", "Like"]


class CommunityCommentIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    body: str = Field(min_length=1, max_length=2000)
    parent_id: int | None = Field(default=None, ge=1)

    @field_validator("body")
    @classmethod
    def validate_comment(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Comment cannot be blank")
        return value


class CommunityConnectionIn(BaseModel):
    recipient_id: int = Field(ge=1)


class CommunityConnectionStatusIn(BaseModel):
    status: Literal["Accepted", "Rejected", "Cancelled"]


class CommunityGroupIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    name: str = Field(min_length=2, max_length=160)
    description: str = Field(min_length=1, max_length=3000)
    interest_domain: str = Field(min_length=2, max_length=100)
    visibility: Literal["Public", "Private"] = "Public"
    approval_required: bool = False


class CommunityGroupPostIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    title: str = Field(default="", max_length=200)
    body: str = Field(min_length=1, max_length=5000)
    is_announcement: bool = False


class CollaborationRequestIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    title: str = Field(min_length=1, max_length=200)
    category: Literal[
        "Career Guidance", "Resume Review", "Interview Preparation", "Job Referrals",
        "Technical Support", "Project Collaboration", "Business Collaboration",
        "Startup Mentorship", "Higher Studies Guidance", "Learning Resources",
    ]
    description: str = Field(min_length=1, max_length=5000)
    required_skills: list[str] = Field(default_factory=list, max_length=30)
    preferred_contact_method: Literal["In-app", "Email", "Phone", "LinkedIn"] = "In-app"
    visibility: Literal["Public", "Connections", "Private"] = "Public"


class CollaborationResponseIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    message: str = Field(min_length=1, max_length=3000)
    contact_method: Literal["In-app", "Email", "Phone", "LinkedIn"] | None = None


class CollaborationStatusIn(BaseModel):
    status: Literal["Open", "In Progress", "Resolved", "Closed"]


class CommunityReportIn(BaseModel):
    reason: Literal[
        "Spam", "Harassment", "False or Misleading Information",
        "Inappropriate Content", "Scam or Fraud", "Other",
    ]
    details: str = Field(default="", max_length=1500)


class CommunityModerationIn(BaseModel):
    action: Literal["Hide", "Restore", "Remove"]
    note: str = Field(default="", max_length=1000)


class CommunityNotificationPreferenceIn(BaseModel):
    reactions: bool = True
    comments: bool = True
    connections: bool = True
    groups: bool = True
    collaboration: bool = True


class SpecialTeamIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    name: str = Field(min_length=2, max_length=180)
    description: str = Field(min_length=1, max_length=5000)
    objectives: str = Field(default="", max_length=5000)
    coordinator_id: int | None = Field(default=None, ge=1)
    required_skills: list[str] = Field(default_factory=list, max_length=30)
    eligibility: str = Field(default="", max_length=1000)
    opportunities: str = Field(default="", max_length=5000)
    participation_guidelines: str = Field(default="", max_length=5000)
    status: Literal["Active", "Inactive", "Archived"] = "Active"


class SpecialTeamApplicationIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    preferred_role: str = Field(min_length=1, max_length=100)
    skills: str = Field(min_length=1, max_length=3000)
    motivation: str = Field(min_length=1, max_length=5000)


class SpecialTeamApplicationDecisionIn(BaseModel):
    status: Literal["Under Review", "Approved", "Rejected", "Waitlisted"]
    role: str = Field(default="Member", max_length=100)
    review_note: str = Field(default="", max_length=1000)


class ContributionIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    contribution_type: Literal[
        "Tree Plantation", "School Visit", "Koodukal / Sittu Kuruvi",
        "Technical Contribution", "Event Participation", "Community Contribution",
    ]
    title: str = Field(min_length=1, max_length=180)
    description: str = Field(min_length=1, max_length=5000)
    activity_date: date
    team_id: int | None = Field(default=None, ge=1)
    event_id: int | None = Field(default=None, ge=1)
    location: str = Field(default="", max_length=255)
    gps_coordinates: str = Field(default="", max_length=100)
    organization: str = Field(default="", max_length=180)
    participants: list[str] = Field(default_factory=list, max_length=200)
    tree_count: int = Field(default=0, ge=0, le=1000000)
    students_reached: int = Field(default=0, ge=0, le=1000000)
    volunteers_participated: int = Field(default=0, ge=0, le=100000)
    hours_contributed: float | None = Field(default=None, ge=0, le=1000)
    supporting_links: list[str] = Field(default_factory=list, max_length=20)
    details: dict = Field(default_factory=dict)

    @field_validator("supporting_links")
    @classmethod
    def validate_supporting_links(cls, values: list[str]) -> list[str]:
        cleaned = [value.strip() for value in values if value.strip()]
        if any(not valid_https_url(value) for value in cleaned):
            raise ValueError("Supporting links must use HTTPS")
        return cleaned


class ContributionSubmitIn(BaseModel):
    status: Literal["Submitted"]


class ContributionVerificationIn(BaseModel):
    status: Literal["Under Review", "Verified", "Rejected", "Needs Correction"]
    verification_note: str = Field(min_length=1, max_length=3000)
    verifier_id: int | None = Field(default=None, ge=1)


class CommunityEventIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    title: str = Field(min_length=1, max_length=180)
    event_type: str = Field(min_length=1, max_length=80)
    description: str = Field(min_length=1, max_length=5000)
    event_date: date
    start_time: str = Field(default="", max_length=20)
    end_time: str = Field(default="", max_length=20)
    venue: str = Field(default="", max_length=255)
    participation_mode: Literal["Online", "Offline", "Hybrid"] = "Offline"
    eligibility: str = Field(default="", max_length=1000)
    max_participants: int | None = Field(default=None, ge=1, le=100000)
    registration_deadline: date | None = None
    organizer: str = Field(min_length=1, max_length=180)
    status: Literal["Draft", "Published", "Registration Open", "Registration Closed", "Completed", "Cancelled"] = "Draft"
    supporting_material: str = Field(default="", max_length=5000)


class EventFeedbackIn(BaseModel):
    feedback: str = Field(min_length=1, max_length=3000)
    attendance_status: Literal["Attended", "Not Attended", "Partial"] = "Attended"


class CertificateIssueIn(BaseModel):
    template_name: str = Field(default="Maatram Official", max_length=80)


class CertificateRevokeIn(BaseModel):
    revoke_note: str = Field(min_length=1, max_length=1000)


class LoginIn(BaseModel):
    username: str
    password: str
    role: Optional[str] = None

    @field_validator("username")
    @classmethod
    def normalize_login_username(cls, value: str) -> str:
        return normalize_username(value)


class RegisterIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    full_name: str = Field(min_length=1, max_length=160)
    username: str = Field(min_length=3, max_length=100)
    email: str = Field(min_length=3, max_length=160)
    phone: str = Field(min_length=8, max_length=20)
    password: str = Field(min_length=8, max_length=72)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", value):
            raise ValueError("Enter a valid email address")
        return value.lower()

    @field_validator("username")
    @classmethod
    def validate_username(cls, value: str) -> str:
        return normalize_username(value)

    @field_validator("password")
    @classmethod
    def validate_password_length(cls, value: str) -> str:
        if len(value.encode("utf-8")) > 72:
            raise ValueError("Password must not exceed 72 UTF-8 bytes")
        return value


class StudentIn(BaseModel):
    model_config = ConfigDict(extra="ignore")
    full_name: str = Field(default="", max_length=160)
    age: Optional[int] = None
    dob: str = ""
    phone: str = ""
    email: str = ""
    parent_name: str = ""
    address: str = ""
    blood_group: str = ""
    previous_school: str = ""
    tenth_mark: Optional[float] = None
    tenth_percentage: Optional[float] = None
    twelfth_mark: Optional[float] = None
    twelfth_percentage: Optional[float] = None
    higher_secondary_group: str = ""
    applied_domain: str = ""
    application_number: str = ""
    application_details: str = ""
    tele_verification_comment: str = ""
    physical_verification_comment: str = ""
    application_status: str = "Waiting List"
    admission_date: str = ""
    college: str = ""
    course: str = ""
    academic_year: str = ""
    residence_type: str = ""
    fees_details: str = ""
    anchor_name: str = ""
    mentor_name: str = ""
    zone_incharge: str = ""
    academic_details: str = ""
    self_learning_details: str = ""
    activities: str = ""
    pv_volunteering: str = ""
    tv_volunteering: str = ""
    school_visits: str = ""
    other_volunteering: str = ""
    registration_number: str = ""
    department: str = ""
    passed_out_year: str = ""
    passing_month: str = ""
    course_completion_status: Literal["Not Started", "In Progress", "Completed"] = "In Progress"
    course_completion_verified: bool = False
    alumni_conversion_status: Literal["Pending", "Approved", "Rejected", "Converted"] = "Pending"
    semester_details: str = ""
    current_cgpa: str = ""
    completed_courses: str = ""
    certificate_files: str = "[]"
    internship_details: str = ""
    skills: str = ""
    resume_url: str = ""
    project_details: str = ""
    linkedin_url: str = ""
    github_url: str = ""
    volunteering_details: str = ""
    zone_name: str = ""
    spoc_name: str = ""


class AlumniIn(BaseModel):
    model_config = ConfigDict(extra="ignore")
    full_name: str = ""
    placed: bool = False
    current_company: str = ""
    job_title: str = ""
    work_location: str = ""
    student_id: Optional[int] = None


class CourseCompletionIn(BaseModel):
    course: str = Field(min_length=1, max_length=150)
    department: str = Field(default="", max_length=150)
    course_completion_status: Literal["Not Started", "In Progress", "Completed"]
    passed_out_year: str = Field(default="", max_length=4, validate_default=True)
    passing_month: Literal["April", "September"] | None = Field(default=None, validate_default=True)

    @field_validator("course", "department")
    @classmethod
    def trim_course_details(cls, value: str, info):
        value = value.strip()
        if info.field_name == "course" and not value:
            raise ValueError("Course name is required")
        return value

    @field_validator("passed_out_year")
    @classmethod
    def validate_passing_year(cls, value: str) -> str:
        if value and (not value.isdigit() or not 1900 <= int(value) <= 2100):
            raise ValueError("Year of passing must be between 1900 and 2100")
        return value

    @field_validator("passing_month")
    @classmethod
    def require_passing_details_for_completion(cls, value: str | None, info):
        if info.data.get("course_completion_status") == "Completed" and value is None:
            raise ValueError("Select April or September as the month of passing")
        return value

    @field_validator("passed_out_year")
    @classmethod
    def require_year_for_completion(cls, value: str, info):
        if info.data.get("course_completion_status") == "Completed" and not value:
            raise ValueError("Year of passing is required when the course is completed")
        return value


class ConversionDecisionIn(BaseModel):
    decision: Literal["Approved", "Rejected"]
    note: str = Field(default="", max_length=1000)


class AlumniOnboardingIn(BaseModel):
    full_name: str = Field(min_length=1, max_length=160)
    batch: str = Field(min_length=1, max_length=80)
    department: str = Field(min_length=1, max_length=150)
    passing_year: int = Field(ge=1900, le=2100)
    phone: str = Field(min_length=8, max_length=20)
    personal_email: str = Field(min_length=3, max_length=160)
    current_city: str = Field(min_length=1, max_length=120)
    linkedin_profile: str = Field(default="", max_length=500)
    career_status: Literal[
        "Employed", "Self-employed", "Studying", "Seeking opportunities", "Other",
        "Working", "Higher Studies", "Business", "Preparing for Opportunities", "Seeking Job",
    ]

    @field_validator("personal_email")
    @classmethod
    def validate_personal_email(cls, value: str) -> str:
        value = value.strip().lower()
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", value):
            raise ValueError("Enter a valid personal email address")
        return value

    @field_validator("linkedin_profile")
    @classmethod
    def validate_linkedin_profile(cls, value: str) -> str:
        value = value.strip()
        if value and not re.fullmatch(r"https://(www\.)?linkedin\.com/.*", value, re.IGNORECASE):
            raise ValueError("Enter a valid https://www.linkedin.com profile URL")
        return value

    @field_validator("full_name", "batch", "department", "phone", "current_city")
    @classmethod
    def strip_required_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("This field cannot be blank")
        return value

    @field_validator("phone")
    @classmethod
    def validate_phone_characters(cls, value: str) -> str:
        if not re.fullmatch(r"[+0-9()\-\s]{8,20}", value):
            raise ValueError("Enter a valid phone number")
        if sum(character.isdigit() for character in value) < 8:
            raise ValueError("Phone number must contain at least 8 digits")
        return value


ALUMNI_VOLUNTEERING_INTERESTS = (
    "Mentoring juniors",
    "Guest speaking",
    "Mock interviews",
    "Resume reviews",
    "Placement training",
    "Event volunteering",
    "Maatram projects",
    "Community development",
    "One-to-one mentoring",
    "Fundraising",
)

ALUMNI_CAREER_SUPPORT_INTERESTS = (
    "Job referrals",
    "Career guidance",
    "Resume reviews",
    "Mock interviews",
    "Upskilling",
    "Higher studies",
    "Business mentoring",
    "Professional networking",
)


class AlumniMembershipIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    full_name: str = Field(min_length=1, max_length=160)
    batch: str = Field(min_length=1, max_length=80)
    department: str = Field(min_length=1, max_length=150)
    passing_year: int = Field(ge=1900, le=2100)
    phone: str = Field(min_length=8, max_length=20)
    personal_email: str = Field(min_length=3, max_length=160)
    current_city: str = Field(min_length=1, max_length=120)
    linkedin_profile: str = Field(default="", max_length=500)
    career_status: Literal[
        "Employed", "Self-employed", "Studying", "Seeking opportunities", "Other",
        "Working", "Higher Studies", "Business", "Preparing for Opportunities", "Seeking Job",
    ]
    volunteering_interests: list[str] = Field(default_factory=list, max_length=10)
    career_support_interests: list[str] = Field(default_factory=list, max_length=8)

    @field_validator("personal_email")
    @classmethod
    def validate_personal_email(cls, value: str) -> str:
        value = value.strip().lower()
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", value):
            raise ValueError("Enter a valid personal email address")
        return value

    @field_validator("linkedin_profile")
    @classmethod
    def validate_membership_linkedin_profile(cls, value: str) -> str:
        value = value.strip()
        if value and not re.fullmatch(r"https://(www\.)?linkedin\.com/.*", value, re.IGNORECASE):
            raise ValueError("Enter a valid https://www.linkedin.com profile URL")
        return value

    @field_validator("full_name", "batch", "department", "current_city")
    @classmethod
    def require_membership_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("This field cannot be blank")
        return value

    @field_validator("phone")
    @classmethod
    def validate_membership_phone(cls, value: str) -> str:
        if not re.fullmatch(r"[+0-9()\-\s]{8,20}", value):
            raise ValueError("Enter a valid phone number")
        if sum(character.isdigit() for character in value) < 8:
            raise ValueError("Phone number must contain at least 8 digits")
        return value

    @field_validator("volunteering_interests")
    @classmethod
    def validate_volunteering_interests(cls, values: list[str]) -> list[str]:
        if len(values) != len(set(values)) or any(value not in ALUMNI_VOLUNTEERING_INTERESTS for value in values):
            raise ValueError("Choose valid, non-duplicate volunteering interests")
        return values

    @field_validator("career_support_interests")
    @classmethod
    def validate_career_support_interests(cls, values: list[str]) -> list[str]:
        if len(values) != len(set(values)) or any(value not in ALUMNI_CAREER_SUPPORT_INTERESTS for value in values):
            raise ValueError("Choose valid, non-duplicate career support interests")
        return values


class AlumniMembershipStatusIn(BaseModel):
    membership_status: Literal["Not Joined", "Pending", "Active"]


ALUMNI_VOLUNTEERING_AREAS = (
    "Mentoring Juniors",
    "Mock Interviews",
    "Resume Review",
    "Guest Lecture",
    "Technical Workshop",
    "Event Organizing",
    "Placement Support",
    "Job Referrals",
    "Fundraising",
    "Sponsorship",
    "Student Career Guidance",
    "Project Management",
    "Community Development",
    "School Visit Programs",
    "Special Maatram Projects",
    "Other Volunteering Activities",
)

VOLUNTEER_BADGE_TYPES = (
    "Registered Volunteer",
    "Active Volunteer",
    "Mentor",
    "Placement Supporter",
    "Guest Speaker",
    "Event Contributor",
    "Special Project Contributor",
    "Community Champion",
)

VERIFIABLE_VOLUNTEER_BADGES = VOLUNTEER_BADGE_TYPES[1:]


class AlumniVolunteerProfileIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    interests: list[str] = Field(default_factory=list, max_length=16)
    other_interest: str = Field(default="", max_length=500)
    availability: Literal["Weekly", "Monthly", "Quarterly", "Yearly", "When Needed"] = "When Needed"
    preferred_days: list[Literal[
        "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday",
    ]] = Field(default_factory=list, max_length=7)
    preferred_time: str = Field(default="", max_length=120)
    available_hours: float | None = Field(default=None, ge=0, le=168)
    preferred_location: str = Field(default="", max_length=160)
    participation_mode: Literal["Online", "Offline", "Both"] = "Both"
    contribution_description: str = Field(default="", max_length=2000)

    @field_validator("interests")
    @classmethod
    def validate_volunteer_interests(cls, values: list[str]) -> list[str]:
        if len(values) != len(set(values)) or any(value not in ALUMNI_VOLUNTEERING_AREAS for value in values):
            raise ValueError("Choose valid, non-duplicate volunteering areas")
        return values

    @field_validator("preferred_days")
    @classmethod
    def validate_preferred_days(cls, values: list[str]) -> list[str]:
        if len(values) != len(set(values)):
            raise ValueError("Preferred days must not contain duplicates")
        return values

    @field_validator("other_interest")
    @classmethod
    def require_custom_interest(cls, value: str, info) -> str:
        if "Other Volunteering Activities" in info.data.get("interests", []) and not value.strip():
            raise ValueError("Describe your other volunteering interest")
        return value


class AlumniVolunteerOpportunityIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    title: str = Field(min_length=1, max_length=180)
    description: str = Field(min_length=1, max_length=5000)
    project_name: str = Field(min_length=1, max_length=180)
    category: Literal[
        "Mentoring Juniors", "Mock Interviews", "Resume Review", "Guest Lecture",
        "Technical Workshop", "Event Organizing", "Placement Support", "Job Referrals",
        "Fundraising", "Sponsorship", "Student Career Guidance", "Project Management",
        "Community Development", "School Visit Programs", "Special Maatram Projects",
        "Other Volunteering Activities",
    ]
    required_skills: list[str] = Field(default_factory=list, max_length=30)
    location: str = Field(min_length=1, max_length=180)
    participation_mode: Literal["Online", "Offline", "Hybrid"]
    required_volunteers: int = Field(ge=1, le=5000)
    start_date: date
    end_date: date
    registration_deadline: date
    contact_person: str = Field(min_length=1, max_length=160)
    status: Literal["Open", "Closed", "Cancelled", "Completed"] = "Open"

    @field_validator("title", "description", "project_name", "location", "contact_person")
    @classmethod
    def require_nonblank_opportunity_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("This field cannot be blank")
        return value

    @field_validator("required_skills")
    @classmethod
    def validate_required_skills(cls, values: list[str]) -> list[str]:
        cleaned = [value.strip() for value in values if value.strip()]
        if len(cleaned) != len({value.casefold() for value in cleaned}) or any(len(value) > 60 for value in cleaned):
            raise ValueError("Required skills must be unique and 60 characters or fewer")
        return cleaned

    @field_validator("end_date")
    @classmethod
    def validate_opportunity_date_range(cls, value: date, info) -> date:
        start_date = info.data.get("start_date")
        if start_date and value < start_date:
            raise ValueError("End date must be on or after the start date")
        return value

    @field_validator("registration_deadline")
    @classmethod
    def validate_registration_deadline(cls, value: date, info) -> date:
        start_date = info.data.get("start_date")
        if start_date and value > start_date:
            raise ValueError("Registration deadline must be on or before the start date")
        return value


class AlumniVolunteerRegistrationDecisionIn(BaseModel):
    status: Literal["Approved", "Rejected"]
    note: str = Field(default="", max_length=1000)


class AlumniVolunteerContributionIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    opportunity_id: int | None = Field(default=None, ge=1)
    title: str = Field(min_length=1, max_length=180)
    category: Literal[
        "Mentoring Juniors", "Mock Interviews", "Resume Review", "Guest Lecture",
        "Technical Workshop", "Event Organizing", "Placement Support", "Job Referrals",
        "Fundraising", "Sponsorship", "Student Career Guidance", "Project Management",
        "Community Development", "School Visit Programs", "Special Maatram Projects",
        "Other Volunteering Activities",
    ]
    description: str = Field(min_length=1, max_length=3000)
    contribution_date: date

    @field_validator("title", "description")
    @classmethod
    def require_nonblank_contribution_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("This field cannot be blank")
        return value


class AlumniVolunteerContributionReviewIn(BaseModel):
    status: Literal["Verified", "Rejected"]
    note: str = Field(default="", max_length=1000)
    badge_types: list[Literal[
        "Mentor", "Placement Supporter", "Guest Speaker", "Event Contributor",
        "Special Project Contributor", "Community Champion",
    ]] = Field(default_factory=list, max_length=6)

    @field_validator("badge_types")
    @classmethod
    def validate_awarded_badges(cls, values: list[str]) -> list[str]:
        if len(values) != len(set(values)):
            raise ValueError("Do not select the same badge more than once")
        return values


ALUMNI_CAREER_GOALS = (
    "Looking for a Job",
    "Switching to a Better Job",
    "Seeking Internship Opportunities",
    "Upskilling / Learning New Technologies",
    "Preparing for Higher Studies",
    "Planning to Study Abroad",
    "Starting a Business / Startup",
    "Becoming a Freelancer",
    "Seeking Career Guidance",
    "Exploring New Career Domains",
    "Not Looking for Opportunities Currently",
)

CAREER_OPPORTUNITY_TYPES = (
    "Job",
    "Internship",
    "Referral",
    "Higher Studies",
    "Scholarship",
    "Certification / Training",
    "Startup / Business Support",
    "Freelance Opportunity",
    "Mentorship",
)

CAREER_GUIDANCE_TYPES = (
    "Career Planning",
    "Job Search",
    "Interview Preparation",
    "Resume Review",
    "Higher Studies",
    "Study Abroad",
    "Entrepreneurship",
    "Domain Transition",
    "Other",
)

class AlumniCareerDevelopmentIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    career_goals: list[str] = Field(default_factory=list, max_length=11)
    current_career_status: Literal[
        "Working", "Higher Studies", "Business", "Preparing for Opportunities",
        "Seeking Job", "Other", "Employed", "Self-employed", "Studying",
        "Seeking opportunities", "Not Looking for Opportunities Currently",
    ] | None = None
    current_job_education_status: str = Field(default="", max_length=180)
    current_domain: str = Field(default="", max_length=150)
    target_domain: str = Field(default="", max_length=150)
    current_designation: str = Field(default="", max_length=150)
    target_designation: str = Field(default="", max_length=150)
    current_company_institution: str = Field(default="", max_length=200)
    preferred_companies: list[str] = Field(default_factory=list, max_length=20)
    preferred_job_roles: list[str] = Field(default_factory=list, max_length=20)
    preferred_work_location: str = Field(default="", max_length=180)
    work_mode_preference: Literal["Remote", "Hybrid", "On-site", "Flexible"] | None = None
    expected_salary_range: str = Field(default="", max_length=120)
    skills_to_improve: list[str] = Field(default_factory=list, max_length=30)
    technologies_to_learn: list[str] = Field(default_factory=list, max_length=30)
    certifications_planned: list[str] = Field(default_factory=list, max_length=20)
    higher_studies_preferences: list[str] = Field(default_factory=list, max_length=20)
    study_abroad_countries: list[str] = Field(default_factory=list, max_length=30)
    business_startup_interests: str = Field(default="", max_length=3000)
    career_challenges: str = Field(default="", max_length=3000)
    guidance_or_mentorship_needed: str = Field(default="", max_length=2000)
    preferred_contact_method: Literal["In-app", "Email", "Phone", "LinkedIn", "Other"] | None = None
    profile_visibility: Literal[
        "Public to Alumni Community",
        "Admin and Core Team Only",
        "Private Profile",
    ] = "Private Profile"

    @field_validator("career_goals")
    @classmethod
    def validate_career_goals(cls, values: list[str]) -> list[str]:
        if len(values) != len(set(values)) or any(value not in ALUMNI_CAREER_GOALS for value in values):
            raise ValueError("Choose valid, non-duplicate career goals")
        return values

    @field_validator(
        "preferred_companies", "preferred_job_roles", "skills_to_improve",
        "technologies_to_learn", "certifications_planned", "higher_studies_preferences",
        "study_abroad_countries",
    )
    @classmethod
    def validate_career_text_lists(cls, values: list[str]) -> list[str]:
        cleaned = [value.strip() for value in values if value.strip()]
        if len(cleaned) != len({value.casefold() for value in cleaned}):
            raise ValueError("List values must be unique")
        if any(len(value) > 160 for value in cleaned):
            raise ValueError("Each item must be 160 characters or fewer")
        return cleaned


class AlumniCareerSkillPlanIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    skill_name: str = Field(min_length=1, max_length=120)
    status: Literal["Planned", "Currently Learning", "Completed", "Paused"] = "Planned"
    target_completion_date: date | None = None
    resource_url: str = Field(default="", max_length=500)
    progress_percent: int = Field(default=0, ge=0, le=100)

    @field_validator("skill_name")
    @classmethod
    def validate_skill_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Skill name cannot be blank")
        return value

    @field_validator("resource_url")
    @classmethod
    def validate_learning_resource(cls, value: str) -> str:
        value = value.strip()
        if value and not valid_https_url(value):
            raise ValueError("Learning resource must be an HTTPS URL")
        return value

    @field_validator("progress_percent")
    @classmethod
    def validate_skill_progress(cls, value: int, info) -> int:
        status = info.data.get("status")
        if status == "Completed" and value != 100:
            raise ValueError("A completed skill must have 100% progress")
        if value == 100 and status != "Completed":
            raise ValueError("Set the skill status to Completed when progress reaches 100%")
        return value


class CareerGuidanceRequestIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    preferred_mentor_domain: str = Field(min_length=1, max_length=150)
    guidance_type: Literal[
        "Career Planning", "Job Search", "Interview Preparation", "Resume Review",
        "Higher Studies", "Study Abroad", "Entrepreneurship", "Domain Transition", "Other",
    ]
    availability: str = Field(min_length=1, max_length=500)
    problem_description: str = Field(min_length=10, max_length=5000)

    @field_validator("preferred_mentor_domain", "availability", "problem_description")
    @classmethod
    def validate_guidance_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("This field cannot be blank")
        return value


class CareerGuidanceAssignmentIn(BaseModel):
    mentor_user_id: int = Field(ge=1)
    note: str = Field(default="", max_length=1000)


class CareerGuidanceStatusIn(BaseModel):
    status: Literal["Under Review", "In Progress", "Completed", "Rejected"]
    meeting_notes: str = Field(default="", max_length=5000)
    note: str = Field(default="", max_length=1000)


class CareerOpportunityIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    title: str = Field(min_length=1, max_length=180)
    opportunity_type: Literal[
        "Job", "Internship", "Referral", "Higher Studies", "Scholarship",
        "Certification / Training", "Startup / Business Support",
        "Freelance Opportunity", "Mentorship",
    ]
    company_organization: str = Field(min_length=1, max_length=200)
    description: str = Field(min_length=1, max_length=5000)
    required_skills: list[str] = Field(default_factory=list, max_length=30)
    eligibility: str = Field(default="", max_length=1000)
    location: str = Field(default="", max_length=180)
    work_mode: Literal["Remote", "Hybrid", "On-site", "Online", "Flexible"]
    experience_requirement: str = Field(default="", max_length=180)
    application_deadline: date | None = None
    external_application_url: str = Field(default="", max_length=1000)
    contact_information: str = Field(default="", max_length=500)
    status: Literal["Draft", "Pending Approval", "Published"] = "Pending Approval"

    @field_validator("title", "company_organization", "description")
    @classmethod
    def validate_opportunity_required_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("This field cannot be blank")
        return value

    @field_validator("required_skills")
    @classmethod
    def validate_opportunity_skills(cls, values: list[str]) -> list[str]:
        cleaned = [value.strip() for value in values if value.strip()]
        if len(cleaned) != len({value.casefold() for value in cleaned}):
            raise ValueError("Required skills must be unique")
        if any(len(value) > 60 for value in cleaned):
            raise ValueError("Each required skill must be 60 characters or fewer")
        return cleaned

    @field_validator("external_application_url")
    @classmethod
    def validate_application_url(cls, value: str) -> str:
        value = value.strip()
        if value and not valid_https_url(value):
            raise ValueError("Application URLs must use HTTPS")
        return value


class CareerOpportunityStatusIn(BaseModel):
    status: Literal["Draft", "Pending Approval", "Published", "Closed", "Rejected"]
    note: str = Field(default="", max_length=1000)


class CareerOpportunityApplicationIn(BaseModel):
    status: Literal["Interested", "Applied", "Interviewing", "Offer", "Rejected", "Withdrawn"]
    notes: str = Field(default="", max_length=1000)


class CareerOpportunityReportIn(BaseModel):
    reason: Literal[
        "Incorrect information", "Expired opportunity", "Suspicious or unsafe",
        "Broken application link", "Other",
    ]
    details: str = Field(default="", max_length=1500)


class CareerOpportunityReportResolutionIn(BaseModel):
    status: Literal["Resolved", "Dismissed"]
    note: str = Field(default="", max_length=1000)


class CareerAnnouncementIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    title: str = Field(min_length=1, max_length=180)
    message: str = Field(min_length=1, max_length=5000)
    link: str = Field(default="", max_length=1000)

    @field_validator("title", "message")
    @classmethod
    def validate_announcement_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("This field cannot be blank")
        return value

    @field_validator("link")
    @classmethod
    def validate_announcement_url(cls, value: str) -> str:
        value = value.strip()
        if value and not valid_https_url(value):
            raise ValueError("Announcement links must use HTTPS")
        return value


class AlumniProfileIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    full_name: str = Field(min_length=1, max_length=160)
    batch: str = Field(default="", max_length=80)
    department: str = Field(default="", max_length=150)
    passing_year: int | None = Field(default=None, ge=1900, le=2100)
    phone: str = Field(default="", max_length=20)
    personal_email: str = Field(default="", max_length=160)
    current_city: str = Field(default="", max_length=120)
    linkedin_profile: str = Field(default="", max_length=500)
    career_status: Literal[
        "Working", "Higher Studies", "Business",
        "Preparing for Opportunities", "Seeking Job", "Other",
    ] = "Other"
    other_ngo_volunteering: str = Field(default="", max_length=5000)
    extracurricular_activities: str = Field(default="", max_length=5000)
    event_emcee: str = Field(default="", max_length=3000)
    volunteering_management: str = Field(default="", max_length=3000)
    other_programs: str = Field(default="", max_length=5000)
    community_contributions: str = Field(default="", max_length=5000)
    profile_visibility: Literal[
        "Public to Alumni Community",
        "Admin and Core Team Only",
        "Private Profile",
    ] = "Private Profile"

    @field_validator("personal_email")
    @classmethod
    def validate_profile_email(cls, value: str) -> str:
        value = value.strip().lower()
        if value and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", value):
            raise ValueError("Enter a valid personal email address")
        return value

    @field_validator("linkedin_profile")
    @classmethod
    def validate_profile_linkedin(cls, value: str) -> str:
        value = value.strip()
        if value and not re.fullmatch(r"https://(www\.)?linkedin\.com/.*", value, re.IGNORECASE):
            raise ValueError("Enter a valid https://www.linkedin.com profile URL")
        return value

    @field_validator("phone")
    @classmethod
    def validate_profile_phone(cls, value: str) -> str:
        value = value.strip()
        if value and (not re.fullmatch(r"[+0-9()\-\s]{8,20}", value) or sum(char.isdigit() for char in value) < 8):
            raise ValueError("Enter a valid phone number containing at least 8 digits")
        return value

    @field_validator("full_name", "batch", "department", "current_city")
    @classmethod
    def trim_profile_fields(cls, value: str, info):
        value = value.strip()
        if info.field_name == "full_name" and not value:
            raise ValueError("Full name cannot be blank")
        return value


class AlumniProfessionalProfileIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    current_company: str = Field(default="", max_length=200)
    designation: str = Field(default="", max_length=150)
    industry: str = Field(default="", max_length=150)
    years_experience: float | None = Field(default=None, ge=0, le=80)
    professional_skills: list[str] = Field(default_factory=list, max_length=30)
    work_location: Literal["Remote", "On-site", "Hybrid"] | None = None
    previous_company: str = Field(default="", max_length=200)
    previous_job_role: str = Field(default="", max_length=150)
    career_summary: str = Field(default="", max_length=5000)
    github_profile: str = Field(default="", max_length=500)
    portfolio_website: str = Field(default="", max_length=500)
    certifications: str = Field(default="", max_length=5000)
    professional_achievements: str = Field(default="", max_length=5000)

    @field_validator("professional_skills")
    @classmethod
    def validate_professional_skills(cls, values: list[str]) -> list[str]:
        cleaned = [value.strip() for value in values if value.strip()]
        if len(cleaned) != len(set(value.casefold() for value in cleaned)):
            raise ValueError("Professional skills must not contain duplicates")
        if any(len(value) > 60 for value in cleaned):
            raise ValueError("Each professional skill must be 60 characters or fewer")
        return cleaned

    @field_validator("github_profile", "portfolio_website")
    @classmethod
    def validate_https_profile_links(cls, value: str) -> str:
        value = value.strip()
        if value and not re.fullmatch(r"https://[^\s/]+(?:/[^\s]*)?", value, re.IGNORECASE):
            raise ValueError("Enter a valid HTTPS URL")
        return value


class AlumniTimelineEventIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    event_type: Literal[
        "Graduation", "First Job", "Internship", "Career Change",
        "Promotion", "Higher Studies", "Certification", "Business Launch",
        "Major Achievement",
    ]
    title: str = Field(min_length=1, max_length=180)
    organization: str = Field(default="", max_length=200)
    description: str = Field(default="", max_length=3000)
    event_date: date
    visibility: Literal["Private", "Public"] = "Private"

    @field_validator("title")
    @classmethod
    def validate_timeline_title(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Event title cannot be blank")
        return value

    @field_validator("event_date")
    @classmethod
    def limit_timeline_date(cls, value: date) -> date:
        if value.year < 1900 or value.year > 2100:
            raise ValueError("Event date must be between 1900 and 2100")
        return value
