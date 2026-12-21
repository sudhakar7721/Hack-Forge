import base64
import json
import os
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from passlib.context import CryptContext
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import get_db
from app.main import _PENDING_RESET_OTPS, api_session_token, app, github_session_token, read_github_session
from app.models import (
    Alumni,
    AlumniCommunityPost,
    BackupMetadata,
    Base,
    ContributionRecord,
    InAppNotification,
    MaatramZone,
    PlatformSetting,
    Student,
    StudentFeedback,
    User,
    UserSessionRecord,
)
from app.platform_routers import BACKUP_DIR
from app.security import login_throttle, rate_limiter, sanitize_csv_cell

pwd = CryptContext(schemes=["bcrypt"], deprecated="auto")


class AuthSecurityHardeningTests(unittest.TestCase):
    def setUp(self):
        _PENDING_RESET_OTPS.clear()
        rate_limiter.clear()
        login_throttle.clear()
        self.created_backups = []
        self.engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(self.engine)
        self.factory = sessionmaker(bind=self.engine, autoflush=False, autocommit=False)
        self.db: Session = self.factory()
        self.user = User(
            username="sec.user",
            email="sec@m.org",
            phone="9876501234",
            display_name="Sec User",
            password_hash=pwd.hash("OldPassword123!"),
            role="student",
            active=True,
        )
        self.admin = User(
            username="sec.admin",
            email="sec.admin@m.org",
            phone="9876501111",
            display_name="Sec Admin",
            password_hash=pwd.hash("AdminPass123!"),
            role="admin",
            active=True,
        )
        self.alumni = User(
            username="sec.alumni",
            email="sec.alumni@m.org",
            phone="9876502222",
            display_name="Sec Alumni",
            password_hash=pwd.hash("AlumniPass123!"),
            role="alumni",
            active=True,
        )
        self.zic = User(
            username="sec.zic",
            email="sec.zic@m.org",
            phone="9876503333",
            display_name="Zone Lead",
            password_hash=pwd.hash("ZicPass123!"),
            role="alumni",
            active=True,
        )
        self.db.add_all([self.user, self.admin, self.alumni, self.zic])
        self.db.flush()
        self.student = Student(
            user_id=self.user.id,
            full_name="=SUM(1+1) EvilName",
            email="sec@m.org",
            zone_name="North",
            application_status="Waiting List",
            fees_details="5000",
        )
        self.zone_north = MaatramZone(name="North", code="ZN-N", incharge_user_id=self.zic.id, status="Active", created_by=self.admin.id)
        self.zone_south = MaatramZone(name="South", code="ZN-S", status="Active", created_by=self.admin.id)
        self.db.add_all([self.student, self.zone_north, self.zone_south])
        self.db.flush()
        self.fb_north = StudentFeedback(student_id=self.student.id, student_name="Sec User", zone_name="North", message="North private feedback", feedback="North private feedback", submitted_by="Sec User")
        self.fb_south = StudentFeedback(student_id=self.student.id, student_name="Other", zone_name="South", message="South secret feedback", feedback="South secret feedback", submitted_by="Other")
        self.db.add_all([self.fb_north, self.fb_south])
        self.db.commit()

        def override_db():
            yield self.db

        app.dependency_overrides[get_db] = override_db
        self.client = TestClient(app)

    def tearDown(self):
        app.dependency_overrides.pop(get_db, None)
        _PENDING_RESET_OTPS.clear()
        rate_limiter.clear()
        login_throttle.clear()
        for fname in self.created_backups:
            p = BACKUP_DIR / fname
            if p.exists():
                p.unlink()
        self.db.close()
        self.engine.dispose()

    def _headers(self, user: User) -> dict[str, str]:
        return {"Authorization": f"Bearer {api_session_token(user)}"}

    def test_otp_is_random_single_use_non_enumerating_and_rate_limited(self):
        unk = self.client.post("/api/auth/forgot-password", json={"phone": "0000000000"})
        self.assertEqual(unk.status_code, 200)
        self.assertNotIn("demo_otp", unk.json())

        with patch.dict(os.environ, {"ENVIRONMENT": "production"}):
            prod = self.client.post("/api/auth/forgot-password", json={"phone": "9876501234"})
            self.assertEqual(prod.status_code, 200)
            self.assertNotIn("demo_otp", prod.json())

        dev = self.client.post("/api/auth/forgot-password", json={"phone": "9876501234"})
        otp = dev.json()["demo_otp"]
        self.assertEqual(len(otp), 6)
        self.assertEqual(
            self.client.post("/api/auth/reset-password", json={"username": "sec.user", "phone": "9876501234", "otp": "123456" if otp != "123456" else "654321", "new_password": "NewPassword123!"}).status_code,
            400,
        )

        ok = self.client.post("/api/auth/reset-password", json={"username": "sec.user", "phone": "9876501234", "otp": otp, "new_password": "NewPassword123!"})
        self.assertEqual(ok.status_code, 200, ok.text)
        reused = self.client.post("/api/auth/reset-password", json={"username": "sec.user", "phone": "9876501234", "otp": otp, "new_password": "AnotherPassword123!"})
        self.assertEqual(reused.status_code, 400)

        dev2 = self.client.post("/api/auth/forgot-password", json={"phone": "9876501234"})
        bad_otp = "000000" if dev2.json()["demo_otp"] != "000000" else "999999"
        for _ in range(5):
            self.assertEqual(
                self.client.post("/api/auth/reset-password", json={"username": "sec.user", "phone": "9876501234", "otp": bad_otp, "new_password": "XyzPassword123!"}).status_code,
                400,
            )
        self.assertEqual(
            self.client.post("/api/auth/reset-password", json={"username": "sec.user", "phone": "9876501234", "otp": bad_otp, "new_password": "XyzPassword123!"}).status_code,
            429,
        )

    def test_change_password_and_github_session_expiry(self):
        tok = self.client.post("/api/auth/login", json={"username": "sec.user", "password": "OldPassword123!"}).json()["access_token"]
        h = {"Authorization": f"Bearer {tok}"}
        self.assertEqual(self.client.post("/api/auth/change-password", headers=h, json={"current_password": "Wrong", "new_password": "NewPassword123!"}).status_code, 400)
        self.assertEqual(self.client.post("/api/auth/change-password", headers=h, json={"current_password": "OldPassword123!", "new_password": "OldPassword123!"}).status_code, 400)
        self.assertEqual(self.client.post("/api/auth/change-password", headers=h, json={"current_password": "OldPassword123!", "new_password": "password123"}).status_code, 400)
        cp = self.client.post("/api/auth/change-password", headers=h, json={"current_password": "OldPassword123!", "new_password": "BrandNewPassword123!"})
        self.assertEqual(cp.status_code, 200)
        self.assertEqual(self.client.get("/api/auth/session", headers=h).status_code, 401)
        self.assertEqual(self.client.post("/api/auth/login", json={"username": "sec.user", "password": "BrandNewPassword123!"}).status_code, 200)

        expired = github_session_token(self.user, lifetime=-10)
        self.assertIsNone(read_github_session(expired))
        valid = github_session_token(self.user, lifetime=300)
        self.assertIsNotNone(read_github_session(valid))

    def test_logout_revokes_registered_and_logged_in_tokens_and_lockout(self):
        # Register creates tracked revokable session
        reg = self.client.post("/api/auth/register", json={
            "full_name": "New Student",
            "username": "new.sec.stu",
            "email": "new.sec.stu@m.org",
            "phone": "9876509999",
            "password": "StrongPassword9!",
        })
        self.assertEqual(reg.status_code, 201, reg.text)
        reg_h = {"Authorization": f"Bearer {reg.json()['access_token']}"}
        self.assertEqual(self.client.get("/api/auth/session", headers=reg_h).status_code, 200)
        self.assertEqual(self.client.post("/api/auth/logout", headers=reg_h).status_code, 200)
        self.assertEqual(self.client.get("/api/auth/session", headers=reg_h).status_code, 401)

        # Weak password rejected on registration
        weak = self.client.post("/api/auth/register", json={
            "full_name": "Weak Stu",
            "username": "weak.stu",
            "email": "weak@m.org",
            "phone": "9876508888",
            "password": "password123",
        })
        self.assertEqual(weak.status_code, 422)

        # Disabled public registration returns 403
        self.db.add(PlatformSetting(setting_key="system.general", setting_value={"public_registration_enabled": False}))
        self.db.commit()
        blocked = self.client.post("/api/auth/register", json={
            "full_name": "Blocked Stu",
            "username": "blocked.stu",
            "email": "blocked@m.org",
            "phone": "9876507777",
            "password": "StrongPassword9!",
        })
        self.assertEqual(blocked.status_code, 403)

        # Brute-force login lockout after 5 failures -> 429
        for _ in range(5):
            r = self.client.post("/api/auth/login", json={"username": "sec.user", "password": "WrongPassword!"})
            self.assertEqual(r.status_code, 401)
        locked = self.client.post("/api/auth/login", json={"username": "sec.user", "password": "OldPassword123!"})
        self.assertEqual(locked.status_code, 429)

    def test_login_accepts_registered_email_with_password_verification(self):
        # Wrong password rejected even with valid registered email
        bad = self.client.post("/api/auth/login", json={"username": "SEC@M.ORG", "password": "WrongPassword!"})
        self.assertEqual(bad.status_code, 401)
        # Valid registered email + correct password succeeds and returns matching role
        ok = self.client.post("/api/auth/login", json={"username": "SEC@M.ORG", "password": "OldPassword123!"})
        self.assertEqual(ok.status_code, 200, ok.text)
        self.assertEqual(ok.json()["username"], "sec.user")
        self.assertEqual(ok.json()["role"], "student")
        # Unknown email rejected
        unk = self.client.post("/api/auth/login", json={"username": "nobody@m.org", "password": "OldPassword123!"})
        self.assertEqual(unk.status_code, 401)

    def test_dashboard_auth_and_student_mass_assignment_protection(self):
        # Unauthenticated dashboard denied
        self.assertEqual(self.client.get("/api/dashboard/admin").status_code, 401)
        self.assertEqual(self.client.get("/api/dashboard/admin", headers=self._headers(self.user)).status_code, 403)
        own_dash = self.client.get("/api/dashboard/student", headers=self._headers(self.user))
        self.assertEqual(own_dash.status_code, 200)
        self.assertNotIn("total_alumni", own_dash.json())
        self.assertEqual(self.client.get("/api/dashboard/admin", headers=self._headers(self.admin)).status_code, 200)

        # Student cannot self-approve application_status or tamper zone/fees/verification fields
        upd = self.client.put(
            f"/api/students/{self.student.id}",
            headers=self._headers(self.user),
            json={
                "full_name": "Sec User Updated",
                "application_status": "Approved",
                "zone_name": "South",
                "fees_details": "0",
                "mentor_name": "Spoofed Mentor",
                "course_completion_verified": True,
                "alumni_conversion_status": "Approved",
                "linkedin_url": "javascript:alert(1)",
            },
        )
        self.assertEqual(upd.status_code, 422)  # javascript: URL rejected!

        upd2 = self.client.put(
            f"/api/students/{self.student.id}",
            headers=self._headers(self.user),
            json={
                "full_name": "Sec User Updated",
                "application_status": "Approved",
                "zone_name": "South",
                "fees_details": "0",
                "mentor_name": "Spoofed Mentor",
                "course_completion_verified": True,
                "alumni_conversion_status": "Approved",
            },
        )
        self.assertEqual(upd2.status_code, 200, upd2.text)
        body = upd2.json()
        self.assertEqual(body["full_name"], "Sec User Updated")
        self.assertEqual(body["application_status"], "Waiting List")
        self.assertEqual(body["zone_name"], "North")
        self.assertEqual(body["fees_details"], "5000")
        self.assertFalse(body["course_completion_verified"])
        self.assertEqual(body["alumni_conversion_status"], "Pending")

    def test_feedback_idor_and_informations_and_links_hardening(self):
        # Regular unassigned alumni sees NO student feedback
        self.assertEqual(self.client.get("/api/feedback", headers=self._headers(self.alumni)).json(), [])
        # Zone In-Charge sees ONLY their assigned North zone feedback
        zic_fb = self.client.get("/api/feedback", headers=self._headers(self.zic))
        self.assertEqual(zic_fb.status_code, 200)
        self.assertEqual(len(zic_fb.json()), 1)
        self.assertEqual(zic_fb.json()[0]["zone_name"], "North")
        self.assertEqual(self.client.get("/api/feedback?zone=South", headers=self._headers(self.zic)).status_code, 403)

        # Unassigned alumni cannot publish zone info
        self.assertEqual(
            self.client.post("/api/informations", headers=self._headers(self.alumni), json={"title": "Fake", "zone_name": "North"}).status_code,
            403,
        )
        # javascript: link rejected even for admin
        self.assertEqual(
            self.client.post("/api/informations", headers=self._headers(self.admin), json={"title": "Bad", "link": "javascript:alert(1)"}).status_code,
            400,
        )
        # Fake image data URI rejected on alumni projects
        self.assertEqual(
            self.client.post("/api/alumni/projects", headers=self._headers(self.alumni), json={
                "project_type": "School Visit", "title": "Visit",
                "photo_data": "data:image/png;base64," + base64.b64encode(b"<script>alert(1)</script>").decode(),
            }).status_code,
            415,
        )
        # javascript: apply_link rejected on job postings
        self.assertEqual(
            self.client.post("/api/alumni/community/jobs", headers=self._headers(self.alumni), json={
                "posted_by": "X", "company": "Acme", "role": "Dev", "location": "Chennai",
                "apply_link": "javascript:alert(1)",
            }).status_code,
            400,
        )

    def test_upload_magic_bytes_export_sanitization_backup_redaction_and_headers(self):
        # Disguised HTML claiming image/png rejected on post media
        post = AlumniCommunityPost(user_id=self.alumni.id, alumni_name="Sec Alumni", title="T", body="B")
        self.db.add(post)
        self.db.commit()
        bad_media = self.client.post(
            f"/api/alumni/community/posts/{post.id}/media",
            headers=self._headers(self.alumni),
            files={"file": ("evil.png", b"<html><script>alert(1)</script></html>", "image/png")},
        )
        self.assertEqual(bad_media.status_code, 415)

        # Disguised executable claiming application/pdf rejected on contribution evidence
        from datetime import date
        contrib = ContributionRecord(reference_code="REF-1", user_id=self.alumni.id, contribution_type="School Visit", title="T", description="D", activity_date=date.today())
        self.db.add(contrib)
        self.db.commit()
        bad_ev = self.client.post(
            f"/api/alumni/contributions/{contrib.id}/evidence",
            headers=self._headers(self.alumni),
            files={"file": ("evil.pdf", b"MZ\x90\x00fake-exe", "application/pdf")},
        )
        self.assertEqual(bad_ev.status_code, 415)

        # CSV formula injection neutralized
        self.assertEqual(sanitize_csv_cell("=SUM(1+1)"), "'=SUM(1+1)")
        self.assertEqual(sanitize_csv_cell("+cmd"), "'+cmd")
        exp = self.client.get("/api/admin/exports/students?format=csv", headers=self._headers(self.admin))
        self.assertEqual(exp.status_code, 200)
        self.assertIn("'=SUM(1+1) EvilName", exp.text)

        # JSON backup redacts users.hashed_password
        bk = self.client.post("/api/admin/system/backups", headers=self._headers(self.admin))
        self.assertEqual(bk.status_code, 201, bk.text)
        self.created_backups.append(bk.json()["file_name"])
        raw_bk = (BACKUP_DIR / bk.json()["file_name"]).read_text(encoding="utf-8")
        parsed_bk = json.loads(raw_bk)
        self.assertTrue(parsed_bk["password_hashes_redacted"])
        for urow in parsed_bk["tables"]["users"]:
            self.assertEqual(urow["hashed_password"], "[REDACTED_PASSWORD_HASH]")

        # Security headers present on API response
        health = self.client.get("/api/health")
        self.assertEqual(health.status_code, 200)
        self.assertEqual(health.headers.get("x-content-type-options"), "nosniff")
        self.assertEqual(health.headers.get("x-frame-options"), "DENY")
        self.assertIn("default-src 'none'", health.headers.get("content-security-policy", ""))
        self.assertIn("permissions-policy", {k.lower() for k in health.headers.keys()})
        self.assertEqual(health.headers.get("cross-origin-opener-policy"), "same-origin")

    def test_mark_all_notifications_read_scoped_to_owner(self):
        n1 = InAppNotification(user_id=self.user.id, title="Mine", message="M1")
        n2 = InAppNotification(user_id=self.alumni.id, title="Other", message="M2")
        self.db.add_all([n1, n2])
        self.db.commit()
        res = self.client.post("/api/notifications/read-all", headers=self._headers(self.user))
        self.assertEqual(res.status_code, 200, res.text)
        self.assertEqual(res.json()["updated"], 1)
        self.db.refresh(n1)
        self.db.refresh(n2)
        self.assertIsNotNone(n1.read_at)
        self.assertIsNone(n2.read_at)

    def test_google_oauth_status_login_and_callback_verification(self):
        from unittest.mock import AsyncMock, MagicMock

        # Unconfigured returns configured=False and 503 on login
        with patch.dict(os.environ, {"GOOGLE_CLIENT_ID": "", "GOOGLE_CLIENT_SECRET": ""}):
            st = self.client.get("/api/auth/google/status")
            self.assertEqual(st.status_code, 200)
            self.assertFalse(st.json()["configured"])
            lg = self.client.get("/api/auth/google/login", follow_redirects=False)
            self.assertEqual(lg.status_code, 503)

        # Configured redirects to Google OAuth with CSRF state cookie and optional login_hint
        env = {
            "GOOGLE_CLIENT_ID": "test-google-client-id",
            "GOOGLE_CLIENT_SECRET": "test-google-client-secret",
            "GOOGLE_REDIRECT_URI": "http://localhost:8000/api/auth/google/callback",
            "GOOGLE_FRONTEND_URL": "http://localhost:5173",
        }
        with patch.dict(os.environ, env):
            self.assertTrue(self.client.get("/api/auth/google/status").json()["configured"])
            redir = self.client.get("/api/auth/google/login?login_hint=SEC@M.ORG", follow_redirects=False)
            self.assertEqual(redir.status_code, 302)
            self.assertIn("accounts.google.com/o/oauth2/v2/auth", redir.headers["location"])
            self.assertIn("login_hint=sec%40m.org", redir.headers["location"])
            state = redir.cookies.get("google_oauth_state")
            self.assertTrue(state)

            # Invalid CSRF state rejected
            bad_state = self.client.get(
                "/api/auth/google/callback?code=abc&state=wrong-state",
                cookies={"google_oauth_state": state},
                follow_redirects=False,
            )
            self.assertEqual(bad_state.status_code, 400)

            def _mock_google_client(userinfo_payload):
                mock_tok = MagicMock()
                mock_tok.raise_for_status = MagicMock()
                mock_tok.json.return_value = {"access_token": "fake-google-token"}
                mock_info = MagicMock()
                mock_info.raise_for_status = MagicMock()
                mock_info.json.return_value = userinfo_payload
                mock_client = AsyncMock()
                mock_client.post.return_value = mock_tok
                mock_client.get.return_value = mock_info
                mock_client.__aenter__.return_value = mock_client
                mock_client.__aexit__.return_value = False
                return mock_client

            # Unverified email rejected
            with patch("app.main.httpx.AsyncClient", return_value=_mock_google_client({"email": "sec@m.org", "email_verified": False})):
                r_unv = self.client.get(f"/api/auth/google/callback?code=abc&state={state}", cookies={"google_oauth_state": state}, follow_redirects=False)
                self.assertEqual(r_unv.status_code, 302)
                self.assertIn("auth_error=unverified", r_unv.headers["location"])

            # Unregistered email rejected
            with patch("app.main.httpx.AsyncClient", return_value=_mock_google_client({"email": "stranger@m.org", "email_verified": True})):
                r_unk = self.client.get(f"/api/auth/google/callback?code=abc&state={state}", cookies={"google_oauth_state": state}, follow_redirects=False)
                self.assertEqual(r_unk.status_code, 302)
                self.assertIn("auth_error=unregistered", r_unk.headers["location"])

            # Verified registered student email opens student workspace with tracked revokable token
            with patch("app.main.httpx.AsyncClient", return_value=_mock_google_client({"email": "SEC@M.ORG", "email_verified": True})):
                r_ok = self.client.get(f"/api/auth/google/callback?code=abc&state={state}", cookies={"google_oauth_state": state}, follow_redirects=False)
                self.assertEqual(r_ok.status_code, 302)
                self.assertEqual(r_ok.headers["location"], "http://localhost:5173")
                gs_cookie = r_ok.cookies.get("google_session")
                self.assertTrue(gs_cookie)

            sess_res = self.client.get("/api/auth/google/session", cookies={"google_session": gs_cookie})
            self.assertEqual(sess_res.status_code, 200)
            body = sess_res.json()
            self.assertEqual(body["role"], "student")
            self.assertEqual(body["username"], "sec.user")
            tok_h = {"Authorization": f"Bearer {body['access_token']}"}
            self.assertEqual(self.client.get("/api/auth/session", headers=tok_h).status_code, 200)
            self.assertEqual(self.client.post("/api/auth/logout", headers=tok_h).status_code, 200)
            self.assertEqual(self.client.get("/api/auth/session", headers=tok_h).status_code, 401)


if __name__ == "__main__":
    unittest.main()
