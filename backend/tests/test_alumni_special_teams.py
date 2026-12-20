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
    apply_for_special_team,
    create_contribution,
    create_special_team,
    decide_special_team_application,
    issue_contribution_certificate,
    public_verify_certificate,
    submit_contribution,
    verify_contribution,
)
from app.models import (
    Alumni,
    AlumniSpecialTeam,
    Base,
    ContributionCertificate,
    ContributionRecord,
    SpecialTeamApplication,
    SpecialTeamMember,
    Student,
    User,
)
from app.schemas import (
    CertificateIssueIn,
    ContributionIn,
    ContributionVerificationIn,
    SpecialTeamApplicationDecisionIn,
    SpecialTeamApplicationIn,
    SpecialTeamIn,
)


class AlumniSpecialTeamsTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(self.engine)
        self.factory = sessionmaker(bind=self.engine, autoflush=False, autocommit=False)
        self.db: Session = self.factory()
        self.alumni = User(username="impact.alumni", email="impact@example.org", display_name="Impact Alumni", password_hash="hash", role="alumni", active=True)
        self.other = User(username="impact.other", email="impact-other@example.org", display_name="Other Alumni", password_hash="hash", role="alumni", active=True)
        self.admin = User(username="impact.admin", email="impact-admin@example.org", display_name="Impact Admin", password_hash="hash", role="admin", active=True)
        self.student = User(username="impact.student", email="impact-student@example.org", display_name="Impact Student", password_hash="hash", role="student", active=True)
        self.db.add_all([self.alumni, self.other, self.admin, self.student])
        self.db.flush()
        for user in (self.alumni, self.other):
            student = Student(user_id=user.id, full_name=user.display_name)
            self.db.add(student)
            self.db.flush()
            self.db.add(Alumni(user_id=user.id, student_id=student.id, full_name=user.display_name))
        self.db.commit()

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    def create_team(self):
        return create_special_team(
            SpecialTeamIn(
                name="Tree Plantation Team",
                description="Plant and maintain saplings.",
                objectives="Expand verified green cover.",
                required_skills=["Planning", "Field work"],
            ),
            self.admin,
            self.db,
        )

    def test_team_application_approval_prevents_duplicates(self):
        team = self.create_team()
        application = apply_for_special_team(
            team["id"],
            SpecialTeamApplicationIn(
                preferred_role="Field Coordinator",
                skills="Plantation planning",
                motivation="I want to support a verified plantation drive.",
            ),
            self.alumni,
            self.db,
        )
        with self.assertRaises(HTTPException) as duplicate:
            apply_for_special_team(
                team["id"],
                SpecialTeamApplicationIn(
                    preferred_role="Volunteer",
                    skills="Field support",
                    motivation="I can help again.",
                ),
                self.alumni,
                self.db,
            )
        self.assertEqual(duplicate.exception.status_code, 409)
        approved = decide_special_team_application(
            application["id"],
            SpecialTeamApplicationDecisionIn(
                status="Approved",
                role="Field Coordinator",
                review_note="Approved after coordinator review",
            ),
            self.admin,
            self.db,
        )
        self.assertEqual(approved["status"], "Approved")
        self.assertIsNotNone(self.db.scalar(select(SpecialTeamMember)))

    def test_verified_tree_contribution_is_only_source_for_impact_and_certificate(self):
        team = self.create_team()
        contribution = create_contribution(
            ContributionIn(
                contribution_type="Tree Plantation",
                title="Community plantation drive",
                description="Planted and documented saplings with volunteers.",
                activity_date=date.today(),
                team_id=team["id"],
                location="Chennai",
                tree_count=25,
                volunteers_participated=4,
            ),
            self.alumni,
            self.db,
        )
        submitted = submit_contribution(contribution["id"], self.alumni, self.db)
        self.assertEqual(submitted["status"], "Submitted")
        verified = verify_contribution(
            contribution["id"],
            ContributionVerificationIn(
                status="Verified",
                verification_note="Evidence and count confirmed",
            ),
            self.admin,
            self.db,
        )
        self.assertEqual(verified["status"], "Verified")
        stored = self.db.get(ContributionRecord, contribution["id"])
        self.assertEqual(stored.tree_count, 25)

        certificate = issue_contribution_certificate(
            contribution["id"],
            CertificateIssueIn(),
            self.admin,
            self.db,
        )
        self.assertTrue(certificate["certificate_number"].startswith("MF-"))
        self.assertTrue(certificate["qr_payload"].endswith(certificate["certificate_number"]))

    def test_owner_cannot_verify_certificate_requires_verified_contribution(self):
        contribution = create_contribution(
            ContributionIn(
                contribution_type="Community Contribution",
                title="Community support",
                description="Completed a supported community activity.",
                activity_date=date.today(),
            ),
            self.alumni,
            self.db,
        )
        submit_contribution(contribution["id"], self.alumni, self.db)
        with self.assertRaises(HTTPException) as self_verification:
            verify_contribution(
                contribution["id"],
                ContributionVerificationIn(status="Verified", verification_note="Self approved"),
                self.alumni,
                self.db,
            )
        self.assertEqual(self_verification.exception.status_code, 403)
        with self.assertRaises(HTTPException) as unverified_certificate:
            issue_contribution_certificate(
                contribution["id"],
                CertificateIssueIn(),
                self.admin,
                self.db,
            )
        self.assertEqual(unverified_certificate.exception.status_code, 409)

    def test_student_cannot_access_special_team_submission(self):
        def override_db():
            yield self.db

        app.dependency_overrides[get_db] = override_db
        client = TestClient(app)
        try:
            denied = client.post(
                "/api/alumni/contributions",
                headers={"Authorization": f"Bearer {api_session_token(self.student)}"},
                json={
                    "contribution_type": "Community Contribution",
                    "title": "Student submission",
                    "description": "This request should be denied.",
                    "activity_date": date.today().isoformat(),
                },
            )
            self.assertEqual(denied.status_code, 403)
        finally:
            app.dependency_overrides.pop(get_db, None)


if __name__ == "__main__":
    unittest.main()
