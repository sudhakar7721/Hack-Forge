import re
from typing import Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator

from .account_utils import normalize_username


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
