import unittest
from datetime import date, timedelta

from fastapi import HTTPException
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.main import (
    api_session_token,
    app,
    assign_career_mentor,
    create_career_guidance_request,
    create_career_opportunity,
    create_career_skill,
    get_career_growth_dashboard,
    get_career_guidance_request,
    list_career_opportunities,
    list_public_career_profiles,
    moderate_career_opportunity,
    update_career_growth_profile,
    update_career_guidance_status,
)
from app.database import get_db
from app.models import (
    Alumni,
    AlumniCareerDevelopment,
    AlumniCareerSkillPlan,
    Base,
    CareerGuidanceHistory,
    CareerOpportunity,
    InAppNotification,
    Student,
    User,
)
from app.schemas import (
    AlumniCareerDevelopmentIn,
    AlumniCareerSkillPlanIn,
    CareerGuidanceAssignmentIn,
    CareerGuidanceRequestIn,
    CareerGuidanceStatusIn,
    CareerOpportunityIn,
    CareerOpportunityStatusIn,
)


class AlumniCareerGrowthTests(unittest.TestCase):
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
            username="career.alumni",
            email="career@example.org",
            display_name="Career Alumni",
            password_hash="existing-hash",
            role="alumni",
            active=True,
        )
        self.mentor = User(
            username="career.mentor",
            email="mentor@example.org",
            display_name="Career Mentor",
            password_hash="mentor-hash",
            role="alumni",
            active=True,
        )
        self.admin = User(
            username="career.admin",
            email="career-admin@example.org",
            display_name="Career Admin",
            password_hash="admin-hash",
            role="admin",
            active=True,
        )
        self.student_user = User(
            username="career.student",
            email="student-career@example.org",
            display_name="Student",
            password_hash="student-hash",
            role="student",
            active=True,
        )
        self.db.add_all([self.alumni_user, self.mentor, self.admin, self.student_user])
        self.db.flush()
        student = Student(user_id=self.alumni_user.id, full_name=self.alumni_user.display_name)
        mentor_student = Student(user_id=self.mentor.id, full_name=self.mentor.display_name)
        self.db.add_all([student, mentor_student])
        self.db.flush()
        self.alumni = Alumni(
            user_id=self.alumni_user.id,
            student_id=student.id,
            full_name=self.alumni_user.display_name,
            batch="2024",
            department="Engineering",
        )
        mentor_profile = Alumni(
            user_id=self.mentor.id,
            student_id=mentor_student.id,
            full_name=self.mentor.display_name,
        )
        self.db.add_all([self.alumni, mentor_profile])
        self.db.commit()

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    def opportunity_data(self, **overrides):
        values = {
            "title": "Junior data analyst",
            "opportunity_type": "Job",
            "company_organization": "Maatram Careers",
            "description": "A suitable entry-level opportunity for an interested graduate.",
            "required_skills": ["Python", "Data analysis"],
            "eligibility": "Recent graduates",
            "location": "Chennai",
            "work_mode": "Hybrid",
            "experience_requirement": "0-2 years",
            "application_deadline": date.today() + timedelta(days=14),
            "external_application_url": "https://careers.example.org/jobs/1",
            "contact_information": "careers@example.org",
            "status": "Published",
        }
        values.update(overrides)
        return CareerOpportunityIn(**values)

    def test_completion_and_public_directory_respect_visibility(self):
        profile = update_career_growth_profile(
            AlumniCareerDevelopmentIn(
                career_goals=["Looking for a Job"],
                current_career_status="Seeking Job",
                current_domain="Data",
                skills_to_improve=["Python"],
                preferred_work_location="Chennai",
                expected_salary_range="Private",
                career_challenges="Private details",
                profile_visibility="Public to Alumni Community",
            ),
            self.alumni_user,
            self.db,
        )
        self.assertEqual(profile["completion"]["percentage"], 80)
        self.assertEqual(profile["completion"]["readiness_status"], "Ready to explore")
        self.assertEqual(
            self.db.scalar(select(AlumniCareerDevelopment)).profile_visibility,
            "Public to Alumni Community",
        )
        dashboard = get_career_growth_dashboard(self.alumni_user, self.db)
        self.assertEqual(dashboard["profile"]["expected_salary_range"], "Private")
        directory = list_public_career_profiles("", "", "", self.mentor, self.db)
        self.assertEqual(directory[0]["full_name"], "Career Alumni")
        self.assertNotIn("expected_salary_range", directory[0])

    def test_skills_require_valid_completion_and_record_milestone(self):
        with self.assertRaises(ValidationError):
            AlumniCareerSkillPlanIn(skill_name="Python", status="Completed", progress_percent=80)
        skill = create_career_skill(
            AlumniCareerSkillPlanIn(
                skill_name="Python",
                status="Completed",
                progress_percent=100,
                resource_url="https://learn.example.org/python",
            ),
            self.alumni_user,
            self.db,
        )
        self.assertEqual(skill["status"], "Completed")
        self.assertIsNotNone(self.db.scalar(select(AlumniCareerSkillPlan)).completed_at)
        notification = self.db.scalar(select(InAppNotification).where(
            InAppNotification.user_id == self.alumni_user.id,
            InAppNotification.title == "Learning milestone achieved",
        ))
        self.assertIsNotNone(notification)

    def test_private_guidance_requires_authorized_viewer_and_assignment_history(self):
        request = create_career_guidance_request(
            CareerGuidanceRequestIn(
                preferred_mentor_domain="Product design",
                guidance_type="Career Planning",
                availability="Weekends",
                problem_description="I would like help planning a transition into product design.",
            ),
            self.alumni_user,
            self.db,
        )
        with self.assertRaises(HTTPException) as denied:
            get_career_guidance_request(request["id"], self.student_user, self.db)
        self.assertEqual(denied.exception.status_code, 404)

        assigned = assign_career_mentor(
            request["id"],
            CareerGuidanceAssignmentIn(mentor_user_id=self.mentor.id, note="Relevant experience"),
            self.admin,
            self.db,
        )
        self.assertEqual(assigned["status"], "Mentor Assigned")
        completed = update_career_guidance_status(
            request["id"],
            CareerGuidanceStatusIn(status="Completed", meeting_notes="Reviewed portfolio and next steps."),
            self.mentor,
            self.db,
        )
        self.assertEqual(completed["status"], "Completed")
        self.assertEqual(len(self.db.scalars(select(CareerGuidanceHistory)).all()), 3)

    def test_alumni_submissions_are_hidden_until_manager_approval(self):
        created = create_career_opportunity(
            self.opportunity_data(),
            self.alumni_user,
            self.db,
        )
        self.assertEqual(created["status"], "Pending Approval")
        query = {
            "search": "",
            "opportunity_type": "",
            "location": "",
            "work_mode": "",
            "skill": "",
            "page": 1,
            "page_size": 12,
            "user": self.alumni_user,
            "db": self.db,
        }
        self.assertEqual(list_career_opportunities(**query)["total"], 0)

        published = moderate_career_opportunity(
            created["id"],
            CareerOpportunityStatusIn(status="Published"),
            self.admin,
            self.db,
        )
        self.assertEqual(published["status"], "Published")
        visible = list_career_opportunities(**query)
        self.assertEqual(visible["total"], 1)
        self.assertEqual(visible["items"][0]["title"], "Junior data analyst")
        self.assertEqual(self.db.scalar(select(CareerOpportunity)).status, "Published")

    def test_students_cannot_access_alumni_career_dashboard(self):
        with self.assertRaises(HTTPException) as denied:
            get_career_growth_dashboard(self.student_user, self.db)
        self.assertEqual(denied.exception.status_code, 403)

    def test_http_profile_opportunity_approval_and_role_access(self):
        def override_db():
            yield self.db

        app.dependency_overrides[get_db] = override_db
        client = TestClient(app)
        alumni_headers = {"Authorization": f"Bearer {api_session_token(self.alumni_user)}"}
        admin_headers = {"Authorization": f"Bearer {api_session_token(self.admin)}"}
        student_headers = {"Authorization": f"Bearer {api_session_token(self.student_user)}"}
        try:
            profile_response = client.put(
                "/api/alumni/career-growth/profile",
                headers=alumni_headers,
                json={
                    "career_goals": ["Looking for a Job"],
                    "current_career_status": "Seeking Job",
                    "current_domain": "Data",
                    "skills_to_improve": ["Python"],
                    "preferred_work_location": "Chennai",
                    "profile_visibility": "Private Profile",
                },
            )
            self.assertEqual(profile_response.status_code, 200)
            self.assertEqual(profile_response.json()["completion"]["percentage"], 80)

            denied = client.get("/api/alumni/career-growth/dashboard", headers=student_headers)
            self.assertEqual(denied.status_code, 403)

            created = client.post(
                "/api/career-growth/opportunities",
                headers=alumni_headers,
                json=self.opportunity_data().model_dump(mode="json"),
            )
            self.assertEqual(created.status_code, 201)
            self.assertEqual(created.json()["status"], "Pending Approval")
            self.assertEqual(
                client.get("/api/career-growth/opportunities", headers=alumni_headers).json()["total"],
                0,
            )

            published = client.patch(
                f"/api/admin/career-growth/opportunities/{created.json()['id']}/status",
                headers=admin_headers,
                json={"status": "Published"},
            )
            self.assertEqual(published.status_code, 200)
            self.assertEqual(
                client.get("/api/career-growth/opportunities", headers=alumni_headers).json()["total"],
                1,
            )
        finally:
            app.dependency_overrides.pop(get_db, None)


if __name__ == "__main__":
    unittest.main()
