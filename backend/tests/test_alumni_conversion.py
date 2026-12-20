import unittest
from unittest.mock import patch

from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy import create_engine, inspect, select, text
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.main import (
    api_session_token,
    authenticated_user,
    decide_alumni_conversion,
    get_notifications,
    require_admin,
    submit_course_completion,
    verify_course_completion,
)
from app.main import migrate_schema
from app.models import Alumni, AlumniConversionHistory, Base, InAppNotification, Student, User
from app.schemas import ConversionDecisionIn, CourseCompletionIn


class AlumniConversionTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(self.engine)
        self.session_factory = sessionmaker(bind=self.engine, autoflush=False, autocommit=False)
        self.db = self.session_factory()
        self.student_user = User(
            username="student.one",
            email="student@example.org",
            display_name="Student One",
            phone="1234567890",
            password_hash="existing-password-hash",
            role="student",
            active=True,
        )
        self.admin = User(
            username="admin.one",
            email="admin@example.org",
            display_name="Admin One",
            password_hash="admin-password-hash",
            role="admin",
            active=True,
        )
        self.db.add_all([self.student_user, self.admin])
        self.db.flush()
        self.student = Student(
            user_id=self.student_user.id,
            full_name="Student One",
            course="B.Sc Physics",
            department="Physics",
            course_completion_status="Completed",
            passed_out_year="2025",
            passing_month="April",
        )
        self.db.add(self.student)
        self.db.commit()
        self.db.refresh(self.student)

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    def test_approval_converts_existing_account_and_persists_notification(self):
        verify_course_completion(self.student.id, self.admin, self.db)
        response = decide_alumni_conversion(
            self.student.id,
            ConversionDecisionIn(decision="Approved"),
            self.admin,
            self.db,
        )

        self.db.refresh(self.student_user)
        self.db.refresh(self.student)
        alumni = self.db.scalar(select(Alumni).where(Alumni.student_id == self.student.id))
        notifications = get_notifications(self.student_user, self.db)
        history = self.db.scalars(
            select(AlumniConversionHistory).where(AlumniConversionHistory.student_id == self.student.id)
        ).all()

        self.assertEqual(response["student"]["alumni_conversion_status"], "Converted")
        self.assertEqual(self.student_user.role, "alumni")
        self.assertEqual(self.student_user.username, "student.one")
        self.assertEqual(self.student_user.email, "student@example.org")
        self.assertEqual(self.student_user.password_hash, "existing-password-hash")
        self.assertIsNotNone(alumni)
        self.assertEqual(alumni.passing_year, "2025")
        self.assertEqual(len(notifications), 1)
        self.assertEqual(notifications[0]["notification_type"], "alumni_conversion")
        self.assertEqual(len([event for event in history if event.action == "converted"]), 1)

        with self.assertRaises(HTTPException) as duplicate:
            decide_alumni_conversion(
                self.student.id,
                ConversionDecisionIn(decision="Approved"),
                self.admin,
                self.db,
            )
        self.assertEqual(duplicate.exception.status_code, 409)

    def test_rejection_does_not_change_role_or_create_alumni_profile(self):
        verify_course_completion(self.student.id, self.admin, self.db)
        decide_alumni_conversion(
            self.student.id,
            ConversionDecisionIn(decision="Rejected", note="Passing certificate needs review"),
            self.admin,
            self.db,
        )

        self.db.refresh(self.student_user)
        self.db.refresh(self.student)
        self.assertEqual(self.student_user.role, "student")
        self.assertEqual(self.student.alumni_conversion_status, "Rejected")
        self.assertIsNone(self.db.scalar(select(Alumni).where(Alumni.student_id == self.student.id)))
        self.assertEqual(get_notifications(self.student_user, self.db), [])

    def test_signed_sessions_resolve_current_role_and_require_admin(self):
        token = api_session_token(self.student_user)
        self.assertEqual(authenticated_user(f"Bearer {token}", self.db).id, self.student_user.id)
        with self.assertRaises(HTTPException) as denied:
            require_admin(self.student_user)
        self.assertEqual(denied.exception.status_code, 403)
        with self.assertRaises(HTTPException) as expired:
            authenticated_user(f"Bearer {api_session_token(self.student_user, lifetime=-1)}", self.db)
        self.assertEqual(expired.exception.status_code, 401)

    def test_student_submission_resets_admin_verification(self):
        self.student.course_completion_verified = True
        self.db.commit()
        data = CourseCompletionIn(
            course="B.Sc Physics",
            department="Physics",
            course_completion_status="In Progress",
        )
        response = submit_course_completion(data, self.student_user, self.db)
        self.db.refresh(self.student)
        self.assertEqual(response["course_completion_status"], "In Progress")
        self.assertFalse(self.student.course_completion_verified)
        self.assertEqual(self.student.alumni_conversion_status, "Pending")

    def test_completed_course_requires_a_supported_passing_month(self):
        with self.assertRaises(ValidationError):
            CourseCompletionIn(
                course="B.Sc Physics",
                course_completion_status="Completed",
                passed_out_year="2025",
            )

    def test_existing_database_is_upgraded_additively(self):
        legacy_engine = create_engine("sqlite://")
        with legacy_engine.begin() as connection:
            connection.execute(text(
                "CREATE TABLE users (id INTEGER PRIMARY KEY, full_name VARCHAR(160) NOT NULL, "
                "email VARCHAR(160) NOT NULL, username VARCHAR(100) NOT NULL, phone VARCHAR(20), "
                "hashed_password VARCHAR(255) NOT NULL, role VARCHAR(30) NOT NULL, "
                "is_active BOOLEAN NOT NULL, created_at DATETIME NOT NULL)"
            ))
            connection.execute(text(
                "CREATE TABLE students (id INTEGER PRIMARY KEY, user_id INTEGER, "
                "full_name VARCHAR(160) NOT NULL, course VARCHAR(150), passed_out_year VARCHAR(20), "
                "created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP)"
            ))
            connection.execute(text(
                "CREATE TABLE alumni (id INTEGER PRIMARY KEY, student_id INTEGER, "
                "full_name VARCHAR(160) NOT NULL, created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP)"
            ))
            connection.execute(text(
                "INSERT INTO users VALUES (1, 'Student One', 'student@example.org', 'student.one', "
                "'1234567890', 'existing-hash', 'student', 1, CURRENT_TIMESTAMP)"
            ))
            connection.execute(text(
                "INSERT INTO users VALUES (2, 'Alumni One', 'alumni@example.org', 'alumni.one', "
                "'1234567891', 'alumni-hash', 'alumni', 1, CURRENT_TIMESTAMP)"
            ))
            connection.execute(text(
                "INSERT INTO students (id, user_id, full_name, course, passed_out_year) "
                "VALUES (1, 1, 'Student One', 'B.Sc Physics', '2025')"
            ))
            connection.execute(text(
                "INSERT INTO alumni (id, student_id, full_name) VALUES (1, NULL, 'Alumni One')"
            ))

        try:
            with patch("app.main.engine", legacy_engine):
                migrate_schema()
            columns = {column["name"] for column in inspect(legacy_engine).get_columns("students")}
            alumni_columns = {column["name"] for column in inspect(legacy_engine).get_columns("alumni")}
            alumni_unique_user_link = any(
                index.get("unique") and index.get("column_names") == ["user_id"]
                for index in inspect(legacy_engine).get_indexes("alumni")
            )
            with legacy_engine.connect() as connection:
                status = connection.execute(text(
                    "SELECT course_completion_status, alumni_conversion_status, passed_out_year "
                    "FROM students WHERE id=1"
                )).one()
                account = connection.execute(text(
                    "SELECT username, hashed_password FROM users WHERE id=1"
                )).one()
                alumni_account = connection.execute(text(
                    "SELECT user_id FROM alumni WHERE id=1"
                )).scalar_one()
            self.assertTrue({
                "passing_month", "course_completion_status", "course_completion_verified",
                "alumni_conversion_status",
            }.issubset(columns))
            self.assertIn("user_id", alumni_columns)
            self.assertTrue(alumni_unique_user_link)
            self.assertEqual(alumni_account, 2)
            self.assertEqual(status.course_completion_status, "In Progress")
            self.assertEqual(status.alumni_conversion_status, "Pending")
            self.assertEqual(status.passed_out_year, "2025")
            self.assertEqual(account.username, "student.one")
            self.assertEqual(account.hashed_password, "existing-hash")
        finally:
            legacy_engine.dispose()


if __name__ == "__main__":
    unittest.main()
