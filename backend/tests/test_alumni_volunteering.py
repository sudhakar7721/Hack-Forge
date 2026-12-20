import unittest
from datetime import date, timedelta

from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import get_db
from app.main import (
    api_session_token,
    app,
    create_volunteering_opportunity,
    get_my_alumni_profile,
    get_my_volunteering_dashboard,
    get_volunteering_management,
    list_alumni,
    list_alumni_posts,
    register_for_volunteering_opportunity,
    report_volunteering_contribution,
    review_volunteering_contribution,
    review_volunteering_registration,
    update_my_volunteering_profile,
)
from app.models import (
    Alumni,
    AlumniVolunteerBadge,
    AlumniVolunteerContribution,
    AlumniVolunteerOpportunity,
    AlumniVolunteerRegistration,
    AlumniVolunteerProfile,
    AlumniCommunityPost,
    Base,
    InAppNotification,
    Student,
    User,
)
from app.schemas import (
    AlumniVolunteerContributionIn,
    AlumniVolunteerContributionReviewIn,
    AlumniVolunteerOpportunityIn,
    AlumniVolunteerProfileIn,
    AlumniVolunteerRegistrationDecisionIn,
)


class AlumniVolunteeringTests(unittest.TestCase):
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
            username="volunteer.alumni",
            email="volunteer@example.org",
            display_name="Volunteer Alumni",
            password_hash="existing-hash",
            role="alumni",
            active=True,
        )
        self.admin = User(
            username="volunteer.admin",
            email="admin@example.org",
            display_name="Volunteer Admin",
            password_hash="admin-hash",
            role="admin",
            active=True,
        )
        self.core = User(
            username="volunteer.core",
            email="core@example.org",
            display_name="Volunteer Core",
            password_hash="core-hash",
            role="core",
            active=True,
        )
        self.student_user = User(
            username="volunteer.student",
            email="student@example.org",
            display_name="Student",
            password_hash="student-hash",
            role="student",
            active=True,
        )
        self.db.add_all([self.alumni_user, self.admin, self.core, self.student_user])
        self.db.flush()
        student = Student(user_id=self.alumni_user.id, full_name=self.alumni_user.display_name)
        self.db.add(student)
        self.db.flush()
        self.alumni = Alumni(
            user_id=self.alumni_user.id,
            student_id=student.id,
            full_name=self.alumni_user.display_name,
        )
        self.db.add(self.alumni)
        self.db.commit()

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    def opportunity_data(self, **overrides):
        today = date.today()
        values = {
            "title": "Mock interview day",
            "description": "Review student interview skills and provide useful feedback.",
            "project_name": "Career readiness",
            "category": "Mock Interviews",
            "required_skills": ["Interviewing", "Communication"],
            "location": "Chennai",
            "participation_mode": "Hybrid",
            "required_volunteers": 3,
            "start_date": today + timedelta(days=4),
            "end_date": today + timedelta(days=5),
            "registration_deadline": today + timedelta(days=3),
            "contact_person": "Maatram Careers",
        }
        values.update(overrides)
        return AlumniVolunteerOpportunityIn(**values)

    def test_profile_registration_awards_only_registered_badge_and_persists(self):
        response = update_my_volunteering_profile(
            AlumniVolunteerProfileIn(
                interests=["Mentoring Juniors", "Other Volunteering Activities"],
                other_interest="Translate career guides",
                availability="Monthly",
                preferred_days=["Saturday"],
                available_hours=4,
                participation_mode="Both",
            ),
            self.alumni_user,
            self.db,
        )

        self.assertEqual(response["profile"]["availability"], "Monthly")
        self.assertEqual(
            [badge["badge_type"] for badge in response["badges"]],
            ["Registered Volunteer"],
        )
        dashboard = get_my_volunteering_dashboard(self.alumni_user, self.db)
        self.assertEqual(dashboard["profile"]["other_interest"], "Translate career guides")
        self.assertEqual(self.db.scalar(select(AlumniVolunteerProfile)).user_id, self.alumni_user.id)
        notification = self.db.scalar(select(InAppNotification).where(
            InAppNotification.user_id == self.alumni_user.id
        ))
        self.assertEqual(notification.notification_type, "volunteer_registration")

    def test_opportunity_registration_review_and_verified_badges(self):
        opportunity = create_volunteering_opportunity(
            self.opportunity_data(),
            self.admin,
            self.db,
        )
        registration = register_for_volunteering_opportunity(
            opportunity["id"],
            self.alumni_user,
            self.db,
        )
        self.assertEqual(registration["status"], "Pending")
        with self.assertRaises(HTTPException) as duplicate:
            register_for_volunteering_opportunity(
                opportunity["id"],
                self.alumni_user,
                self.db,
            )
        self.assertEqual(duplicate.exception.status_code, 409)

        approved = review_volunteering_registration(
            registration["id"],
            AlumniVolunteerRegistrationDecisionIn(status="Approved", note="Confirmed"),
            self.core,
            self.db,
        )
        self.assertEqual(approved["status"], "Approved")

        contribution = report_volunteering_contribution(
            AlumniVolunteerContributionIn(
                opportunity_id=opportunity["id"],
                title="Hosted mock interviews",
                category="Mock Interviews",
                description="Reviewed interview answers and provided action items.",
                contribution_date=date.today(),
            ),
            self.alumni_user,
            self.db,
        )
        self.assertEqual(contribution["status"], "Pending")
        self.assertEqual(
            self.db.scalar(select(AlumniVolunteerContribution)).status,
            "Pending",
        )
        verified = review_volunteering_contribution(
            contribution["id"],
            AlumniVolunteerContributionReviewIn(
                status="Verified",
                note="Attendance confirmed",
                badge_types=["Placement Supporter"],
            ),
            self.core,
            self.db,
        )
        self.assertEqual(verified["status"], "Verified")
        self.assertEqual(
            {badge.badge_type for badge in self.db.scalars(select(AlumniVolunteerBadge)).all()},
            {"Registered Volunteer", "Active Volunteer", "Placement Supporter"},
        )
        self.assertEqual(
            self.db.scalar(select(AlumniVolunteerRegistration)).status,
            "Completed",
        )
        self.assertEqual(
            {badge["badge_type"] for badge in get_my_volunteering_dashboard(self.alumni_user, self.db)["badges"]},
            {"Registered Volunteer", "Active Volunteer", "Placement Supporter"},
        )
        self.alumni.profile_visibility = "Public to Alumni Community"
        self.db.add(AlumniCommunityPost(
            user_id=self.alumni_user.id,
            alumni_name=self.alumni_user.display_name,
            title="A volunteering update",
            body="My contribution was verified.",
        ))
        self.db.commit()
        profile = get_my_alumni_profile(self.alumni_user, self.db)
        directory = list_alumni(self.alumni_user, self.db)
        community = list_alumni_posts(self.alumni_user, self.db)["items"]
        expected_badges = {"Registered Volunteer", "Active Volunteer", "Placement Supporter"}
        self.assertEqual({badge["badge_type"] for badge in profile["volunteer_badges"]}, expected_badges)
        self.assertEqual({badge["badge_type"] for badge in directory[0]["volunteer_badges"]}, expected_badges)
        self.assertEqual({badge["badge_type"] for badge in community[0]["volunteer_badges"]}, expected_badges)
        notification_types = {
            notification.notification_type
            for notification in self.db.scalars(select(InAppNotification).where(
                InAppNotification.user_id == self.alumni_user.id
            )).all()
        }
        self.assertIn("volunteer_registration", notification_types)
        self.assertIn("volunteer_contribution", notification_types)

    def test_manager_access_core_role_and_pending_records_are_surfaced(self):
        opportunity = create_volunteering_opportunity(
            self.opportunity_data(),
            self.admin,
            self.db,
        )
        register_for_volunteering_opportunity(
            opportunity["id"],
            self.alumni_user,
            self.db,
        )
        management = get_volunteering_management(search="Volunteer Alumni", user=self.core, db=self.db)
        self.assertEqual(management["stats"]["pending_registrations"], 1)
        self.assertEqual(management["profiles"][0]["alumni_name"], "Volunteer Alumni")
        self.assertEqual(management["registrations"][0]["status"], "Pending")

        with self.assertRaises(HTTPException) as denied:
            get_volunteering_management(search="", user=self.student_user, db=self.db)
        self.assertEqual(denied.exception.status_code, 403)

    def test_http_permissions_and_invalid_custom_interest(self):
        with self.assertRaises(ValueError):
            AlumniVolunteerProfileIn(
                interests=["Other Volunteering Activities"],
                other_interest="",
            )

        def override_db():
            yield self.db

        app.dependency_overrides[get_db] = override_db
        client = TestClient(app)
        try:
            student_headers = {
                "Authorization": f"Bearer {api_session_token(self.student_user)}",
            }
            denied = client.get("/api/volunteering/management", headers=student_headers)
            self.assertEqual(denied.status_code, 403)
            denied_create = client.post(
                "/api/volunteering/opportunities",
                headers=student_headers,
                json=self.opportunity_data().model_dump(mode="json"),
            )
            self.assertEqual(denied_create.status_code, 403)

            admin_headers = {
                "Authorization": f"Bearer {api_session_token(self.admin)}",
            }
            created = client.post(
                "/api/volunteering/opportunities",
                headers=admin_headers,
                json=self.opportunity_data().model_dump(mode="json"),
            )
            self.assertEqual(created.status_code, 201)
            self.assertEqual(created.json()["remaining_slots"], 3)

            alumni_headers = {
                "Authorization": f"Bearer {api_session_token(self.alumni_user)}",
            }
            saved_profile = client.put(
                "/api/alumni/volunteering/profile",
                headers=alumni_headers,
                json={
                    "interests": ["Mentoring Juniors"],
                    "availability": "Monthly",
                    "preferred_days": ["Saturday"],
                    "participation_mode": "Both",
                },
            )
            self.assertEqual(saved_profile.status_code, 200)
            self.assertEqual(saved_profile.json()["badges"][0]["badge_type"], "Registered Volunteer")
            registration = client.post(
                f"/api/volunteering/opportunities/{created.json()['id']}/register",
                headers=alumni_headers,
            )
            self.assertEqual(registration.status_code, 201)
            self.assertEqual(registration.json()["status"], "Pending")
            self.assertEqual(
                client.get("/api/notifications", headers=alumni_headers).json()[0]["notification_type"],
                "volunteer_registration",
            )
        finally:
            app.dependency_overrides.pop(get_db, None)


if __name__ == "__main__":
    unittest.main()
