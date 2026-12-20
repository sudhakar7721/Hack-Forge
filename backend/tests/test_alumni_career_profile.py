import asyncio
import io
import unittest

from fastapi import HTTPException, UploadFile
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.main import (
    api_session_token,
    app,
    get_alumni_profile_photo,
    get_alumni_public_profile,
    get_alumni_public_timeline,
    get_my_alumni_profile,
    get_my_alumni_timeline,
    list_admin_alumni_profiles,
    profile_completion,
    update_alumni_timeline_event,
    update_my_alumni_profile,
    update_my_professional_profile,
    create_alumni_timeline_event,
    delete_alumni_timeline_event,
    upload_alumni_profile_photo,
    upload_alumni_resume,
)
from app.database import get_db
from app.models import Alumni, AlumniProfessionalProfile, AlumniTimelineEvent, Base, User
from app.schemas import AlumniProfileIn, AlumniProfessionalProfileIn, AlumniTimelineEventIn


class AlumniCareerProfileTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(self.engine)
        self.session_factory = sessionmaker(bind=self.engine, autoflush=False, autocommit=False)
        self.db: Session = self.session_factory()
        self.owner = User(
            username="career.alumni",
            email="career@example.org",
            display_name="Career Alumni",
            phone="15551234567",
            password_hash="existing-hash",
            role="alumni",
            active=True,
        )
        self.other = User(
            username="other.alumni",
            email="other@example.org",
            display_name="Other Alumni",
            password_hash="other-hash",
            role="alumni",
            active=True,
        )
        self.admin = User(
            username="career.admin",
            email="admin@example.org",
            display_name="Career Admin",
            password_hash="admin-hash",
            role="admin",
            active=True,
        )
        self.core = User(
            username="career.core",
            email="core@example.org",
            display_name="Career Core",
            password_hash="core-hash",
            role="core",
            active=True,
        )
        self.owner_profile = Alumni(
            user_id=None,
            full_name="Career Alumni",
            phone="15551234567",
            personal_email="personal@example.org",
            current_city="Chennai",
            career_status="Working",
            profile_visibility="Private Profile",
        )
        self.other_profile = Alumni(
            user_id=self.other.id if self.other.id else None,
            full_name="Other Alumni",
            profile_visibility="Private Profile",
        )
        self.db.add_all([self.owner, self.other, self.admin, self.core])
        self.db.flush()
        self.owner_profile.user_id = self.owner.id
        self.other_profile.user_id = self.other.id
        self.db.add_all([self.owner_profile, self.other_profile])
        self.db.commit()
        self.db.refresh(self.owner_profile)
        self.db.refresh(self.other_profile)

    def tearDown(self):
        app.dependency_overrides.pop(get_db, None)
        self.db.close()
        self.engine.dispose()

    def personal_data(self, **overrides):
        values = {
            "full_name": "Career Alumni Updated",
            "batch": "2018–2021",
            "department": "Computer Science",
            "passing_year": 2021,
            "phone": "+1 555 123 4567",
            "personal_email": "private@example.org",
            "current_city": "Coimbatore",
            "linkedin_profile": "https://www.linkedin.com/in/career-alumni",
            "career_status": "Working",
            "other_ngo_volunteering": "Community tutoring",
            "extracurricular_activities": "Debate",
            "event_emcee": "Annual meet",
            "volunteering_management": "Placement workshop",
            "other_programs": "Career webinar",
            "community_contributions": "Mentoring",
            "profile_visibility": "Public to Alumni Community",
        }
        values.update(overrides)
        return AlumniProfileIn(**values)

    def professional_data(self, **overrides):
        values = {
            "current_company": "Maatram Tech",
            "designation": "Senior Engineer",
            "industry": "Technology",
            "years_experience": 5,
            "professional_skills": ["Python", "Mentoring"],
            "work_location": "Hybrid",
            "previous_company": "Previous Inc",
            "previous_job_role": "Engineer",
            "career_summary": "Building useful products.",
            "github_profile": "https://github.com/career-alumni",
            "portfolio_website": "https://portfolio.example.org",
            "certifications": "Cloud certification",
            "professional_achievements": "Led a successful release.",
        }
        values.update(overrides)
        return AlumniProfessionalProfileIn(**values)

    def test_personal_and_professional_profiles_persist_and_completion_is_calculated(self):
        initial = get_my_alumni_profile(self.owner, self.db)
        self.assertIn("Profile photo", initial["profile_completion"]["missing_details"])
        before = initial["profile_completion"]["percentage"]

        updated = update_my_alumni_profile(self.personal_data(), self.owner, self.db)
        career = update_my_professional_profile(self.professional_data(), self.owner, self.db)
        self.db.refresh(self.owner_profile)

        self.assertEqual(self.owner.display_name, "Career Alumni Updated")
        self.assertEqual(self.owner_profile.personal_email, "private@example.org")
        self.assertEqual(self.owner_profile.current_company, "Maatram Tech")
        self.assertEqual(career["professional"]["work_location"], "Hybrid")
        self.assertGreater(updated["profile"]["profile_completion"]["percentage"], before)
        self.assertGreater(career["profile_completion"]["percentage"], updated["profile"]["profile_completion"]["percentage"])
        self.assertEqual(
            get_my_alumni_profile(self.owner, self.db)["professional"]["professional_skills"],
            ["Python", "Mentoring"],
        )

    def test_directory_respects_visibility_and_never_returns_contact_details(self):
        update_my_alumni_profile(
            self.personal_data(profile_visibility="Private Profile"),
            self.owner,
            self.db,
        )
        update_my_professional_profile(self.professional_data(), self.owner, self.db)
        private_profile = get_alumni_public_profile(self.owner_profile.id, self.owner, self.db)
        self.assertEqual(private_profile["phone"], "+1 555 123 4567")
        with self.assertRaises(HTTPException) as hidden:
            get_alumni_public_profile(self.owner_profile.id, self.other, self.db)
        self.assertEqual(hidden.exception.status_code, 404)

        update_my_alumni_profile(
            self.personal_data(profile_visibility="Public to Alumni Community"),
            self.owner,
            self.db,
        )
        community_profile = get_alumni_public_profile(self.owner_profile.id, self.other, self.db)
        self.assertIsNone(community_profile["phone"])
        self.assertIsNone(community_profile["personal_email"])
        self.assertFalse(community_profile["professional"]["has_resume"])
        admin_profiles = list_admin_alumni_profiles(search="Senior Engineer", _=self.admin, db=self.db)
        self.assertTrue(any(item["id"] == self.owner_profile.id for item in admin_profiles))
        self.assertIsNone(admin_profiles[0]["phone"])

    def test_timeline_crud_and_public_visibility(self):
        update_my_alumni_profile(self.personal_data(profile_visibility="Public to Alumni Community"), self.owner, self.db)
        public_event = create_alumni_timeline_event(
            AlumniTimelineEventIn(
                event_type="Graduation",
                title="Graduated",
                organization="Maatram College",
                event_date="2021-05-01",
                visibility="Public",
            ),
            self.owner,
            self.db,
        )
        private_event = create_alumni_timeline_event(
            AlumniTimelineEventIn(
                event_type="First Job",
                title="Joined privately",
                event_date="2022-01-01",
                visibility="Private",
            ),
            self.owner,
            self.db,
        )
        other_events = get_alumni_public_timeline(self.owner_profile.id, self.other, self.db)
        self.assertEqual([event["title"] for event in other_events], ["Graduated"])
        self.assertEqual(len(get_my_alumni_timeline(self.owner, self.db)), 2)

        changed = update_alumni_timeline_event(
            public_event["id"],
            AlumniTimelineEventIn(
                event_type="Graduation",
                title="Graduated with honors",
                organization="Maatram College",
                event_date="2021-05-01",
                visibility="Public",
            ),
            self.owner,
            self.db,
        )
        self.assertEqual(changed["title"], "Graduated with honors")
        with self.assertRaises(HTTPException):
            update_alumni_timeline_event(
                private_event["id"],
                AlumniTimelineEventIn(
                    event_type="First Job",
                    title="Unauthorized edit",
                    event_date="2022-01-01",
                ),
                self.other,
                self.db,
            )
        delete_alumni_timeline_event(public_event["id"], self.owner, self.db)
        self.assertEqual(len(get_my_alumni_timeline(self.owner, self.db)), 1)

    def test_profile_photo_and_resume_are_stored_in_database_and_protected(self):
        photo = UploadFile(filename="portrait.png", file=io.BytesIO(b"\x89PNG\r\n\x1a\nprofile-image"))
        asyncio.run(upload_alumni_profile_photo(photo, self.owner, self.db))
        stored_photo = get_alumni_profile_photo(self.owner_profile.id, self.owner, self.db)
        self.assertEqual(stored_photo.media_type, "image/png")
        with self.assertRaises(HTTPException) as private_photo:
            get_alumni_profile_photo(self.owner_profile.id, self.other, self.db)
        self.assertEqual(private_photo.exception.status_code, 404)

        resume = UploadFile(filename="resume.pdf", file=io.BytesIO(b"%PDF-1.7 profile-resume"))
        asyncio.run(upload_alumni_resume(resume, self.owner, self.db))
        self.assertTrue(self.db.scalar(select(AlumniProfessionalProfile)).resume_data.startswith(b"%PDF-"))
        with self.assertRaises(HTTPException):
            asyncio.run(upload_alumni_profile_photo(
                UploadFile(filename="invalid.png", file=io.BytesIO(b"not-a-png")),
                self.owner,
                self.db,
            ))

    def test_authenticated_http_profile_routes_and_admin_privacy(self):
        def override_db():
            yield self.db

        app.dependency_overrides[get_db] = override_db
        from fastapi.testclient import TestClient

        client = TestClient(app)
        owner_headers = {"Authorization": f"Bearer {api_session_token(self.owner)}"}
        response = client.get("/api/alumni/profile/me", headers=owner_headers)
        self.assertEqual(response.status_code, 200)
        self.assertIn("profile_completion", response.json())
        outsider_headers = {"Authorization": f"Bearer {api_session_token(self.other)}"}
        hidden = client.get(f"/api/alumni/{self.owner_profile.id}/profile", headers=outsider_headers)
        self.assertEqual(hidden.status_code, 404)
        admin_headers = {"Authorization": f"Bearer {api_session_token(self.admin)}"}
        admin_list = client.get("/api/admin/alumni-profiles", headers=admin_headers)
        self.assertEqual(admin_list.status_code, 200)
        self.assertIsNone(admin_list.json()[0]["personal_email"])


if __name__ == "__main__":
    unittest.main()
