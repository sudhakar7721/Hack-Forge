import unittest
from datetime import date

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import get_db
from app.models import LifecycleAuditLog, MaatramZone
from app.main import api_session_token, app
from app.models import Alumni, Base, ContributionCertificate, ContributionRecord, Student, User


class AdminSuperDashboardTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(self.engine)
        self.factory = sessionmaker(bind=self.engine, autoflush=False, autocommit=False)
        self.db: Session = self.factory()

        self.admin = User(username="s.admin", email="sadmin@m.org", display_name="Super Admin", password_hash="h", role="admin", active=True)
        self.core = User(username="s.core", email="score@m.org", display_name="Core Lead", password_hash="h", role="core", active=True)
        self.student_user = User(username="s.stu", email="sstu@m.org", display_name="Test Scholar", password_hash="h", role="student", active=True)
        self.alumni_user = User(username="s.alum", email="salum@m.org", display_name="Test Alumni", password_hash="h", role="alumni", active=True)
        self.db.add_all([self.admin, self.core, self.student_user, self.alumni_user])
        self.db.flush()

        self.stu = Student(user_id=self.student_user.id, full_name="Test Scholar", application_number="APP-101", college="CEG", department="CSE", academic_year="2026", phone="9876543210", zone_name="Chennai", application_status="Approved")
        self.alum = Alumni(user_id=self.alumni_user.id, full_name="Test Alumni", department="CSE", passing_year="2022", current_company="Acme")
        self.db.add_all([self.stu, self.alum])
        self.db.flush()
        self.db.add(MaatramZone(name="Chennai", code="CHN", incharge_user_id=self.core.id, status="Active"))
        c1 = ContributionRecord(reference_code="PLANT-1", user_id=self.alumni_user.id, contribution_type="Tree Plantation", title="Palm drive", description="Planted palms", activity_date=date.today(), status="Verified", tree_count=42)
        c2 = ContributionRecord(reference_code="VISIT-1", user_id=self.alumni_user.id, contribution_type="School Visit", title="STEM visit", description="Guided juniors", activity_date=date.today(), status="Verified", students_reached=65)
        self.db.add_all([c1, c2])
        self.db.flush()
        self.db.add(ContributionCertificate(certificate_number="MF-2026-TEST01", contribution_id=c1.id, user_id=self.alumni_user.id, qr_payload="https://x/MF-2026-TEST01", issued_by=self.admin.id, status="Issued"))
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

    def test_super_overview_real_metrics_search_and_rbac(self):
        # Student & alumni blocked
        self.assertEqual(self.client.get("/api/admin/super/overview", headers=self.h(self.student_user)).status_code, 403)
        self.assertEqual(self.client.get("/api/admin/super/overview", headers=self.h(self.alumni_user)).status_code, 403)

        # Admin gets real verified metrics
        ov = self.client.get("/api/admin/super/overview", headers=self.h(self.admin))
        self.assertEqual(ov.status_code, 200, ov.text)
        m = ov.json()["metrics"]
        self.assertEqual(m["total_applicants"], 1)
        self.assertEqual(m["approved_applicants"], 1)
        self.assertEqual(m["verified_plantation_count"], 42)
        self.assertEqual(m["school_visits_verified"], 1)
        self.assertEqual(m["school_students_reached"], 65)
        self.assertEqual(m["certificates_issued"], 1)

        # Global command search finds student, alumni, zone
        sr = self.client.get("/api/admin/super/search?q=Test", headers=self.h(self.core))
        self.assertEqual(sr.status_code, 200)
        self.assertEqual(len(sr.json()["students"]), 1)
        self.assertEqual(len(sr.json()["alumni"]), 1)

    def test_org_members_bulk_students_settings_and_audit_logs(self):
        # Assign RMD org role (no duplicate user account created)
        om = self.client.post(
            "/api/admin/super/org-members",
            headers=self.h(self.admin),
            json={"user_id": self.core.id, "org_role": "RMD", "zone_name": "Chennai", "responsibilities": "Regional management"},
        )
        self.assertEqual(om.status_code, 201, om.text)
        dup = self.client.post(
            "/api/admin/super/org-members",
            headers=self.h(self.admin),
            json={"user_id": self.core.id, "org_role": "RMD", "zone_name": "Chennai"},
        )
        self.assertEqual(dup.status_code, 409)
        self.assertEqual(self.client.get("/api/admin/super/org-members", headers=self.h(self.admin)).status_code, 200)

        # Bulk update requires confirmation
        denied = self.client.post("/api/admin/super/students/bulk-status", headers=self.h(self.admin), json={"student_ids": [self.stu.id], "zone_name": "Madurai", "confirmed": False})
        self.assertEqual(denied.status_code, 400)
        ok = self.client.post("/api/admin/super/students/bulk-status", headers=self.h(self.admin), json={"student_ids": [self.stu.id], "zone_name": "Madurai", "confirmed": True})
        self.assertEqual(ok.status_code, 200)
        self.assertEqual(ok.json()["updated"], 1)

        # Platform settings persisted
        st = self.client.put("/api/admin/super/settings/platform_policies", headers=self.h(self.admin), json={"value": {"maintenance": False}})
        self.assertEqual(st.status_code, 200)
        self.assertEqual(len(self.client.get("/api/admin/super/settings", headers=self.h(self.admin)).json()), 1)

        # Core team blocked from admin-only audit logs & settings
        self.assertEqual(self.client.get("/api/admin/super/audit-logs", headers=self.h(self.core)).status_code, 403)
        self.assertEqual(self.client.get("/api/admin/super/settings", headers=self.h(self.core)).status_code, 403)

        # Admin sees unified audit trail
        logs = self.client.get("/api/admin/super/audit-logs", headers=self.h(self.admin))
        self.assertEqual(logs.status_code, 200)
        self.assertGreaterEqual(len(logs.json()["events"]), 3)


if __name__ == "__main__":
    unittest.main()
