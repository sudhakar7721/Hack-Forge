import argparse
import csv
import json
import os
import sys
import tempfile
from datetime import date, datetime
from pathlib import Path

from openpyxl import load_workbook
from passlib.context import CryptContext
from sqlalchemy import delete
from sqlalchemy.orm import Session

from .account_utils import default_password, normalize_username
from .database import engine
from .models import Alumni, Base, Student, User, WorkbookRecord

pwd = CryptContext(schemes=["bcrypt"], deprecated="auto")

SHEET_CONFIG = {
    "Student Data": ("Student ID", "student", "Name", "Email", "Phone"),
    "Alumni Data": ("Alumni ID", "alumni", "Name", "Email", "Phone"),
    "Admin Data": ("Admin ID", "admin", "Admin Name", "Email", "Phone"),
    "Core Team Data": ("Core Member ID", "core", "Name", "Email", "Contact / Phone"),
}
EXPECTED_COUNTS = {
    "Student Data": 50,
    "Alumni Data": 20,
    "Admin Data": 5,
    "Core Team Data": 2,
}
DEPARTMENT_ADDITIONS = [
    "B.Com Accounting & Finance",
    "B.Sc Statistics",
    "B.Sc Economics",
    "B.A English",
    "B.Tech Artificial Intelligence & Data Science",
    "B.E Electronics & Communication",
    "B.Tech Mechanical Engineering",
    "B.Sc Physics",
    "B.Sc Chemistry",
    "B.Sc Information Technology",
]
COLLEGE_DEPARTMENT_OPTIONS = {
    "Loyola College, Chennai": [
        "B.Com Accounting & Finance", "B.Sc Statistics", "B.Sc Economics", "B.A English",
    ],
    "Kongu Engineering College": [
        "B.Tech Artificial Intelligence & Data Science",
        "B.E Electronics & Communication",
        "B.Tech Mechanical Engineering",
    ],
    "The American College, Madurai": ["B.Sc Physics", "B.Sc Chemistry"],
    "Kumaraguru College of Technology": [
        "B.E Electronics & Communication",
        "B.Tech Artificial Intelligence & Data Science",
        "B.Tech Mechanical Engineering",
    ],
}


def cell_value(value):
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    return value


def text_value(value):
    if value is None:
        return None
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    value = str(cell_value(value)).strip()
    return value or None


def assign_departments(records):
    students = [record for record in records if record["role"] == "student"]
    groups = {}
    for record in students:
        college = text_value(record["payload"].get("College")) or "(College not listed)"
        groups.setdefault(college, []).append(record)

    departments_in_use = {
        text_value(record["payload"].get("Department"))
        for record in students
        if text_value(record["payload"].get("Department"))
    }
    next_generated = 1
    for college, college_records in sorted(groups.items()):
        used_in_college = set()
        alternatives = COLLEGE_DEPARTMENT_OPTIONS.get(college, [])
        for record in sorted(college_records, key=lambda item: item["external_id"]):
            department = text_value(record["payload"].get("Department"))
            if not department or department in used_in_college:
                options = alternatives + DEPARTMENT_ADDITIONS
                department = next(
                    (item for item in options if item not in used_in_college and item not in departments_in_use),
                    None,
                )
                if department is None:
                    department = next(
                        (item for item in options if item not in used_in_college),
                        None,
                    )
                while department is None:
                    candidate = f"Interdisciplinary Studies {next_generated}"
                    next_generated += 1
                    if candidate not in used_in_college:
                        department = candidate
            record["payload"]["Department"] = department
            used_in_college.add(department)
            departments_in_use.add(department)


def assign_usernames(records):
    used = set()
    for record in records:
        source_username = text_value(record["payload"].get("Username")) if record["role"] == "student" else None
        preferred = source_username or record["email"].split("@", 1)[0]
        if "@" in preferred:
            preferred = preferred.split("@", 1)[0]
        base = normalize_username(preferred)
        username = base
        suffix = 2
        while username in used:
            username = normalize_username(f"{base}_{suffix}")
            suffix += 1
        record["username"] = username
        used.add(username)


def read_workbook(path: Path):
    workbook = load_workbook(path, read_only=True, data_only=True)
    missing_sheets = set(SHEET_CONFIG) - set(workbook.sheetnames)
    if missing_sheets:
        raise ValueError(f"Workbook is missing required sheets: {', '.join(sorted(missing_sheets))}")

    records = []
    seen_emails = set()
    seen_phones = set()
    for sheet_name, (id_header, role, name_header, email_header, phone_header) in SHEET_CONFIG.items():
        sheet = workbook[sheet_name]
        rows = sheet.iter_rows(values_only=True)
        try:
            headers = next(rows)
        except StopIteration:
            raise ValueError(f"Sheet '{sheet_name}' is empty") from None
        header_names = [str(header).strip() if header is not None else "" for header in headers]
        missing_headers = {id_header, name_header, email_header, phone_header} - set(header_names)
        if missing_headers:
            raise ValueError(f"Sheet '{sheet_name}' is missing columns: {', '.join(sorted(missing_headers))}")

        for row_number, values in enumerate(rows, start=2):
            payload = {
                header: cell_value(values[index]) if index < len(values) else None
                for index, header in enumerate(header_names)
                if header and header.lower() != "index"
            }
            if not any(value is not None and str(value).strip() for value in payload.values()):
                continue
            external_id = text_value(payload.get(id_header))
            display_name = text_value(payload.get(name_header))
            email = text_value(payload.get(email_header))
            phone = text_value(payload.get(phone_header))
            if not external_id or not display_name or not email or not phone:
                raise ValueError(
                    f"Sheet '{sheet_name}' row {row_number} needs an ID, name, email, and phone."
                )
            email = email.lower()
            if email in seen_emails:
                raise ValueError(f"Duplicate email address in workbook: {email}")
            if phone in seen_phones:
                raise ValueError(f"Duplicate phone number in workbook: {phone}")
            seen_emails.add(email)
            seen_phones.add(phone)

            payload = {key: cell_value(value) for key, value in payload.items()}
            records.append({
                "sheet": sheet_name,
                "external_id": external_id,
                "role": role,
                "name": display_name,
                "email": email,
                "phone": phone,
                "zone": text_value(payload.get("Zone")),
                "payload": payload,
            })

        count = sum(record["sheet"] == sheet_name for record in records)
        if count != EXPECTED_COUNTS[sheet_name]:
            raise ValueError(
                f"Sheet '{sheet_name}' has {count} records; expected {EXPECTED_COUNTS[sheet_name]}."
            )
    workbook.close()
    assign_departments(records)
    assign_usernames(records)
    return records


def student_fields(record):
    row = record["payload"]
    father = text_value(row.get("Father's Name"))
    mother = text_value(row.get("Mother's Name"))
    parents = "; ".join(part for part in (
        f"Father: {father}" if father else None,
        f"Mother: {mother}" if mother else None,
    ) if part)
    tenth = row.get("10th Marks (%)")
    twelfth = row.get("12th Marks (%)")
    status = text_value(row.get("Notifications / Status")) or "Waiting List"
    return {
        "dob": text_value(row.get("DOB")),
        "gender": text_value(row.get("Gender")),
        "parent_name": parents or None,
        "parent_phone": text_value(row.get("Parent Contact")),
        "address": text_value(row.get("Permanent Address")),
        "district": text_value(row.get("District")),
        "zone_name": record["zone"],
        "zone_incharge": text_value(row.get("Zone In-charge")),
        "application_number": text_value(row.get("Application ID")),
        "school_name": text_value(row.get("School Name")),
        "tenth_percentage": tenth,
        "tenth_mark": tenth,
        "tenth_marks": tenth,
        "twelfth_percentage": twelfth,
        "twelfth_mark": twelfth,
        "twelfth_marks": twelfth,
        "college": text_value(row.get("College")),
        "college_name": text_value(row.get("College")),
        "department": text_value(row.get("Department")),
        "course": text_value(row.get("Department")),
        "zone": record["zone"],
        "registration_number": text_value(row.get("Registration Number")),
        "current_cgpa": text_value(row.get("CGPA")),
        "academic_year": text_value(row.get("Academic Year")),
        "self_learning_details": text_value(row.get("Self-learning Courses")),
        "completed_courses": text_value(row.get("Certificates")),
        "certificate_files": json.dumps([text_value(row.get("Certificates"))] if row.get("Certificates") else []),
        "skills": text_value(row.get("Skills")),
        "internship_details": text_value(row.get("Internship")),
        "project_details": text_value(row.get("Projects")),
        "activities": text_value(row.get("Career Interests")),
        "academic_performance": text_value(row.get("Achievements / Awards")),
        "academic_details": text_value(row.get("Achievements / Awards")),
        "self_learning": text_value(row.get("Self-learning Courses")),
        "volunteering_details": text_value(row.get("Volunteering Activity")),
        "other_volunteering": text_value(row.get("Other Volunteering Activity (Specify)")),
        "pv_volunteering": text_value(row.get("Volunteering Hours")),
        "verification_comments": text_value(row.get("Verification Status")),
        "anchor_name": text_value(row.get("Alumni Anchor")),
        "mentor_name": text_value(row.get("Assigned Mentor")),
        "application_status": status,
        "admission_status": status.lower().replace(" ", "_"),
        "full_name": record["name"],
        "phone": record["phone"],
        "email": record["email"],
        "user_id": record["user_id"],
    }


def alumni_fields(record):
    row = record["payload"]
    company = text_value(row.get("Current Company"))
    role = text_value(row.get("Job Role"))
    return {
        "user_id": record["user_id"],
        "full_name": record["name"],
        "placed": bool(company),
        "current_company": company,
        "company_name": company,
        "job_title": role,
        "job_role": role,
        "placement_status": "placed" if company else "not_placed",
    }


def write_credentials(records, passwords, destination):
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(("Role", "Username", "Display Name", "Temporary Password", "Email"))
        for record in records:
            writer.writerow((
                record["role"],
                record["username"],
                record["name"],
                passwords[record["email"]],
                record["email"],
            ))
        file.flush()
        os.fsync(file.fileno())


def replace_database(records, database_engine, credentials_path):
    if credentials_path.exists():
        raise FileExistsError(
            f"Credentials file already exists; choose a different --credentials-output path: {credentials_path}"
        )

    passwords = {
        record["email"]: default_password(record["name"], record["role"])
        for record in records
    }
    credentials_path.parent.mkdir(parents=True, exist_ok=True)
    file_descriptor, temporary_name = tempfile.mkstemp(
        prefix=".maatram-credentials-", suffix=".csv", dir=credentials_path.parent
    )
    os.close(file_descriptor)
    temporary_path = Path(temporary_name)
    credential_file_created = False

    try:
        write_credentials(records, passwords, temporary_path)
        Base.metadata.create_all(bind=database_engine)
        with Session(database_engine) as db:
            with db.begin():
                for table in reversed(Base.metadata.sorted_tables):
                    db.execute(delete(table))

                users = {}
                for record in records:
                    user = User(
                        username=record["username"],
                        email=record["email"],
                        display_name=record["name"],
                        phone=record["phone"],
                        hashed_password=pwd.hash(passwords[record["email"]]),
                        role=record["role"],
                        active=True,
                    )
                    db.add(user)
                    users[record["email"]] = user
                db.flush()

                for record in records:
                    user = users[record["email"]]
                    record["user_id"] = user.id
                    if record["role"] == "student":
                        db.add(Student(**student_fields(record)))
                    elif record["role"] == "alumni":
                        db.add(Alumni(**alumni_fields(record)))
                    db.add(WorkbookRecord(
                        user_id=user.id,
                        source_sheet=record["sheet"],
                        external_id=record["external_id"],
                        zone=record["zone"],
                        payload_json=json.dumps(record["payload"], ensure_ascii=False, default=str),
                    ))
                db.flush()
                os.replace(temporary_path, credentials_path)
                credential_file_created = True
    except Exception:
        temporary_path.unlink(missing_ok=True)
        if credential_file_created:
            credentials_path.unlink(missing_ok=True)
        raise


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Replace app records with the Maatram Student Lifecycle workbook."
    )
    parser.add_argument("workbook", type=Path, help="Path to Maatram Student Lifecycle.xlsx")
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Replace every app table and create fresh login accounts. Without this flag, validate only.",
    )
    parser.add_argument(
        "--confirm-replace-all",
        action="store_true",
        help="Confirm deletion of all existing app records (required for non-interactive use).",
    )
    parser.add_argument(
        "--credentials-output",
        type=Path,
        help="Path for the private CSV of generated temporary passwords.",
    )
    args = parser.parse_args(argv)
    records = read_workbook(args.workbook)
    counts = {sheet: sum(record["sheet"] == sheet for record in records) for sheet in SHEET_CONFIG}
    if not args.apply:
        print("Workbook validated (no database changes):")
        for sheet, count in counts.items():
            print(f"  {sheet}: {count}")
        return 0

    if args.confirm_replace_all:
        confirmation = "REPLACE ALL"
    elif not sys.stdin.isatty():
        parser.error("Use --apply only from an interactive terminal after reviewing the validation output.")
    else:
        confirmation = input(
            "This permanently deletes all existing records in every app table. Type REPLACE ALL to continue: "
        )
    if confirmation != "REPLACE ALL":
        print("Import cancelled; no database changes were made.")
        return 1

    credentials_path = args.credentials_output or args.workbook.with_name("Maatram_Imported_Credentials.csv")
    Base.metadata.create_all(bind=engine)
    from .main import migrate_schema

    migrate_schema()
    replace_database(records, engine, credentials_path)
    print("Workbook records imported:")
    for sheet, count in counts.items():
        print(f"  {sheet}: {count}")
    print(f"Private temporary-password CSV: {credentials_path}")
    print("Temporary passwords are cryptographically random; require users to change them after first sign-in and delete the CSV securely.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
