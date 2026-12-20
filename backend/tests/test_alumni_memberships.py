import unittest

from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.main import (
    api_session_token,
    app,
    get_alumni_membership_benefits,
    get_my_alumni_membership,
    list_alumni_memberships,
    register_alumni_membership,
    require_admin,
    update_alumni_membership_status,
    update_my_alumni_membership,
)
from app.database import get_db
from app.models import Alumni, AlumniMembership, Base, InAppNotification, Student, User
from app.schemas import AlumniMembershipIn, AlumniMembershipStatusIn


class AlumniMembershipTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(self.engine)
        self.session_factory = sessionmaker(bind=self.engine, autoflush=False, autocommit=False)
        self.db: Session = self.session_factory()
        self.alumni_user = User(
            username="alumni.one",
            email="account@example.org",
            display_name="Alumni One",
            phone="+1 555 123 4567",
            password_hash="existing-hash",
            role="alumni",
            active=True,
        )
        self.admin = User(
            username="admin.one",
            email="admin@example.org",
            display_name="Admin",
            password_hash="admin-hash",
            role="admin",
            active=True,
        )
        self.student_user = User(
            username="student.one",
            email="student@example.org",
            display_name="Student One",
            password_hash="student-hash",
            role="student",
            active=True,
        )
        self.db.add_all([self.alumni_user, self.admin, self.student_user])
        self.db.commit()

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    def profile(self, **overrides):
        values = {
            "full_name": "Alumni One",
            "batch": "2019–2022",
            "department": "Computer Science",
            "passing_year": 2022,
            "phone": "+1 555 123 4567",
            "personal_email": "personal@example.org",
            "current_city": "Chennai",
            "linkedin_profile": "https://www.linkedin.com/in/alumni-one",
            "career_status": "Employed",
            "volunteering_interests": ["Mentoring juniors", "Guest speaking"],
            "career_support_interests": ["Job referrals", "Career guidance"],
        }
        values.update(overrides)
        return AlumniMembershipIn(**values)

    def test_registration_persists_profile_and_notification_without_duplicate_account(self):
        response = register_alumni_membership(self.profile(), self.alumni_user, self.db)

        self.assertEqual(response["membership"]["membership_status"], "Pending")
        self.assertEqual(response["membership"]["profile_completion_percentage"], 100)
        self.assertNotIn("password_hash", response["membership"])
        self.assertEqual(self.db.scalar(select(AlumniMembership)).user_id, self.alumni_user.id)
        self.assertEqual(self.db.scalar(select(func.count(AlumniMembership.id))), 1)
        notification = self.db.scalar(select(InAppNotification).where(
            InAppNotification.user_id == self.alumni_user.id
        ))
        self.assertEqual(notification.notification_type, "alumni_membership")
        self.assertEqual(self.alumni_user.role, "alumni")
        self.assertEqual(self.alumni_user.email, "account@example.org")
        self.assertEqual(self.alumni_user.password_hash, "existing-hash")

        with self.assertRaises(HTTPException) as duplicate:
            register_alumni_membership(self.profile(), self.alumni_user, self.db)
        self.assertEqual(duplicate.exception.status_code, 409)

    def test_membership_profile_can_be_updated_and_admin_can_activate_it(self):
        register_alumni_membership(self.profile(), self.alumni_user, self.db)
        updated = self.profile(current_city="Coimbatore", career_support_interests=["Upskilling"])
        response = update_my_alumni_membership(updated, self.alumni_user, self.db)
        self.assertEqual(response["membership"]["current_city"], "Coimbatore")
        self.assertEqual(response["membership"]["career_support_interests"], ["Upskilling"])

        admin_result = list_alumni_memberships(search="Coimbatore", _=self.admin, db=self.db)
        self.assertEqual(admin_result["summary"]["total_alumni"], 1)
        self.assertEqual(admin_result["summary"]["pending_members"], 1)
        self.assertEqual(len(admin_result["members"]), 1)
        self.assertEqual(admin_result["members"][0]["personal_email"], "personal@example.org")

        status = update_alumni_membership_status(
            self.alumni_user.id,
            AlumniMembershipStatusIn(membership_status="Active"),
            self.admin,
            self.db,
        )
        self.assertEqual(status["membership_status"], "Active")
        self.assertEqual(get_my_alumni_membership(self.alumni_user, self.db)["membership_status"], "Active")

    def test_existing_linked_alumni_profile_is_updated_not_duplicated(self):
        student = Student(user_id=self.alumni_user.id, full_name="Alumni One")
        self.db.add(student)
        self.db.flush()
        profile = Alumni(
            student_id=student.id,
            user_id=self.alumni_user.id,
            full_name="Alumni One",
            department="Old Department",
        )
        self.db.add(profile)
        self.db.commit()

        register_alumni_membership(self.profile(department="Physics"), self.alumni_user, self.db)
        self.db.refresh(profile)
        self.assertEqual(profile.department, "Physics")
        self.assertEqual(profile.personal_email, "personal@example.org")
        self.assertEqual(len(self.db.scalars(select(Alumni)).all()), 1)
        self.assertEqual(self.db.scalar(select(AlumniMembership)).alumni_id, profile.id)

    def test_non_alumni_cannot_view_or_register_and_admin_cannot_activate_unregistered_user(self):
        with self.assertRaises(HTTPException) as benefits_denied:
            get_alumni_membership_benefits(self.student_user)
        self.assertEqual(benefits_denied.exception.status_code, 403)
        with self.assertRaises(HTTPException) as membership_denied:
            register_alumni_membership(self.profile(), self.student_user, self.db)
        self.assertEqual(membership_denied.exception.status_code, 403)
        with self.assertRaises(HTTPException) as status_denied:
            update_alumni_membership_status(
                self.alumni_user.id,
                AlumniMembershipStatusIn(membership_status="Active"),
                self.admin,
                self.db,
            )
        self.assertEqual(status_denied.exception.status_code, 409)
        with self.assertRaises(HTTPException) as role_denied:
            require_admin(self.student_user)
        self.assertEqual(role_denied.exception.status_code, 403)

    def test_http_routes_enforce_roles_and_keep_registration_notification(self):
        def override_db():
            yield self.db

        app.dependency_overrides[get_db] = override_db
        client = TestClient(app)
        try:
            alumni_headers = {"Authorization": f"Bearer {api_session_token(self.alumni_user)}"}
            registered = client.post(
                "/api/alumni/membership",
                headers=alumni_headers,
                json=self.profile().model_dump(),
            )
            self.assertEqual(registered.status_code, 200)
            self.assertEqual(registered.json()["membership"]["membership_status"], "Pending")
            notifications = client.get("/api/notifications", headers=alumni_headers)
            self.assertEqual(notifications.status_code, 200)
            self.assertEqual(notifications.json()[0]["notification_type"], "alumni_membership")

            student_headers = {"Authorization": f"Bearer {api_session_token(self.student_user)}"}
            denied = client.get("/api/admin/alumni-memberships", headers=student_headers)
            self.assertEqual(denied.status_code, 403)

            admin_headers = {"Authorization": f"Bearer {api_session_token(self.admin)}"}
            members = client.get("/api/admin/alumni-memberships", headers=admin_headers)
            self.assertEqual(members.status_code, 200)
            self.assertEqual(members.json()["summary"]["pending_members"], 1)
        finally:
            app.dependency_overrides.pop(get_db, None)
if __name__ == "__main__":
    unittest.main()
