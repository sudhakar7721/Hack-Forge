import unittest
from types import SimpleNamespace

from app.college_zone_allocation import (
    build_college_zone_plan,
    detect_college_name_variations,
    normalize_college_name,
)


def zone(zone_id, name, code, incharge_user_id):
    return SimpleNamespace(
        id=zone_id,
        name=name,
        code=code,
        status="Active",
        incharge_user_id=incharge_user_id,
    )


def admin(user_id, username, display_name):
    return SimpleNamespace(
        id=user_id,
        username=username,
        display_name=display_name,
        role="admin",
        active=True,
    )


def valid_zones_and_admins():
    expected = (
        ("ZONE-1", "Zone 1", "ramesh.admin", "Ramesh K"),
        ("ZONE-2", "Zone 2", "lakshmi.admin", "Lakshmi N"),
        ("ZONE-3", "Zone 3", "senthil.admin", "Senthil P"),
        ("ZONE-4", "Zone 4", "kavitha.admin", "Kavitha M"),
    )
    zones = []
    admins = []
    for index, (code, name, username, display_name) in enumerate(expected, start=1):
        zones.append(zone(index, name, code, index))
        admins.append(admin(index, username, display_name))
    return zones, admins


class CollegeZoneAllocationTests(unittest.TestCase):
    def test_normalizes_case_and_whitespace_without_merging_aliases(self):
        self.assertEqual(normalize_college_name("  Loyola   College, Chennai "), "loyola college, chennai")
        self.assertNotEqual(
            normalize_college_name("Loyola College"),
            normalize_college_name("Loyola University"),
        )

    def test_allocates_every_college_once_with_two_or_three_per_zone(self):
        zones, admins = valid_zones_and_admins()
        students = [
            SimpleNamespace(
                id=index,
                college=f"College {index}",
                college_name=f"College {index}",
                zone_name="Old Zone",
                zone="Old Zone",
                zone_incharge="",
            )
            for index in range(1, 11)
        ]
        plan = build_college_zone_plan(
            students=students,
            alumni=[],
            alumni_zone_links=[],
            zones=zones,
            users=admins,
        )

        self.assertTrue(plan.payload["ready_to_apply"])
        self.assertEqual(len(plan.zone_by_college_key), 10)
        self.assertEqual(
            sorted(item["college_count"] for item in plan.payload["zones"]),
            [2, 2, 3, 3],
        )
        self.assertEqual(
            sum(item["students"] for item in plan.payload["zones"]),
            len(students),
        )
        self.assertEqual(
            plan.zone_by_college_key,
            build_college_zone_plan(
                students=students,
                alumni=[],
                alumni_zone_links=[],
                zones=zones,
                users=admins,
            ).zone_by_college_key,
        )

    def test_keeps_missing_and_conflicting_college_records_unassigned(self):
        zones, admins = valid_zones_and_admins()
        students = [
            SimpleNamespace(
                id=index,
                college=f"College {index}",
                college_name=f"College {index}",
                zone_name="Zone 1",
                zone="Zone 1",
                zone_incharge="Ramesh K",
            )
            for index in range(1, 9)
        ]
        students.extend([
            SimpleNamespace(
                id=9, college="", college_name="", zone_name="", zone="", zone_incharge=""
            ),
            SimpleNamespace(
                id=10,
                college="College X",
                college_name="College Y",
                zone_name="",
                zone="",
                zone_incharge="",
            ),
        ])
        alumni = [
            SimpleNamespace(id=1, student_id=None),
            SimpleNamespace(id=2, student_id=9),
            SimpleNamespace(id=3, student_id=999),
        ]
        plan = build_college_zone_plan(
            students=students,
            alumni=alumni,
            alumni_zone_links=[],
            zones=zones,
            users=admins,
        )

        self.assertTrue(plan.payload["ready_to_apply"])
        self.assertEqual(plan.payload["summary"]["unassigned_students"], 2)
        self.assertEqual(plan.payload["summary"]["unassigned_alumni"], 3)
        self.assertEqual(plan.payload["summary"]["assignable_colleges"], 8)
        reasons = {item["record_type"]: [] for item in plan.payload["unassigned_records"]}
        for item in plan.payload["unassigned_records"]:
            reasons[item["record_type"]].append(item["reason"])
        self.assertTrue(any("College information is missing" in reason for reason in reasons["student"]))
        self.assertTrue(any("fields disagree" in reason for reason in reasons["student"]))
        self.assertTrue(any("no college field" in reason for reason in reasons["alumni"]))

    def test_blocks_zone_incharge_changes_or_unfeasible_college_counts(self):
        zones, admins = valid_zones_and_admins()
        admins[0].username = "different.admin"
        students = [
            SimpleNamespace(
                id=index,
                college=f"College {index}",
                college_name=f"College {index}",
                zone_name="",
                zone="",
                zone_incharge="",
            )
            for index in range(7)
        ]
        plan = build_college_zone_plan(
            students=students,
            alumni=[],
            alumni_zone_links=[],
            zones=zones,
            users=admins,
        )
        self.assertFalse(plan.payload["ready_to_apply"])
        self.assertTrue(any("verified in-charge" in error for error in plan.payload["validation_errors"]))
        self.assertTrue(any("8–12 colleges" in error for error in plan.payload["validation_errors"]))
        self.assertEqual(plan.zone_by_college_key, {})
        self.assertEqual(plan.payload["summary"]["unassigned_colleges"], 7)

    def test_flags_possible_name_variations_without_merging_them(self):
        zones, admins = valid_zones_and_admins()
        college_names = (
            ["Loyola College, Chennai"] * 4
            + ["Loyola College, Chennai."]
            + [f"College {index}" for index in range(6, 12)]
        )
        students = [
            SimpleNamespace(
                id=index,
                college=name,
                college_name=name,
                zone_name="",
                zone="",
                zone_incharge="",
            )
            for index, name in enumerate(college_names, start=1)
        ]
        plan = build_college_zone_plan(
            students=students,
            alumni=[],
            alumni_zone_links=[],
            zones=zones,
            users=admins,
        )

        self.assertTrue(plan.payload["ready_to_apply"])
        self.assertEqual(plan.payload["summary"]["total_colleges"], 8)
        self.assertEqual(plan.payload["summary"]["name_variation_count"], 1)
        variation = plan.payload["name_variations"][0]
        self.assertEqual(
            variation["colleges"],
            ["Loyola College, Chennai", "Loyola College, Chennai."],
        )
        self.assertFalse(variation["merged_automatically"])
        self.assertEqual(len(plan.zone_by_college_key), 8)

    def test_name_variation_detection_ignores_unrelated_colleges(self):
        groups = {
            name: SimpleNamespace(key=name, name=name, names={name: 1})
            for name in ("Loyola College, Chennai", "Government Arts College, Salem")
        }
        self.assertEqual(detect_college_name_variations(groups), [])


if __name__ == "__main__":
    unittest.main()
