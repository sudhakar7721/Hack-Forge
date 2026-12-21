import csv
import json
import tempfile
import unittest
from pathlib import Path

from openpyxl import Workbook
from passlib.context import CryptContext
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.import_workbook import replace_database, read_workbook
from app.main import dashboard, login
from app.models import (
    Alumni,
    AlumniAvailability,
    AlumniProject,
    Base,
    Student,
    StudentFeedback,
    User,
    WorkbookRecord,
    ZoneInformation,
)
from app.schemas import LoginIn
from app.update_imported_accounts import update_database

pwd = CryptContext(schemes=["bcrypt"], deprecated="auto")

SHEET_HEADERS = {
    "Student Data": [
        "Student ID", "Name", "Username", "Email", "Phone", "Application ID", "Zone",
        "College", "Department", "Notifications / Status",
    ],
    "Alumni Data": ["Alumni ID", "Name", "Email", "Phone", "Current Company", "Job Role", "Zone"],
    "Admin Data": ["Admin ID", "Admin Name", "Email", "Phone"],
    "Core Team Data": ["Core Member ID", "Name", "Email", "Contact / Phone"],
}


def create_test_workbook(path):
    workbook = Workbook()
    workbook.remove(workbook.active)
    for sheet_name, headers in SHEET_HEADERS.items():
        sheet = workbook.create_sheet(sheet_name)
        sheet.append(headers)
        if sheet_name == "Student Data":
            count, id_header, name_header, phone_header = 50, "Student ID", "Name", "Phone"
        elif sheet_name == "Alumni Data":
            count, id_header, name_header, phone_header = 20, "Alumni ID", "Name", "Phone"
        elif sheet_name == "Admin Data":
            count, id_header, name_header, phone_header = 5, "Admin ID", "Admin Name", "Phone"
        else:
            count, id_header, name_header, phone_header = 2, "Core Member ID", "Name", "Contact / Phone"

        for number in range(1, count + 1):
            if number <= 8:
                college = "Loyola College, Chennai"
                department = [
                    "BBA", "BBA", "BBA", "BCA", "BCA", "B.Com IT",
                    "B.Sc. Data Analytics", "B.Sc. Data Analytics",
                ][number - 1]
            elif number <= 12:
                college = "Kongu Engineering College"
                department = ["B.Sc. Computer Science", "B.Sc. Computer Science", "B.Sc. Data Analytics", "BBA"][number - 9]
            elif number <= 16:
                college = "The American College, Madurai"
                department = ["B.E. Computer Science", "B.E. Computer Science", "BBA", "B.Sc. Mathematics"][number - 13]
            elif number <= 21:
                college = "Kumaraguru College of Technology"
                department = [
                    "B.Tech IT", "B.Tech IT", "B.Sc. Mathematics", "B.Sc. Mathematics",
                    "B.Com IT", "B.Sc. Visual Communication",
                ][number - 17]
            else:
                college = f"College {(number - 22) // 4 + 1}"
                department = ["B.Sc. Computer Science", "BCA", "BBA", "B.Sc. Mathematics"][(number - 22) % 4]
            row = {
                id_header: f"{sheet_name[:3].upper()}-{number:03d}",
                name_header: f"Test {sheet_name} {number}",
                "Email": f"{sheet_name[:3].lower()}{number}@example.test",
                phone_header: f"900000{len(sheet_name):02d}{number:04d}",
                "Username": f"test_student_{number:02d}",
                "Application ID": f"APP-{number:04d}",
                "Zone": "Zone 1",
                "College": college,
                "Department": department,
                "Notifications / Status": "Approved - Active",
                "Current Company": "Example Ltd",
                "Job Role": "Engineer",
            }
            sheet.append([row.get(header) for header in headers])
    workbook.save(path)


class WorkbookImportTests(unittest.TestCase):
    def test_import_replaces_all_app_tables_and_preserves_workbook_rows(self):
        with tempfile.TemporaryDirectory() as directory:
            directory = Path(directory)
            workbook_path = directory / "test.xlsx"
            credentials_path = directory / "credentials.csv"
            create_test_workbook(workbook_path)
            records = read_workbook(workbook_path)
            self.assertEqual(len(records), 77)

            test_engine = create_engine(
                "sqlite://",
                connect_args={"check_same_thread": False},
                poolclass=StaticPool,
            )
            Base.metadata.create_all(test_engine)
            with Session(test_engine) as db:
                old_user = User(
                    username="old_user",
                    email="old@example.test",
                    display_name="Old User",
                    phone="9111111111",
                    hashed_password=pwd.hash("old-password"),
                    role="student",
                )
                db.add(old_user)
                db.flush()
                old_student = Student(user_id=old_user.id, full_name="Old Student")
                db.add(old_student)
                db.flush()
                db.add_all([
                    StudentFeedback(student_id=old_student.id, student_name="Old Student", message="old"),
                    ZoneInformation(zone_name="Old Zone", title="Old Notice"),
                    AlumniProject(project_type="Other", title="Old project"),
                    AlumniAvailability(alumni_name="Old Alumni", skill_area="Old", available_for="Old"),
                ])
                db.commit()

            replace_database(records, test_engine, credentials_path)

            with Session(test_engine) as db:
                self.assertEqual(db.scalar(select(func.count(User.id))), 77)
                self.assertEqual(db.scalar(select(func.count(Student.id))), 50)
                self.assertEqual(db.scalar(select(func.count(Alumni.id))), 20)
                self.assertEqual(db.scalar(select(func.count(WorkbookRecord.id))), 77)
                self.assertEqual(db.scalar(select(func.count(StudentFeedback.id))), 0)
                self.assertEqual(db.scalar(select(func.count(ZoneInformation.id))), 0)
                self.assertEqual(db.scalar(select(func.count(AlumniProject.id))), 0)
                self.assertEqual(db.scalar(select(func.count(AlumniAvailability.id))), 0)
                admin_user = db.scalar(select(User).where(User.role == "admin"))
                self.assertEqual(dashboard("admin", admin_user, db)["approved"], 50)
                self.assertEqual(dashboard("admin", admin_user, db)["alumni"], 20)
                students = db.scalars(select(Student)).all()
                self.assertGreaterEqual(len({student.department for student in students}), 15)
                college_departments = {}
                for student in students:
                    college_departments.setdefault(student.college, []).append(student.department)
                self.assertTrue(all(
                    len(departments) == len(set(departments))
                    for departments in college_departments.values()
                ))

                record = db.scalar(select(WorkbookRecord).where(WorkbookRecord.source_sheet == "Student Data"))
                self.assertEqual(json.loads(record.payload_json)["Student ID"], "STU-001")
                self.assertEqual(record.source_sheet, "Student Data")

                first_login = db.scalar(select(User).where(User.email == "stu1@example.test"))
                with credentials_path.open(newline="", encoding="utf-8") as file:
                    credentials = list(csv.DictReader(file))
                login_row = next(row for row in credentials if row["Username"] == first_login.username)
                self.assertTrue(pwd.verify(login_row["Temporary Password"], first_login.hashed_password))

            updated_credentials = directory / "updated_credentials.csv"
            with Session(test_engine) as db:
                extra_user = User(
                    username="new.student@example.test",
                    email="new.student@example.test",
                    display_name="New Student",
                    phone="9111111112",
                    hashed_password=pwd.hash("old-password"),
                    role="student",
                )
                db.add(extra_user)
                db.flush()
                db.add(Student(
                    user_id=extra_user.id,
                    full_name=extra_user.display_name,
                    email=extra_user.email,
                    college="Loyola College, Chennai",
                    department="BBA",
                ))
                db.commit()

            updated_counts, updated_department_count = update_database(test_engine, updated_credentials)
            self.assertEqual(updated_counts["student"], 51)
            self.assertEqual(updated_department_count, 51)
            with Session(test_engine) as db:
                with updated_credentials.open(newline="", encoding="utf-8") as file:
                    updated_rows = list(csv.DictReader(file))
                first_login = db.scalar(select(User).where(User.username == "test_student_01"))
                updated_row = next(row for row in updated_rows if row["Username"] == first_login.username)
                temp_pw_first = updated_row["Temporary Password"]
                self.assertGreaterEqual(len(temp_pw_first), 16)
                self.assertNotEqual(temp_pw_first, "test_student_data_1_student")
                auth = login(LoginIn(
                    username="TEST_STUDENT_01",
                    password=temp_pw_first,
                ), db)
                self.assertEqual(auth["username"], first_login.username)
                self.assertEqual(first_login.email, "stu1@example.test")
                extra_row = next(row for row in updated_rows if row["Username"] == "new.student")
                self.assertNotEqual(extra_row["Temporary Password"], "new_student_student")
                extra_auth = login(LoginIn(
                    username="new.student",
                    password=extra_row["Temporary Password"],
                ), db)
                self.assertEqual(extra_auth["username"], "new.student")
                self.assertEqual(db.scalar(select(func.count(User.id))), 78)
                self.assertEqual(db.scalar(select(func.count(Student.id))), 51)
                self.assertEqual(
                    db.scalar(select(func.count(User.id)).where(User.username.like("%@%"))),
                    0,
                )

            test_engine.dispose()


if __name__ == "__main__":
    unittest.main()
