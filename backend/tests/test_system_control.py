import unittest

from fastapi.testclient import TestClient
from passlib.context import CryptContext
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import get_db
from app.main import api_session_token, app
from app.models import Base, User
from app.platform_routers import BACKUP_DIR
from app.models import BackupMetadata, ConfigurationHistory, SecurityEvent, UserSessionRecord

pwd = CryptContext(schemes=["bcrypt"], deprecated="auto")


class SystemControlTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(self.engine)
        self.factory = sessionmaker(bind=self.engine, autoflush=False, autocommit=False)
        self.db: Session = self.factory()

        self.admin = User(username="sc.admin", email="scadmin@m.org", display_name="Sys Admin", password_hash=pwd.hash("AdminPass123!"), role="admin", active=True)
        self.student = User(username="sc.stu", email="scstu@m.org", display_name="Sys Student", password_hash=pwd.hash("StudentPass123!"), role="student", active=True)
        self.db.add_all([self.admin, self.student])
        self.db.commit()
        self.created_backup_files = []

        def override_db():
            yield self.db

        app.dependency_overrides[get_db] = override_db
        self.client = TestClient(app)

    def tearDown(self):
        app.dependency_overrides.pop(get_db, None)
        for fname in self.created_backup_files:
            p = BACKUP_DIR / fname
            if p.exists():
                p.unlink(missing_ok=True)
        self.db.close()
        self.engine.dispose()

    def h(self, user: User):
        return {"Authorization": f"Bearer {api_session_token(user)}"}

    def test_settings_branding_rbac_health_and_security_headers(self):
        # Security headers on health check
        health = self.client.get("/api/health")
        self.assertEqual(health.status_code, 200)
        self.assertEqual(health.headers.get("X-Content-Type-Options"), "nosniff")
        self.assertEqual(health.headers.get("X-Frame-Options"), "DENY")

        # Student blocked from admin settings & health
        self.assertEqual(self.client.get("/api/admin/system/settings", headers=self.h(self.student)).status_code, 403)
        self.assertEqual(self.client.get("/api/admin/system/health", headers=self.h(self.student)).status_code, 403)

        # Branding rejects invalid hex color & javascript URL
        self.assertEqual(self.client.put("/api/admin/system/settings/branding", headers=self.h(self.admin), json={"primary_color": "red"}).status_code, 400)
        self.assertEqual(self.client.put("/api/admin/system/settings/branding", headers=self.h(self.admin), json={"logo_path": "javascript:alert(1)"}).status_code, 400)
        ok_brand = self.client.put("/api/admin/system/settings/branding", headers=self.h(self.admin), json={"primary_color": "#F4D21F", "login_tagline": "Connected."})
        self.assertEqual(ok_brand.status_code, 200)
        self.assertGreaterEqual(len(self.db.scalars(select(ConfigurationHistory)).all()), 1)

        # Role change guards (cannot demote self, requires confirmation)
        self.assertEqual(self.client.post(f"/api/admin/system/users/{self.admin.id}/role", headers=self.h(self.admin), json={"role": "student", "confirmed": False}).status_code, 400)
        self.assertEqual(self.client.post(f"/api/admin/system/users/{self.admin.id}/role", headers=self.h(self.admin), json={"role": "student", "confirmed": True}).status_code, 400)

        # Live system health returns real metrics
        sh = self.client.get("/api/admin/system/health", headers=self.h(self.admin))
        self.assertEqual(sh.status_code, 200)
        self.assertEqual(sh.json()["database_status"], "connected")
        self.assertGreater(sh.json()["tables_count"], 10)

    def test_session_revocation_maintenance_mode_and_backup_restore(self):
        # Real login creates hashed session record
        login_res = self.client.post("/api/auth/login", json={"username": "sc.stu", "password": "StudentPass123!"})
        self.assertEqual(login_res.status_code, 200, login_res.text)
        stu_token = login_res.json()["access_token"]
        stu_h = {"Authorization": f"Bearer {stu_token}"}
        sess_row = self.db.scalar(select(UserSessionRecord).where(UserSessionRecord.user_id == self.student.id))
        self.assertIsNotNone(sess_row)
        self.assertNotEqual(sess_row.token_hash, stu_token)

        # Enable Maintenance Mode -> blocks student API with 503, keeps Admin & health working
        self.client.put("/api/admin/system/settings/maintenance", headers=self.h(self.admin), json={"enabled": True, "message": "Upgrading DB"})
        self.assertEqual(self.client.get("/api/students", headers=stu_h).status_code, 503)
        self.assertEqual(self.client.get("/api/health").status_code, 200)
        self.assertEqual(self.client.get("/api/admin/system/health", headers=self.h(self.admin)).status_code, 200)
        self.client.put("/api/admin/system/settings/maintenance", headers=self.h(self.admin), json={"enabled": False})

        # Session revocation immediately rejects token with 401
        self.assertEqual(self.client.get("/api/auth/session", headers=stu_h).status_code, 200)
        rev = self.client.post(f"/api/system/sessions/{sess_row.id}/revoke", headers=self.h(self.admin))
        self.assertEqual(rev.status_code, 200)
        self.assertEqual(self.client.get("/api/auth/session", headers=stu_h).status_code, 401)

        # Backup create -> verify checksum -> download -> restore validation
        bk = self.client.post("/api/admin/system/backups", headers=self.h(self.admin))
        self.assertEqual(bk.status_code, 201, bk.text)
        bk_id = bk.json()["id"]
        self.created_backup_files.append(bk.json()["file_name"])
        ver = self.client.get(f"/api/admin/system/backups/{bk_id}/verify", headers=self.h(self.admin))
        self.assertTrue(ver.json()["integrity_valid"])
        dl = self.client.get(f"/api/admin/system/backups/{bk_id}/download", headers=self.h(self.admin))
        self.assertEqual(dl.status_code, 200)
        self.assertEqual(self.client.post(f"/api/admin/system/backups/{bk_id}/restore", headers=self.h(self.admin), json={"confirmation": "WRONG"}).status_code, 400)
        rst = self.client.post(f"/api/admin/system/backups/{bk_id}/restore", headers=self.h(self.admin), json={"confirmation": "RESTORE BACKUP"})
        self.assertEqual(rst.status_code, 200, rst.text)
        safety = self.db.get(BackupMetadata, rst.json()["pre_restore_backup_id"])
        if safety:
            self.created_backup_files.append(safety.file_name)

        # Storage & frontend error report
        self.assertEqual(self.client.get("/api/admin/system/storage", headers=self.h(self.admin)).status_code, 200)
        err = self.client.post("/api/system/errors/report", json={"summary": "Test UI error", "path": "/dashboard"})
        self.assertEqual(err.status_code, 201)


if __name__ == "__main__":
    unittest.main()
