import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import get_db
from app.main import api_session_token, app
from app.models import (
    Alumni,
    AlumniZoneLink,
    BackupMetadata,
    Base,
    LifecycleAuditLog,
    MaatramZone,
    Student,
    User,
    ZoneAssignmentHistory,
)


class CollegeZoneAllocationApiTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(self.engine)
        self.factory = sessionmaker(bind=self.engine, autoflush=False, autocommit=False)
        self.db: Session = self.factory()

        incharge_specs = (
            ("ramesh.admin", "Ramesh K"),
            ("lakshmi.admin", "Lakshmi N"),
            ("senthil.admin", "Senthil P"),
            ("kavitha.admin", "Kavitha M"),
        )
        self.incharges = [
            User(
                username=username,
                display_name=display_name,
                email=f"{username}@maatram.test",
                password_hash="preserved-hash",
                role="admin",
                active=True,
            )
            for username, display_name in incharge_specs
        ]
        self.admin = User(
            username="allocation.admin",
            display_name="Allocation Admin",
            email="allocation.admin@maatram.test",
            password_hash="preserved-hash",
            role="admin",
            active=True,
        )
        self.core = User(
            username="allocation.core",
            display_name="Allocation Core",
            email="allocation.core@maatram.test",
            password_hash="preserved-hash",
            role="core",
            active=True,
        )
        self.db.add_all([*self.incharges, self.admin, self.core])
        self.db.flush()

        self.zones = [
            MaatramZone(
                name=f"Zone {index}",
                code=f"ZONE-{index}",
                incharge_user_id=incharge.id,
                status="Active",
            )
            for index, incharge in enumerate(self.incharges, start=1)
        ]
        self.db.add_all(self.zones)
        self.db.flush()

        self.students = [
            Student(
                full_name=f"Student {index}",
                email=f"student{index}@maatram.test",
                college=f"College {index}",
                college_name=f"College {index}",
                zone_name="Zone 1",
                zone="Zone 1",
                zone_incharge="Ramesh K",
                application_status="Approved",
            )
            for index in range(1, 9)
        ]
        self.db.add_all(self.students)
        self.db.flush()

        self.alumni = [
            Alumni(full_name=f"Alumni {index}", student_id=self.students[index - 1].id)
            for index in range(1, 5)
        ]
        self.db.add_all(self.alumni)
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

    def preview(self):
        response = self.client.get(
            "/api/admin/college-zone-allocation/preview",
            headers=self.h(self.admin),
        )
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def test_preview_summary_validation_proposal_and_result_are_admin_only(self):
        preview = self.preview()
        self.assertTrue(preview["ready_to_apply"])
        self.assertEqual(preview["summary"]["total_colleges"], 8)
        self.assertEqual(preview["summary"]["total_students"], 8)
        self.assertEqual(preview["summary"]["total_alumni"], 4)
        self.assertEqual(preview["summary"]["total_members"], 12)
        self.assertEqual(preview["summary"]["unassigned_members"], 0)

        for path in (
            "summary",
            "proposal",
            "validation",
            "result",
        ):
            response = self.client.get(
                f"/api/admin/college-zone-allocation/{path}",
                headers=self.h(self.admin),
            )
            self.assertEqual(response.status_code, 200, response.text)

        proposal = self.client.get(
            "/api/admin/college-zone-allocation/proposal",
            headers=self.h(self.admin),
        ).json()
        self.assertEqual(len(proposal["proposed_assignments"]), 8)
        self.assertTrue(
            all(item["zone_incharge"] for item in proposal["proposed_assignments"])
        )

        validation = self.client.get(
            "/api/admin/college-zone-allocation/validation",
            headers=self.h(self.admin),
        ).json()
        self.assertEqual(validation["preview_id"], preview["preview_id"])
        self.assertTrue(validation["ready_to_apply"])

        for path in (
            "preview",
            "summary",
            "proposal",
            "validation",
            "result",
        ):
            response = self.client.get(
                f"/api/admin/college-zone-allocation/{path}",
                headers=self.h(self.core),
            )
            self.assertEqual(response.status_code, 403, response.text)

    def test_apply_requires_explicit_confirmation_and_current_preview(self):
        preview = self.preview()
        response = self.client.post(
            "/api/admin/college-zone-allocation/apply",
            headers=self.h(self.admin),
            json={"preview_id": preview["preview_id"], "confirmed": False},
        )
        self.assertEqual(response.status_code, 400, response.text)

        response = self.client.post(
            "/api/admin/college-zone-allocation/apply",
            headers=self.h(self.admin),
            json={"preview_id": "0" * 64, "confirmed": True},
        )
        self.assertEqual(response.status_code, 409, response.text)

        response = self.client.post(
            "/api/admin/college-zone-allocation/apply",
            headers=self.h(self.core),
            json={"preview_id": preview["preview_id"], "confirmed": True},
        )
        self.assertEqual(response.status_code, 403, response.text)

        self.db.expire_all()
        self.assertEqual(
            self.db.scalar(select(func.count(AlumniZoneLink.id))),
            0,
        )

    def test_approved_apply_creates_backup_assigns_members_and_verifies(self):
        preview = self.preview()
        expected_zone_by_college = {
            item["college"]: item["zone_id"] for item in preview["colleges"]
        }
        expected_zone_names = {item["id"]: item["name"] for item in preview["zones"]}
        original_hashes = [user.password_hash for user in self.db.scalars(select(User)).all()]
        original_user_count = self.db.scalar(select(func.count(User.id)))

        with tempfile.TemporaryDirectory() as backup_dir:
            with patch("app.platform_routers.BACKUP_DIR", Path(backup_dir)):
                response = self.client.post(
                    "/api/admin/college-zone-allocation/apply",
                    headers=self.h(self.admin),
                    json={
                        "preview_id": preview["preview_id"],
                        "confirmed": True,
                        "reason": "Approved by test admin",
                    },
                )
            self.assertEqual(response.status_code, 200, response.text)
            self.assertEqual(len(list(Path(backup_dir).glob("*.json"))), 1)
            result = response.json()

        self.assertTrue(result["applied"])
        self.assertEqual(result["backup"]["status"], "Completed")
        checks = result["assignment_report"]["integrity_checks"]
        self.assertTrue(all(checks.values()), checks)
        self.assertEqual(result["assignment_report"]["total_colleges_assigned"], 8)
        self.assertEqual(result["assignment_report"]["total_students_assigned"], 8)
        self.assertEqual(result["assignment_report"]["total_alumni_assigned"], 4)

        self.db.expire_all()
        for student in self.db.scalars(select(Student)).all():
            zone_id = expected_zone_by_college[student.college]
            zone_name = expected_zone_names[zone_id]
            self.assertEqual(student.zone_name, zone_name)
            self.assertEqual(student.zone, zone_name)
            self.assertEqual(student.zone_incharge, result["zones"][zone_id - 1]["zone_incharge"])

        links = self.db.scalars(select(AlumniZoneLink)).all()
        self.assertEqual(len(links), 4)
        for link in links:
            alumni = self.db.get(Alumni, link.alumni_id)
            student = self.db.get(Student, alumni.student_id)
            self.assertEqual(link.zone_id, expected_zone_by_college[student.college])

        self.assertEqual(self.db.scalar(select(func.count(User.id))), original_user_count)
        self.assertEqual(
            [user.password_hash for user in self.db.scalars(select(User)).all()],
            original_hashes,
        )
        self.assertEqual(
            [(zone.name, zone.code, zone.incharge_user_id) for zone in self.db.scalars(select(MaatramZone).order_by(MaatramZone.id)).all()],
            [("Zone 1", "ZONE-1", self.incharges[0].id), ("Zone 2", "ZONE-2", self.incharges[1].id), ("Zone 3", "ZONE-3", self.incharges[2].id), ("Zone 4", "ZONE-4", self.incharges[3].id)],
        )
        history_count = self.db.scalar(select(func.count(ZoneAssignmentHistory.id)))
        alumni_history_count = self.db.scalar(
            select(func.count(ZoneAssignmentHistory.id)).where(ZoneAssignmentHistory.member_role == "alumni")
        )
        self.assertEqual(alumni_history_count, 4)
        self.assertGreaterEqual(history_count, 4)
        self.assertLessEqual(history_count, 12)
        self.assertEqual(self.db.scalar(select(func.count(BackupMetadata.id))), 1)
        self.assertEqual(self.db.scalar(select(func.count(LifecycleAuditLog.id))), 1)

        result_response = self.client.get(
            "/api/admin/college-zone-allocation/result",
            headers=self.h(self.admin),
        )
        self.assertEqual(result_response.status_code, 200, result_response.text)
        self.assertTrue(result_response.json()["applied"])

    def test_transaction_rolls_back_when_audit_fails(self):
        preview = self.preview()
        failing_client = TestClient(app, raise_server_exceptions=False)
        with tempfile.TemporaryDirectory() as backup_dir:
            with patch("app.platform_routers.BACKUP_DIR", Path(backup_dir)):
                with patch("app.platform_routers._audit", side_effect=RuntimeError("simulated failure")):
                    response = failing_client.post(
                        "/api/admin/college-zone-allocation/apply",
                        headers=self.h(self.admin),
                        json={
                            "preview_id": preview["preview_id"],
                            "confirmed": True,
                            "reason": "Rollback test",
                        },
                    )
        self.assertEqual(response.status_code, 500, response.text)

        self.db.expire_all()
        self.assertEqual(
            self.db.scalar(select(func.count(AlumniZoneLink.id))),
            0,
        )
        self.assertEqual(
            self.db.scalar(select(func.count(ZoneAssignmentHistory.id))),
            0,
        )
        self.assertEqual(
            self.db.scalar(select(func.count(LifecycleAuditLog.id))),
            0,
        )
        self.assertEqual(
            {student.zone_name for student in self.db.scalars(select(Student)).all()},
            {"Zone 1"},
        )

    def test_backup_failure_blocks_application(self):
        preview = self.preview()
        with patch(
            "app.platform_routers._create_json_backup",
            side_effect=HTTPException(500, "simulated backup failure"),
        ):
            response = self.client.post(
                "/api/admin/college-zone-allocation/apply",
                headers=self.h(self.admin),
                json={"preview_id": preview["preview_id"], "confirmed": True},
            )
        self.assertEqual(response.status_code, 500, response.text)
        self.db.expire_all()
        self.assertEqual(
            self.db.scalar(select(func.count(AlumniZoneLink.id))),
            0,
        )


if __name__ == "__main__":
    unittest.main()
