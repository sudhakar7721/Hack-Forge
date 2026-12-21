import unittest

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import get_db
from app.models import (
    AlumniAnchorAssignment,
    LifecycleAuditLog,
    ZoneAssignmentHistory,
)
from app.main import api_session_token, app
from app.models import AlumniMentorProfile, MentorshipAssignment
from app.models import (
    Alumni,
    AlumniMembership,
    AlumniProfessionalProfile,
    Base,
    ContributionRecord,
    Student,
    User,
)
from datetime import date


class SmartDirectoryLifecycleTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(self.engine)
        self.factory = sessionmaker(bind=self.engine, autoflush=False, autocommit=False)
        self.db: Session = self.factory()

        self.admin = User(username="l.admin", email="ladmin@m.org", display_name="Lifecycle Admin", password_hash="h", role="admin", active=True)
        self.incharge = User(username="l.incharge", email="inc@m.org", display_name="Zone Lead", password_hash="h", role="alumni", active=True)
        self.stu_user = User(username="l.stu", email="lstu@m.org", display_name="Arun Student", password_hash="h", role="student", active=True)
        self.other_stu_user = User(username="l.stu2", email="lstu2@m.org", display_name="Other Student", password_hash="h", role="student", active=True)
        self.alum_pub_user = User(username="l.apub", email="apub@m.org", display_name="Priya Public", password_hash="h", role="alumni", active=True)
        self.alum_priv_user = User(username="l.apriv", email="apriv@m.org", display_name="Secret Alumni", password_hash="h", role="alumni", active=True)
        self.db.add_all([self.admin, self.incharge, self.stu_user, self.other_stu_user, self.alum_pub_user, self.alum_priv_user])
        self.db.flush()

        self.stu = Student(user_id=self.stu_user.id, full_name="Arun Student", email="lstu@m.org", phone="9876543210", college="CEG", department="CSE", academic_year="2026", application_status="Approved", zone_name="Chennai")
        self.stu2 = Student(user_id=self.other_stu_user.id, full_name="Other Student", email="lstu@m.org", phone="123", department="", zone_name="Madurai")
        self.alum_pub = Alumni(user_id=self.alum_pub_user.id, full_name="Priya Public", department="CSE", passing_year="2023", batch="2019-2023", current_company="Acme", job_title="Engineer", personal_email="priya@secret.org", phone="9999988888", profile_visibility="Public to Alumni Community", career_status="Seeking Job")
        self.alum_priv = Alumni(user_id=self.alum_priv_user.id, full_name="Secret Alumni", department="ECE", passing_year="2022", profile_visibility="Private Profile", personal_email="hidden@secret.org")
        self.alum_inc = Alumni(user_id=self.incharge.id, full_name="Zone Lead", department="IT", passing_year="2020", profile_visibility="Public to Alumni Community")
        self.db.add_all([self.stu, self.stu2, self.alum_pub, self.alum_priv, self.alum_inc])
        self.db.flush()

        self.db.add(AlumniProfessionalProfile(alumni_id=self.alum_pub.id, current_company="Acme", designation="Senior Eng", industry="Software", professional_skills=["Python", "FastAPI"]))
        self.db.add(AlumniMembership(user_id=self.alum_pub_user.id, alumni_id=self.alum_pub.id, membership_status="Active"))
        self.db.add(ContributionRecord(reference_code="REF-001", user_id=self.alum_pub_user.id, contribution_type="School Visit", title="STEM Talk", description="Talked to 40 students", activity_date=date.today(), status="Verified"))
        mentor = AlumniMentorProfile(alumni_id=self.alum_pub.id, user_id=self.alum_pub_user.id, professional_domain="Software", mentorship_expertise=["Python Development"], approval_status="Approved", mentor_status="Available")
        self.db.add(mentor)
        self.db.flush()
        self.asg = MentorshipAssignment(student_id=self.stu.id, student_user_id=self.stu_user.id, mentor_profile_id=mentor.id, mentor_alumni_id=self.alum_pub.id, mentor_user_id=self.alum_pub_user.id, assigned_by=self.admin.id, status="Active", match_score=80, match_reasons=["Domain match"])
        self.db.add(self.asg)
        self.db.commit()

        def override_db():
            yield self.db

        app.dependency_overrides[get_db] = override_db
        self.client = TestClient(app)

    def tearDown(self):
        app.dependency_overrides.pop(get_db, None)
        self.db.close()
        self.engine.dispose()

    def h(self, user: User):
        return {"Authorization": f"Bearer {api_session_token(user)}"}

    def test_directory_privacy_search_filters_and_pagination(self):
        # Student sees only public alumni, never private, never confidential contact info
        res = self.client.get("/api/directory/alumni?skill=Python&availability=mentors", headers=self.h(self.stu_user))
        self.assertEqual(res.status_code, 200, res.text)
        body = res.json()
        self.assertEqual(body["total"], 1)
        entry = body["items"][0]
        self.assertEqual(entry["full_name"], "Priya Public")
        self.assertNotIn("phone", entry)
        self.assertNotIn("personal_email", entry)
        self.assertNotIn("registration_number", entry)

        # Admin sees private profiles too
        adm = self.client.get("/api/directory/alumni?q=Secret", headers=self.h(self.admin))
        self.assertEqual(adm.json()["total"], 1)

        # Sorting & verified contributors filter
        vc = self.client.get("/api/directory/alumni?availability=verified_contributors&sort_by=contributions_desc", headers=self.h(self.stu_user))
        self.assertEqual(vc.json()["total"], 1)

    def test_zones_incharge_permissions_anchors_and_timeline(self):
        # Create zone & reject duplicate
        z = self.client.post("/api/admin/zones", headers=self.h(self.admin), json={"name": "Chennai", "code": "CHN", "incharge_user_id": self.incharge.id})
        self.assertEqual(z.status_code, 201, z.text)
        zone_id = z.json()["id"]
        dup = self.client.post("/api/admin/zones", headers=self.h(self.admin), json={"name": "Chennai", "code": "CHN2"})
        self.assertEqual(dup.status_code, 409)

        # Assign student & alumni to zone -> records ZoneAssignmentHistory
        ass = self.client.post(f"/api/admin/zones/{zone_id}/assign", headers=self.h(self.admin), json={"student_id": self.stu.id, "alumni_id": self.alum_pub.id, "reason": "Zone sync"})
        self.assertEqual(ass.status_code, 200)
        self.assertEqual(len(self.db.scalars(select(ZoneAssignmentHistory)).all()), 2)

        # Zone In-Charge sees only Chennai (Arun), NOT Madurai (Other Student)
        zd = self.client.get("/api/zones/my-dashboard", headers=self.h(self.incharge))
        self.assertEqual(zd.status_code, 200, zd.text)
        student_names = [s["full_name"] for s in zd.json()["zones"][0]["students"]]
        self.assertEqual(student_names, ["Arun Student"])

        # Student blocked from Zone In-Charge dashboard
        self.assertEqual(self.client.get("/api/zones/my-dashboard", headers=self.h(self.stu_user)).status_code, 403)

        # Alumni Anchor links to existing MentorshipAssignment without duplication
        anc = self.client.post("/api/admin/anchors/assign", headers=self.h(self.admin), json={"student_id": self.stu.id, "anchor_alumni_id": self.alum_pub.id})
        self.assertEqual(anc.status_code, 201, anc.text)
        self.assertEqual(anc.json()["linked_mentorship_assignment_id"], self.asg.id)

        # Lifecycle timeline works for owner & blocks unrelated student
        own = self.client.get("/api/lifecycle/me", headers=self.h(self.stu_user))
        self.assertEqual(own.status_code, 200)
        self.assertGreaterEqual(len(own.json()["timeline"]), 2)
        self.assertEqual(self.client.get(f"/api/lifecycle/users/{self.stu_user.id}", headers=self.h(self.other_stu_user)).status_code, 403)

    def test_data_quality_corrections_overview_and_exports(self):
        # Data quality catches duplicate email, invalid phone, missing zone/department
        dq = self.client.get("/api/admin/data-quality", headers=self.h(self.admin))
        self.assertEqual(dq.status_code, 200)
        self.assertEqual(dq.json()["summary"]["potential_duplicate_student_emails"], 1)

        # Student submits safe correction request; admin approves
        cr = self.client.post("/api/data-corrections", headers=self.h(self.stu_user), json={"entity_type": "student", "entity_id": self.stu.id, "field_name": "skills", "requested_value": "Python, SQL, Docker", "reason": "Added Docker"})
        self.assertEqual(cr.status_code, 201)
        bad_field = self.client.post("/api/data-corrections", headers=self.h(self.stu_user), json={"entity_type": "student", "entity_id": self.stu.id, "field_name": "alumni_conversion_status", "requested_value": "Converted", "reason": "Hack"})
        self.assertEqual(bad_field.status_code, 400)
        ok = self.client.patch(f"/api/admin/data-corrections/{cr.json()['id']}", headers=self.h(self.admin), json={"status": "Approved"})
        self.assertEqual(ok.status_code, 200)
        self.db.refresh(self.stu)
        self.assertEqual(self.stu.skills, "Python, SQL, Docker")

        # Overview returns real DB counts
        ov = self.client.get("/api/admin/lifecycle/overview", headers=self.h(self.admin))
        self.assertEqual(ov.status_code, 200)
        self.assertEqual(ov.json()["metrics"]["verified_contributions"], 1)

        # Exports (CSV, XLSX, PDF) succeed, exclude password hashes, and record audit logs
        for fmt, magic in [("csv", b"ID,Name"), ("xlsx", b"PK\x03\x04"), ("pdf", b"%PDF-")]:
            exp = self.client.get(f"/api/admin/exports/students?format={fmt}", headers=self.h(self.admin))
            self.assertEqual(exp.status_code, 200, exp.text)
            self.assertTrue(exp.content.startswith(magic), f"Bad magic for {fmt}")
            self.assertNotIn(b"password_hash", exp.content)

        # Student cannot export
        self.assertEqual(self.client.get("/api/admin/exports/students?format=csv", headers=self.h(self.stu_user)).status_code, 403)
        self.assertGreaterEqual(len(self.db.scalars(select(LifecycleAuditLog).where(LifecycleAuditLog.action == "report_exported")).all()), 3)


if __name__ == "__main__":
    unittest.main()
