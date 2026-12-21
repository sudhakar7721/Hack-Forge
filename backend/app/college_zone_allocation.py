from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime
from difflib import SequenceMatcher
from itertools import combinations, product
from typing import Any, Iterable


EXPECTED_ZONE_INCHARGES = (
    ("ZONE-1", "Zone 1", "ramesh.admin", "Ramesh K"),
    ("ZONE-2", "Zone 2", "lakshmi.admin", "Lakshmi N"),
    ("ZONE-3", "Zone 3", "senthil.admin", "Senthil P"),
    ("ZONE-4", "Zone 4", "kavitha.admin", "Kavitha M"),
)


@dataclass
class CollegeGroup:
    key: str
    names: Counter[str] = field(default_factory=Counter)
    student_ids: list[int] = field(default_factory=list)
    alumni_ids: list[int] = field(default_factory=list)
    current_zones: set[str] = field(default_factory=set)
    conflict_types: set[str] = field(default_factory=set)

    @property
    def name(self) -> str:
        return min(self.names, key=lambda value: (-self.names[value], value.casefold(), value))

    @property
    def student_count(self) -> int:
        return len(self.student_ids)

    @property
    def alumni_count(self) -> int:
        return len(self.alumni_ids)

    @property
    def total_members(self) -> int:
        return self.student_count + self.alumni_count


@dataclass
class CollegeZonePlan:
    payload: dict[str, Any]
    groups_by_key: dict[str, CollegeGroup]
    zone_by_college_key: dict[str, int]
    zones_by_id: dict[int, Any]


def normalize_college_name(value: str | None) -> str:
    if not value:
        return ""
    return " ".join(unicodedata.normalize("NFKC", value).split()).casefold()


def _name_tokens(value: str) -> frozenset[str]:
    return frozenset(re.findall(r"[a-z0-9]+", normalize_college_name(value)))


def detect_college_name_variations(groups: dict[str, CollegeGroup]) -> list[dict[str, Any]]:
    entries: list[dict[str, Any]] = []
    ordered_groups = sorted(groups.values(), key=lambda group: (group.name.casefold(), group.key))
    for index, left in enumerate(ordered_groups):
        for right in ordered_groups[index + 1:]:
            if left.key == right.key:
                continue
            similarity = SequenceMatcher(None, left.key, right.key).ratio()
            if similarity < 0.88:
                continue
            left_tokens = _name_tokens(left.name)
            right_tokens = _name_tokens(right.name)
            union = left_tokens | right_tokens
            overlap = len(left_tokens & right_tokens) / len(union) if union else 0.0
            if overlap < 0.6:
                continue
            variants = []
            for group in (left, right):
                for name, record_count in group.names.items():
                    variants.append({
                        "name": name,
                        "records": record_count,
                        "college_key": group.key,
                    })
            entries.append({
                "colleges": [left.name, right.name],
                "college_keys": [left.key, right.key],
                "variants": sorted(variants, key=lambda item: (item["name"].casefold(), item["name"])),
                "similarity": round(similarity, 3),
                "token_overlap": round(overlap, 3),
                "review_required": True,
                "merged_automatically": False,
            })
    return entries


def _balanced_assignment(
    groups: dict[str, CollegeGroup],
    ordered_zones: list[Any],
) -> dict[str, int]:
    colleges = sorted(groups.values(), key=lambda group: (-group.total_members, group.key))
    count = len(colleges)
    sizes_to_try = [
        sizes for sizes in product((2, 3), repeat=len(ordered_zones))
        if sum(sizes) == count
    ]
    total_members = sum(group.total_members for group in colleges)
    best_score: tuple[Any, ...] | None = None
    best_assignment: dict[str, int] = {}

    for sizes in sizes_to_try:
        assignment: dict[str, int] = {}
        zone_loads = [0] * len(ordered_zones)

        def place_zone(zone_index: int, remaining: tuple[int, ...]) -> None:
            nonlocal best_score, best_assignment
            if zone_index == len(ordered_zones) - 1:
                selected = remaining
                if len(selected) != sizes[zone_index]:
                    return
                for college_index in selected:
                    group = colleges[college_index]
                    assignment[group.key] = zone_index
                    zone_loads[zone_index] += group.total_members
                ordered_assignment = tuple(
                    assignment[key] for key in sorted(groups)
                )
                deviations = [load * len(ordered_zones) - total_members for load in zone_loads]
                score = (
                    max((abs(value) for value in deviations), default=0),
                    sum(value * value for value in deviations),
                    ordered_assignment,
                )
                if best_score is None or score < best_score:
                    best_score = score
                    best_assignment = {
                        key: ordered_zones[index].id
                        for key, index in assignment.items()
                    }
                for college_index in selected:
                    group = colleges[college_index]
                    del assignment[group.key]
                    zone_loads[zone_index] -= group.total_members
                return

            for selected in combinations(remaining, sizes[zone_index]):
                selected_set = set(selected)
                for college_index in selected:
                    group = colleges[college_index]
                    assignment[group.key] = zone_index
                    zone_loads[zone_index] += group.total_members
                place_zone(
                    zone_index + 1,
                    tuple(index for index in remaining if index not in selected_set),
                )
                for college_index in selected:
                    group = colleges[college_index]
                    del assignment[group.key]
                    zone_loads[zone_index] -= group.total_members

        place_zone(0, tuple(range(count)))

    return best_assignment


def build_college_zone_plan(
    *,
    students: Iterable[Any],
    alumni: Iterable[Any],
    alumni_zone_links: Iterable[Any],
    zones: Iterable[Any],
    users: Iterable[Any],
) -> CollegeZonePlan:
    student_rows = sorted(students, key=lambda row: row.id)
    alumni_rows = sorted(alumni, key=lambda row: row.id)
    link_rows = sorted(alumni_zone_links, key=lambda row: (row.alumni_id, row.id))
    zone_rows = sorted(zones, key=lambda row: row.id)
    user_rows = sorted(users, key=lambda row: row.id)

    groups: dict[str, CollegeGroup] = {}
    student_key_by_id: dict[int, str | None] = {}
    unassigned: list[dict[str, Any]] = []
    conflicts: list[dict[str, Any]] = []
    validation_errors: list[str] = []
    users_by_id = {user.id: user for user in user_rows}
    zones_by_id = {zone.id: zone for zone in zone_rows}
    zone_incharge_names = {
        zone.name: users_by_id[zone.incharge_user_id].display_name
        for zone in zone_rows
        if zone.incharge_user_id in users_by_id
    }

    def mark_unassigned(record_type: str, record_id: int, reason: str) -> None:
        unassigned.append({
            "record_type": record_type,
            "record_id": record_id,
            "reason": reason,
        })

    for student in student_rows:
        current_college = (student.college or "").strip()
        legacy_college = (student.college_name or "").strip()
        current_key = normalize_college_name(current_college)
        legacy_key = normalize_college_name(legacy_college)
        if current_key and legacy_key and current_key != legacy_key:
            student_key_by_id[student.id] = None
            mark_unassigned(
                "student",
                student.id,
                "The college and legacy college name fields disagree.",
            )
            conflicts.append({
                "type": "college_field_mismatch",
                "record_type": "student",
                "record_id": student.id,
                "college_values": [current_college, legacy_college],
            })
            continue

        college_name = current_college or legacy_college
        college_key = current_key or legacy_key
        if not college_key:
            student_key_by_id[student.id] = None
            mark_unassigned("student", student.id, "College information is missing.")
            continue

        student_key_by_id[student.id] = college_key
        group = groups.setdefault(college_key, CollegeGroup(key=college_key))
        group.names[college_name] += 1
        group.student_ids.append(student.id)

        for zone_name in (student.zone_name, student.zone):
            normalized_zone = (zone_name or "").strip()
            if normalized_zone:
                group.current_zones.add(normalized_zone)
        if (
            student.zone_name
            and student.zone
            and normalize_college_name(student.zone_name) != normalize_college_name(student.zone)
        ):
            group.conflict_types.add("student_zone_fields_disagree")
            conflicts.append({
                "type": "student_zone_fields_disagree",
                "record_type": "student",
                "record_id": student.id,
                "college": group.name,
                "zone_name": student.zone_name,
                "legacy_zone": student.zone,
            })
        expected_incharge = zone_incharge_names.get(student.zone_name or "")
        if (
            expected_incharge
            and student.zone_incharge
            and student.zone_incharge.strip() != expected_incharge
        ):
            group.conflict_types.add("student_zone_incharge_mismatch")
            conflicts.append({
                "type": "student_zone_incharge_mismatch",
                "record_type": "student",
                "record_id": student.id,
                "college": group.name,
                "current_zone": student.zone_name,
                "current_incharge": student.zone_incharge,
                "expected_incharge": expected_incharge,
            })

    links_by_alumni_id: dict[int, list[Any]] = {}
    for link in link_rows:
        links_by_alumni_id.setdefault(link.alumni_id, []).append(link)
    known_alumni_ids = {row.id for row in alumni_rows}
    for alumni_id, alumni_links in links_by_alumni_id.items():
        if alumni_id not in known_alumni_ids:
            conflicts.append({
                "type": "orphaned_alumni_zone_link",
                "record_type": "alumni",
                "record_id": alumni_id,
                "zone_link_count": len(alumni_links),
            })
            validation_errors.append(
                f"Zone links exist for missing alumni record {alumni_id}."
            )
        if len(alumni_links) > 1:
            conflicts.append({
                "type": "alumni_multiple_zone_links",
                "record_type": "alumni",
                "record_id": alumni_id,
                "zone_link_count": len(alumni_links),
            })
            validation_errors.append(
                f"Alumni record {alumni_id} has multiple zone links."
            )
        for link in alumni_links:
            if link.zone_id not in zones_by_id:
                conflicts.append({
                    "type": "alumni_zone_link_unknown_zone",
                    "record_type": "alumni",
                    "record_id": alumni_id,
                    "zone_id": link.zone_id,
                })
                validation_errors.append(
                    f"Alumni record {alumni_id} is linked to an unknown zone."
                )

    for alumni_row in alumni_rows:
        if alumni_row.student_id is None:
            mark_unassigned(
                "alumni",
                alumni_row.id,
                "No linked student record; the existing alumni schema has no college field.",
            )
            continue
        college_key = student_key_by_id.get(alumni_row.student_id)
        if alumni_row.student_id not in student_key_by_id:
            mark_unassigned(
                "alumni",
                alumni_row.id,
                "The linked student record does not exist.",
            )
            continue
        if college_key is None:
            mark_unassigned(
                "alumni",
                alumni_row.id,
                "The linked student has missing or conflicting college information.",
            )
            continue

        group = groups[college_key]
        group.alumni_ids.append(alumni_row.id)
        alumni_links = links_by_alumni_id.get(alumni_row.id, [])
        for link in alumni_links:
            zone = zones_by_id.get(link.zone_id)
            if zone:
                group.current_zones.add(zone.name)

    for group in groups.values():
        if len(group.current_zones) > 1:
            group.conflict_types.add("college_members_split_across_zones")
            conflicts.append({
                "type": "college_members_split_across_zones",
                "college": group.name,
                "current_zones": sorted(group.current_zones, key=str.casefold),
            })

    expected_codes = {entry[0] for entry in EXPECTED_ZONE_INCHARGES}
    active_zones = [zone for zone in zone_rows if zone.status == "Active"]
    if len(zone_rows) != len(EXPECTED_ZONE_INCHARGES):
        validation_errors.append("The database must contain exactly four existing zones.")
    if len(active_zones) != len(EXPECTED_ZONE_INCHARGES):
        validation_errors.append("All four existing zones must be active.")

    ordered_zones: list[Any] = []
    for code, expected_name, expected_username, expected_display_name in EXPECTED_ZONE_INCHARGES:
        matches = [zone for zone in zone_rows if zone.code.strip().upper() == code]
        if len(matches) != 1:
            validation_errors.append(f"Expected exactly one existing zone with code {code}.")
            continue
        zone = matches[0]
        if zone.name != expected_name or zone.status != "Active":
            validation_errors.append(
                f"{expected_name} must remain active with its existing name and code."
            )
        incharge = users_by_id.get(zone.incharge_user_id)
        if (
            not incharge
            or not incharge.active
            or incharge.role != "admin"
            or incharge.username != expected_username
            or incharge.display_name != expected_display_name
        ):
            validation_errors.append(
                f"{expected_name} must retain its verified in-charge account."
            )
        ordered_zones.append(zone)

    if not 8 <= len(groups) <= 12:
        validation_errors.append(
            "A 2–3 college assignment for each of four zones requires 8–12 colleges."
        )

    zone_by_college_key: dict[str, int] = {}
    if not validation_errors:
        zone_by_college_key = _balanced_assignment(groups, ordered_zones)
        if len(zone_by_college_key) != len(groups):
            validation_errors.append("A complete college allocation could not be generated.")

    zone_loads = {
        zone.id: {"students": 0, "alumni": 0, "college_keys": []}
        for zone in ordered_zones
    }
    for college_key, zone_id in zone_by_college_key.items():
        group = groups[college_key]
        load = zone_loads[zone_id]
        load["students"] += group.student_count
        load["alumni"] += group.alumni_count
        load["college_keys"].append(college_key)

    if zone_by_college_key:
        for zone in ordered_zones:
            college_count = len(zone_loads[zone.id]["college_keys"])
            if not 2 <= college_count <= 3:
                validation_errors.append(
                    f"{zone.name} would receive {college_count} colleges; each zone requires 2–3."
                )

    college_payload = []
    for key in sorted(groups):
        group = groups[key]
        zone_id = zone_by_college_key.get(key)
        zone = zones_by_id.get(zone_id)
        incharge = users_by_id.get(zone.incharge_user_id) if zone else None
        current_zones = sorted(group.current_zones, key=str.casefold)
        college_payload.append({
            "college": group.name,
            "students": group.student_count,
            "alumni": group.alumni_count,
            "total_members": group.total_members,
            "current_zones": current_zones,
            "current_zone": (
                "Conflict" if len(current_zones) > 1
                else current_zones[0] if current_zones
                else "Unassigned"
            ),
            "assigned_zone": zone.name if zone else "Not proposed",
            "zone_id": zone.id if zone else None,
            "zone_incharge": incharge.display_name if incharge else "",
            "conflicts": sorted(group.conflict_types),
        })

    zone_payload = []
    for zone in ordered_zones:
        load = zone_loads[zone.id]
        incharge = users_by_id.get(zone.incharge_user_id)
        college_names = sorted(
            (groups[key].name for key in load["college_keys"]),
            key=str.casefold,
        )
        zone_payload.append({
            "id": zone.id,
            "name": zone.name,
            "code": zone.code,
            "zone_incharge": incharge.display_name if incharge else "",
            "incharge_username": incharge.username if incharge else "",
            "colleges": college_names,
            "college_count": len(college_names),
            "students": load["students"],
            "alumni": load["alumni"],
            "total_members": load["students"] + load["alumni"],
        })

    name_variations = detect_college_name_variations(groups)
    snapshot = {
        "zones": [
            {
                "id": zone.id,
                "name": zone.name,
                "code": zone.code,
                "status": zone.status,
                "incharge_user_id": zone.incharge_user_id,
                "incharge": (
                    users_by_id[zone.incharge_user_id].username
                    if zone.incharge_user_id in users_by_id else None
                ),
            }
            for zone in zone_rows
        ],
        "students": [
            {
                "id": row.id,
                "college": row.college,
                "college_name": row.college_name,
                "zone_name": row.zone_name,
                "zone": row.zone,
                "zone_incharge": row.zone_incharge,
            }
            for row in student_rows
        ],
        "alumni": [
            {"id": row.id, "student_id": row.student_id}
            for row in alumni_rows
        ],
        "alumni_zone_links": [
            {"alumni_id": link.alumni_id, "zone_id": link.zone_id}
            for link in link_rows
        ],
        "zone_assignments": sorted(zone_by_college_key.items()),
        "name_variations": name_variations,
    }
    preview_id = hashlib.sha256(
        json.dumps(snapshot, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()

    unassigned_students = sum(row["record_type"] == "student" for row in unassigned)
    unassigned_alumni = sum(row["record_type"] == "alumni" for row in unassigned)
    summary = {
        "total_colleges": len(groups),
        "total_students": len(student_rows),
        "total_alumni": len(alumni_rows),
        "total_members": len(student_rows) + len(alumni_rows),
        "total_zones": len(zone_rows),
        "assignable_colleges": len(zone_by_college_key),
        "assignable_students": sum(group.student_count for group in groups.values()),
        "assignable_alumni": sum(group.alumni_count for group in groups.values()),
        "assignable_members": sum(group.total_members for group in groups.values()),
        "unassigned_students": unassigned_students,
        "unassigned_alumni": unassigned_alumni,
        "unassigned_members": unassigned_students + unassigned_alumni,
        "unassigned_colleges": len(groups) - len(zone_by_college_key),
        "conflict_count": len(conflicts),
        "name_variation_count": len(name_variations),
    }
    payload = {
        "preview_id": preview_id,
        "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "ready_to_apply": not validation_errors,
        "applied": False,
        "summary": summary,
        "colleges": college_payload,
        "zones": zone_payload,
        "unassigned_records": unassigned,
        "conflicts": conflicts,
        "name_variations": name_variations,
        "validation_errors": validation_errors,
    }
    return CollegeZonePlan(
        payload=payload,
        groups_by_key=groups,
        zone_by_college_key=zone_by_college_key,
        zones_by_id=zones_by_id,
    )
