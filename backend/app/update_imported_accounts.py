import argparse
import csv
import json
import os
import sys
import tempfile
from collections import Counter
from pathlib import Path

from passlib.context import CryptContext
from sqlalchemy import select
from sqlalchemy.orm import Session

from .account_utils import default_password
from .database import engine
from .import_workbook import assign_departments, assign_usernames
from .models import Base, Student, User, WorkbookRecord

pwd = CryptContext(schemes=["bcrypt"], deprecated="auto")
EXPECTED_ROLE_COUNTS = {"student": 50, "alumni": 20, "admin": 5, "core": 2}


def account_records(db):
    profile_rows = db.scalars(
        select(WorkbookRecord).order_by(WorkbookRecord.source_sheet, WorkbookRecord.external_id)
    ).all()
    users = db.scalars(select(User).order_by(User.id)).all()
    students = db.scalars(select(Student)).all()
    users_by_id = {user.id: user for user in users}
    students_by_user = {
        student.user_id: student
        for student in students
        if student.user_id is not None
    }
    records = []
    records_by_user = {}
    for profile in profile_rows:
        user = users_by_id.get(profile.user_id)
        if user is None:
            raise ValueError(f"Workbook profile {profile.external_id} has no linked user.")
        record = {
            "user_id": user.id,
            "email": user.email,
            "name": user.display_name,
            "role": user.role,
            "sheet": profile.source_sheet,
            "external_id": profile.external_id,
            "zone": profile.zone,
            "profile": profile,
            "student": students_by_user.get(user.id),
            "payload": json.loads(profile.payload_json),
        }
        records.append(record)
        records_by_user[user.id] = record

    profile_role_counts = Counter(record["role"] for record in records)
    if dict(profile_role_counts) != EXPECTED_ROLE_COUNTS:
        raise ValueError(f"Expected workbook roles {EXPECTED_ROLE_COUNTS}, found {dict(profile_role_counts)}.")

    for user in users:
        if user.id in records_by_user:
            continue
        student = students_by_user.get(user.id)
        payload = {}
        if student:
            payload = {
                "Username": user.username,
                "College": student.college,
                "Department": student.department,
            }
        record = {
            "user_id": user.id,
            "email": user.email,
            "name": user.display_name,
            "role": user.role,
            "sheet": None,
            "external_id": str(user.id),
            "zone": None,
            "profile": None,
            "student": student,
            "payload": payload,
        }
        records.append(record)
        records_by_user[user.id] = record

    department_records = [record for record in records if record["role"] == "student"]
    missing_student_profiles = [
        record["email"] for record in department_records if record["student"] is None
    ]
    if missing_student_profiles:
        raise ValueError(
            "Student accounts are missing student profiles: " + ", ".join(missing_student_profiles)
        )
    linked_student_ids = {
        record["student"].id
        for record in department_records
        if record["student"] is not None
    }
    for student in students:
        if student.id not in linked_student_ids:
            department_records.append({
                "user_id": None,
                "email": student.email,
                "name": student.full_name,
                "role": "student",
                "sheet": None,
                "external_id": str(student.id),
                "zone": student.zone_name,
                "profile": None,
                "student": student,
                "payload": {
                    "College": student.college,
                    "Department": student.department,
                },
            })

    assign_departments(department_records)
    assign_usernames(records)
    return records, department_records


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
                passwords[record["user_id"]],
                record["email"],
            ))
        file.flush()
        os.fsync(file.fileno())


def update_database(database_engine, credentials_path):
    if credentials_path.exists():
        raise FileExistsError(
            f"Credentials file already exists; choose a different --credentials-output path: {credentials_path}"
        )
    with Session(database_engine) as db:
        records, department_records = account_records(db)

        passwords = {
            record["user_id"]: default_password(record["name"], record["role"])
            for record in records
        }
        credentials_path.parent.mkdir(parents=True, exist_ok=True)
        file_descriptor, temporary_name = tempfile.mkstemp(
            prefix=".maatram-usernames-", suffix=".csv", dir=credentials_path.parent
        )
        os.close(file_descriptor)
        temporary_path = Path(temporary_name)
        credential_file_created = False
        try:
            write_credentials(records, passwords, temporary_path)
            db.rollback()
            with db.begin():
                for record in records:
                    user = db.get(User, record["user_id"])
                    user.username = record["username"]
                    user.password_hash = pwd.hash(passwords[user.id])
                    record["payload"]["Username"] = record["username"]
                    if record["profile"] is not None:
                        profile = db.get(WorkbookRecord, record["profile"].id)
                        profile.payload_json = json.dumps(
                            record["payload"], ensure_ascii=False, default=str
                        )
                for record in department_records:
                    student = db.get(Student, record["student"].id)
                    department = record["payload"]["Department"]
                    student.department = department
                    student.course = department
                db.flush()
                os.replace(temporary_path, credentials_path)
                credential_file_created = True
        except Exception:
            temporary_path.unlink(missing_ok=True)
            if credential_file_created:
                credentials_path.unlink(missing_ok=True)
            raise

    return Counter(record["role"] for record in records), len(department_records)


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Switch imported accounts to usernames and name_role passwords; assign unique college departments."
    )
    parser.add_argument("--apply", action="store_true", help="Update the current imported accounts.")
    parser.add_argument(
        "--confirm-update",
        action="store_true",
        help="Confirm password and username changes for every imported account.",
    )
    parser.add_argument(
        "--credentials-output",
        type=Path,
        default=Path.home() / "Downloads" / "Maatram_Username_Credentials_Updated.csv",
        help="Path for the private CSV of updated login credentials.",
    )
    args = parser.parse_args(argv)
    if not args.apply:
        print("No changes made. Pass --apply after reviewing the requested account and department updates.")
        return 0
    if args.confirm_update:
        confirmation = "UPDATE ACCOUNTS"
    elif not sys.stdin.isatty():
        parser.error("Use --apply only from an interactive terminal or add --confirm-update.")
    else:
        confirmation = input(
            "This changes every imported login and student department. Type UPDATE ACCOUNTS to continue: "
        )
    if confirmation != "UPDATE ACCOUNTS":
        print("Update cancelled; no database changes were made.")
        return 1

    Base.metadata.create_all(bind=engine)
    from .main import migrate_schema

    migrate_schema()
    counts, department_count = update_database(engine, args.credentials_output)
    for role, count in sorted(counts.items()):
        print(f"Updated {count} {role} accounts.")
    print(f"Student departments are unique within each college: {department_count} updated.")
    print(f"Private credentials CSV: {args.credentials_output}")
    print("Temporary passwords are cryptographically random; require users to change them after first sign-in and delete the CSV securely.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
