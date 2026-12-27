#!/usr/bin/env python3
"""MirrorMap: educational CLI for the measurement and anchor layer of a virtual mirror.

Reads a synthetic body-profile list, synthetic ease rules and a synthetic garment
size chart, then recommends a size per garment, explains the ease at every
landmark, and estimates where body landmarks sit vertically for an overlay.
Standard library only. No camera, no image, no model: numbers only.

Author: Dina Torabi (https://github.com/Dinameat)
Copyright (c) 2026 Dina Torabi. Licensed under GPL-3.0-or-later (see LICENSE).
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import defaultdict
from collections.abc import Iterator
from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Context, Decimal, InvalidOperation
from pathlib import Path
from typing import Any, NoReturn

EXIT_OK = 0
EXIT_USAGE = 1
EXIT_DATA_ERROR = 2

PROFILE_COLUMNS = (
    "profile_id",
    "profile_name",
    "height_cm",
    "shoulder_cm",
    "bust_cm",
    "waist_cm",
    "hips_cm",
    "inseam_cm",
    "arm_cm",
)
RULE_COLUMNS = ("garment_type", "landmark", "min_ease_cm", "max_ease_cm")
SIZE_COLUMNS = (
    "garment_id",
    "garment_name",
    "garment_type",
    "size",
    "bust_cm",
    "waist_cm",
    "hips_cm",
    "shoulder_cm",
    "sleeve_cm",
    "inseam_cm",
)

# Landmarks in body order (top to bottom for the circumference/length ones).
LANDMARKS = ("bust", "waist", "hips", "shoulder", "sleeve", "inseam")
LANDMARK_INDEX = {name: idx for idx, name in enumerate(LANDMARKS)}

# Which body measurement each garment landmark is compared against.
LANDMARK_BODY_FIELD = {
    "bust": "bust_cm",
    "waist": "waist_cm",
    "hips": "hips_cm",
    "shoulder": "shoulder_cm",
    "sleeve": "arm_cm",
    "inseam": "inseam_cm",
}
# Which column in garment_sizes.csv holds each landmark.
LANDMARK_SIZE_COLUMN = {
    "bust": "bust_cm",
    "waist": "waist_cm",
    "hips": "hips_cm",
    "shoulder": "shoulder_cm",
    "sleeve": "sleeve_cm",
    "inseam": "inseam_cm",
}

# Standard anthropometric approximations: landmark height as a fraction of stature.
ANCHOR_FRACTIONS = (
    ("top_of_head", Decimal("1.000")),
    ("shoulder", Decimal("0.818")),
    ("bust", Decimal("0.720")),
    ("waist", Decimal("0.620")),
    ("hip", Decimal("0.530")),
    ("knee", Decimal("0.285")),
    ("ankle", Decimal("0.039")),
)

# Wide enough that rounding a very large or very precise measurement never overflows
# the default 28-digit context.
_WIDE = Context(prec=60)
_TWO = Decimal(2)


class MapDataError(Exception):
    """Raised when input CSVs or option values break the documented rules (exit code 2)."""


class MapArgumentParser(argparse.ArgumentParser):
    """ArgumentParser that uses the documented usage exit code (1, not argparse's 2)."""

    def error(self, message: str) -> NoReturn:
        self.print_usage(sys.stderr)
        self.exit(EXIT_USAGE, f"{self.prog}: error: {message}\n")


@dataclass(frozen=True)
class Profile:
    profile_id: str
    profile_name: str
    height_cm: Decimal
    shoulder_cm: Decimal
    bust_cm: Decimal
    waist_cm: Decimal
    hips_cm: Decimal
    inseam_cm: Decimal
    arm_cm: Decimal


@dataclass(frozen=True)
class EaseRule:
    garment_type: str
    landmark: str
    min_ease_cm: Decimal
    max_ease_cm: Decimal
    midpoint: Decimal = field(init=False)

    def __post_init__(self) -> None:
        object.__setattr__(self, "midpoint", (self.min_ease_cm + self.max_ease_cm) / _TWO)


@dataclass(frozen=True)
class SizeRow:
    garment_id: str
    garment_name: str
    garment_type: str
    size: str
    index: int
    measurements: dict[str, Decimal]  # landmark -> garment measurement in cm


# --------------------------------------------------------------------------- #
# Parsing helpers
# --------------------------------------------------------------------------- #
def _parse_decimal(raw: str, field_name: str, context: str) -> Decimal:
    text = raw.strip()
    if not text or "_" in text:
        raise MapDataError(f"{context}: invalid {field_name} {raw!r}")
    try:
        value = Decimal(text)
    except InvalidOperation as exc:
        raise MapDataError(f"{context}: invalid {field_name} {raw!r}") from exc
    if not value.is_finite():
        raise MapDataError(f"{context}: invalid {field_name} {raw!r}")
    return value


def _parse_positive_decimal(raw: str, field_name: str, context: str) -> Decimal:
    value = _parse_decimal(raw, field_name, context)
    if value <= 0:
        raise MapDataError(f"{context}: {field_name} must be positive, got {raw.strip()!r}")
    return value


def _parse_non_negative_decimal(raw: str, field_name: str, context: str) -> Decimal:
    value = _parse_decimal(raw, field_name, context)
    if value < 0:
        raise MapDataError(f"{context}: {field_name} must be zero or more, got {raw.strip()!r}")
    return value


def _out(value: Decimal, places: int) -> float:
    """Decimal -> JSON float, rounded half up to a fixed number of places."""
    quantum = Decimal(1).scaleb(-places)
    return float(value.quantize(quantum, rounding=ROUND_HALF_UP, context=_WIDE))


def _num(value: Decimal) -> str:
    """Format a measurement without a pointless trailing .0 (32.0 -> 32, 32.5 -> 32.5)."""
    text = format(value.normalize(), "f")
    return text.rstrip("0").rstrip(".") if "." in text else text


# --------------------------------------------------------------------------- #
# CSV loading and validation
# --------------------------------------------------------------------------- #
def _iter_csv_rows(
    path: Path, label: str, expected: tuple[str, ...]
) -> Iterator[tuple[str, dict[str, str]]]:
    if not path.exists():
        raise MapDataError(f"Missing {label} file: {path}")
    try:
        with path.open("r", encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle)
            if not reader.fieldnames:
                raise MapDataError(f"{path}: missing CSV header")
            missing = [col for col in expected if col not in reader.fieldnames]
            if missing:
                raise MapDataError(f"{path}: missing required columns: {', '.join(missing)}")
            for row_num, row in enumerate(reader, start=2):
                context = f"{path}:{row_num}"
                if None in row or any(v is None for v in row.values()):
                    raise MapDataError(
                        f"{context}: malformed row (expected {len(expected)} columns: {', '.join(expected)})"
                    )
                yield context, row
    except UnicodeDecodeError as exc:
        raise MapDataError(f"{path}: file is not valid UTF-8 ({exc})") from exc
    except csv.Error as exc:
        raise MapDataError(f"{path}: CSV error ({exc})") from exc
    except OSError as exc:
        raise MapDataError(f"{path}: cannot open file ({exc})") from exc


def load_profiles(path: Path) -> list[Profile]:
    profiles: list[Profile] = []
    seen_ids: dict[str, str] = {}  # lower-cased profile_id -> as written in the file
    measurement_fields = tuple(f for f in PROFILE_COLUMNS if f.endswith("_cm"))

    for context, row in _iter_csv_rows(path, "body profiles", PROFILE_COLUMNS):
        profile_id = row["profile_id"].strip()
        if not profile_id:
            raise MapDataError(f"{context}: empty profile_id")
        earlier = seen_ids.get(profile_id.lower())
        if earlier is not None:
            if earlier == profile_id:
                raise MapDataError(f"{context}: duplicate profile_id {profile_id!r}")
            raise MapDataError(
                f"{context}: profile_id {profile_id!r} differs only in letter case from {earlier!r}"
            )
        profile_name = row["profile_name"].strip()
        if not profile_name:
            raise MapDataError(f"{context}: empty profile_name for {profile_id}")

        values = {
            f: _parse_positive_decimal(row[f], f, context) for f in measurement_fields
        }
        seen_ids[profile_id.lower()] = profile_id
        profiles.append(
            Profile(
                profile_id=profile_id,
                profile_name=profile_name,
                height_cm=values["height_cm"],
                shoulder_cm=values["shoulder_cm"],
                bust_cm=values["bust_cm"],
                waist_cm=values["waist_cm"],
                hips_cm=values["hips_cm"],
                inseam_cm=values["inseam_cm"],
                arm_cm=values["arm_cm"],
            )
        )

    if not profiles:
        raise MapDataError(f"{path}: no body profiles found")
    return profiles


def load_rules(path: Path) -> dict[tuple[str, str], EaseRule]:
    rules: dict[tuple[str, str], EaseRule] = {}
    for context, row in _iter_csv_rows(path, "ease rules", RULE_COLUMNS):
        garment_type = row["garment_type"].strip().lower()
        if not garment_type:
            raise MapDataError(f"{context}: empty garment_type")
        landmark = row["landmark"].strip().lower()
        if landmark not in LANDMARK_INDEX:
            raise MapDataError(
                f"{context}: unknown landmark {row['landmark']!r} "
                f"(must be one of {', '.join(LANDMARKS)})"
            )
        key = (garment_type, landmark)
        if key in rules:
            raise MapDataError(f"{context}: duplicate ease rule for {garment_type}/{landmark}")

        min_ease = _parse_non_negative_decimal(row["min_ease_cm"], "min_ease_cm", context)
        max_ease = _parse_non_negative_decimal(row["max_ease_cm"], "max_ease_cm", context)
        if min_ease > max_ease:
            raise MapDataError(
                f"{context}: min_ease_cm {_num(min_ease)} is greater than "
                f"max_ease_cm {_num(max_ease)} for {garment_type}/{landmark}"
            )
        rules[key] = EaseRule(
            garment_type=garment_type,
            landmark=landmark,
            min_ease_cm=min_ease,
            max_ease_cm=max_ease,
        )

    if not rules:
        raise MapDataError(f"{path}: no ease rules found")
    return rules


def load_sizes(path: Path, rules: dict[tuple[str, str], EaseRule]) -> list[SizeRow]:
    rows: list[SizeRow] = []
    seen: set[tuple[str, str]] = set()
    garment_ids: dict[str, str] = {}  # lower-cased garment_id -> as written in the file

    for context, row in _iter_csv_rows(path, "garment sizes", SIZE_COLUMNS):
        garment_id = row["garment_id"].strip()
        if not garment_id:
            raise MapDataError(f"{context}: empty garment_id")
        earlier_gid = garment_ids.get(garment_id.lower())
        if earlier_gid is not None and earlier_gid != garment_id:
            raise MapDataError(
                f"{context}: garment_id {garment_id!r} differs only in letter case from {earlier_gid!r}"
            )
        garment_ids[garment_id.lower()] = garment_id
        garment_name = row["garment_name"].strip()
        if not garment_name:
            raise MapDataError(f"{context}: empty garment_name for {garment_id}")
        garment_type = row["garment_type"].strip().lower()
        if not garment_type:
            raise MapDataError(f"{context}: empty garment_type for {garment_id}")
        size = row["size"].strip()
        if not size:
            raise MapDataError(f"{context}: empty size for {garment_id}")

        key = (garment_id, size)
        if key in seen:
            raise MapDataError(f"{context}: duplicate size {size!r} for garment {garment_id!r}")

        measurements: dict[str, Decimal] = {}
        for landmark in LANDMARKS:
            column = LANDMARK_SIZE_COLUMN[landmark]
            raw = row[column].strip()
            if raw:
                measurements[landmark] = _parse_positive_decimal(raw, column, context)

        seen.add(key)
        rows.append(
            SizeRow(
                garment_id=garment_id,
                garment_name=garment_name,
                garment_type=garment_type,
                size=size,
                index=len(rows),
                measurements=measurements,
            )
        )

    if not rows:
        raise MapDataError(f"{path}: no garment sizes found")

    _validate_garments(rows, rules)
    return rows


def _garment_groups(rows: list[SizeRow]) -> dict[str, list[SizeRow]]:
    groups: dict[str, list[SizeRow]] = defaultdict(list)
    for row in rows:
        groups[row.garment_id].append(row)
    return groups


def _validate_garments(rows: list[SizeRow], rules: dict[tuple[str, str], EaseRule]) -> None:
    valid_types = {gtype for gtype, _ in rules}
    by_garment = _garment_groups(rows)

    for garment_id in sorted(by_garment):
        garment_rows = by_garment[garment_id]
        first = garment_rows[0]
        if first.garment_type not in valid_types:
            raise MapDataError(
                f"garment {garment_id!r} ({first.garment_name}): garment_type "
                f"{first.garment_type!r} has no ease rules"
            )
        if not first.measurements:
            raise MapDataError(
                f"garment {garment_id!r} ({first.garment_name}): no measurements on any size"
            )

        landmarks = set(first.measurements)
        for row in garment_rows:
            if row.garment_name != first.garment_name:
                raise MapDataError(
                    f"garment {garment_id!r}: size {row.size!r} has garment_name "
                    f"{row.garment_name!r}, expected {first.garment_name!r}"
                )
            if row.garment_type != first.garment_type:
                raise MapDataError(
                    f"garment {garment_id!r}: size {row.size!r} has garment_type "
                    f"{row.garment_type!r}, expected {first.garment_type!r}"
                )
            if set(row.measurements) != landmarks:
                raise MapDataError(
                    f"garment {garment_id!r}: size {row.size!r} measures a different set of "
                    f"landmarks than size {first.size!r}"
                )

        for landmark in sorted(landmarks):
            if (first.garment_type, landmark) not in rules:
                raise MapDataError(
                    f"garment {garment_id!r} ({first.garment_name}): no ease rule for "
                    f"{first.garment_type}/{landmark}"
                )


# --------------------------------------------------------------------------- #
# Lookups
# --------------------------------------------------------------------------- #
def _find_profile(profiles: list[Profile], key: str) -> Profile:
    wanted = key.strip().lower()
    by_id = {p.profile_id.lower(): p for p in profiles}
    if wanted in by_id:
        return by_id[wanted]

    by_name = [p for p in profiles if p.profile_name.lower() == wanted]
    if len(by_name) == 1:
        return by_name[0]
    if len(by_name) > 1:
        ids = ", ".join(p.profile_id for p in by_name)
        raise MapDataError(f"Profile name {key!r} is ambiguous (matches {ids}); use a profile ID")

    available = ", ".join(f"{p.profile_id} ({p.profile_name})" for p in profiles)
    raise MapDataError(f"Unknown profile: {key!r} (available: {available})")


def _find_garment(groups: dict[str, list[SizeRow]], key: str) -> list[SizeRow]:
    wanted = key.strip().lower()
    by_id = {gid.lower(): gid for gid in groups}
    if wanted in by_id:
        return groups[by_id[wanted]]

    by_name = [gid for gid in groups if groups[gid][0].garment_name.lower() == wanted]
    if len(by_name) == 1:
        return groups[by_name[0]]
    if len(by_name) > 1:
        ids = ", ".join(sorted(by_name))
        raise MapDataError(f"Garment name {key!r} is ambiguous (matches {ids}); use a garment ID")

    available = ", ".join(f"{gid} ({groups[gid][0].garment_name})" for gid in sorted(groups))
    raise MapDataError(f"Unknown garment: {key!r} (available: {available})")


# --------------------------------------------------------------------------- #
# Fit logic
# --------------------------------------------------------------------------- #
def _fit_size(
    profile: Profile, row: SizeRow, rules: dict[tuple[str, str], EaseRule]
) -> dict[str, Any]:
    """Evaluate one size on one profile. Pure Decimal arithmetic."""
    checks: list[dict[str, Any]] = []
    total_violation = Decimal(0)
    total_offset = Decimal(0)

    for landmark in LANDMARKS:
        garment = row.measurements.get(landmark)
        if garment is None:
            continue
        rule = rules[(row.garment_type, landmark)]
        body = getattr(profile, LANDMARK_BODY_FIELD[landmark])
        ease = garment - body

        if ease < rule.min_ease_cm:
            verdict = "tight"
            violation = rule.min_ease_cm - ease
        elif ease > rule.max_ease_cm:
            verdict = "loose"
            violation = ease - rule.max_ease_cm
        else:
            verdict = "ok"
            violation = Decimal(0)

        offset = abs(ease - rule.midpoint)
        total_violation += violation
        total_offset += offset
        checks.append(
            {
                "landmark": landmark,
                "body_cm": body,
                "garment_cm": garment,
                "ease_cm": ease,
                "min_ease_cm": rule.min_ease_cm,
                "max_ease_cm": rule.max_ease_cm,
                "verdict": verdict,
                "violation_cm": violation,
                "offset_cm": offset,
            }
        )

    return {
        "size": row.size,
        "index": row.index,
        "total_violation_cm": total_violation,
        "total_offset_cm": total_offset,
        "status": "fits" if total_violation == 0 else "no clean fit",
        "checks": checks,
    }


def _rank_sizes(
    profile: Profile, garment_rows: list[SizeRow], rules: dict[tuple[str, str], EaseRule]
) -> list[dict[str, Any]]:
    """Best size first: least violation, then closest to the middle of every ease range,
    then the size listed first in the file (charts are listed small to large)."""
    fits = [_fit_size(profile, row, rules) for row in garment_rows]
    return sorted(fits, key=lambda f: (f["total_violation_cm"], f["total_offset_cm"], f["index"]))


def _public_fit(fit: dict[str, Any]) -> dict[str, Any]:
    return {
        "size": fit["size"],
        "status": fit["status"],
        "total_violation_cm": _out(fit["total_violation_cm"], 1),
        "total_offset_cm": _out(fit["total_offset_cm"], 2),
    }


def build_fit(
    profiles: list[Profile],
    rules: dict[tuple[str, str], EaseRule],
    groups: dict[str, list[SizeRow]],
    profile_key: str,
    garment_key: str,
) -> dict[str, Any]:
    profile = _find_profile(profiles, profile_key)
    garment_rows = _find_garment(groups, garment_key)
    ranked = _rank_sizes(profile, garment_rows, rules)
    best = ranked[0]
    first = garment_rows[0]
    return {
        "profile": {
            "profile_id": profile.profile_id,
            "profile_name": profile.profile_name,
            "height_cm": _out(profile.height_cm, 1),
        },
        "garment": {
            "garment_id": first.garment_id,
            "garment_name": first.garment_name,
            "garment_type": first.garment_type,
        },
        "recommended_size": best["size"],
        "status": best["status"],
        "total_violation_cm": _out(best["total_violation_cm"], 1),
        "total_offset_cm": _out(best["total_offset_cm"], 2),
        "checks": [
            {
                "landmark": c["landmark"],
                "body_cm": _out(c["body_cm"], 1),
                "garment_cm": _out(c["garment_cm"], 1),
                "ease_cm": _out(c["ease_cm"], 1),
                "min_ease_cm": _out(c["min_ease_cm"], 1),
                "max_ease_cm": _out(c["max_ease_cm"], 1),
                "verdict": c["verdict"],
                "violation_cm": _out(c["violation_cm"], 1),
                "offset_cm": _out(c["offset_cm"], 2),
            }
            for c in best["checks"]
        ],
        "alternatives": [_public_fit(f) for f in ranked[1:]],
    }


def build_size(
    profiles: list[Profile],
    rules: dict[tuple[str, str], EaseRule],
    groups: dict[str, list[SizeRow]],
    profile_key: str,
) -> dict[str, Any]:
    profile = _find_profile(profiles, profile_key)
    garments: list[dict[str, Any]] = []
    for garment_id in sorted(groups):
        garment_rows = groups[garment_id]
        ranked = _rank_sizes(profile, garment_rows, rules)
        best = ranked[0]
        runner_up = ranked[1] if len(ranked) > 1 else None
        garments.append(
            {
                "garment_id": garment_id,
                "garment_name": garment_rows[0].garment_name,
                "garment_type": garment_rows[0].garment_type,
                "recommended_size": best["size"],
                "status": best["status"],
                "total_violation_cm": _out(best["total_violation_cm"], 1),
                "total_offset_cm": _out(best["total_offset_cm"], 2),
                "runner_up": _public_fit(runner_up) if runner_up else None,
            }
        )
    clean = sum(1 for g in garments if g["status"] == "fits")
    return {
        "profile": {
            "profile_id": profile.profile_id,
            "profile_name": profile.profile_name,
            "height_cm": _out(profile.height_cm, 1),
            "bust_cm": _out(profile.bust_cm, 1),
            "waist_cm": _out(profile.waist_cm, 1),
            "hips_cm": _out(profile.hips_cm, 1),
        },
        "garments": garments,
        "clean_fits": clean,
        "garments_total": len(garments),
    }


def build_matrix(
    profiles: list[Profile],
    rules: dict[tuple[str, str], EaseRule],
    groups: dict[str, list[SizeRow]],
) -> dict[str, Any]:
    garment_ids = sorted(groups)
    rows: list[dict[str, Any]] = []
    for profile in profiles:
        cells: list[dict[str, Any]] = []
        clean_count = 0
        for gid in garment_ids:
            g_rows = groups[gid]
            best = _rank_sizes(profile, g_rows, rules)[0]
            if best["status"] == "fits":
                clean_count += 1
            issues = [
                f"{c['landmark']}:{c['verdict']}({'+' if c['verdict'] == 'loose' else '-'}{_out(c['violation_cm'], 1):g})"
                for c in best["checks"]
                if c["verdict"] != "ok"
            ]
            cells.append(
                {
                    "garment_id": gid,
                    "garment_name": g_rows[0].garment_name,
                    "recommended_size": best["size"],
                    "status": best["status"],
                    "total_violation_cm": _out(best["total_violation_cm"], 1),
                    "issues": issues,
                }
            )
        rows.append(
            {
                "profile_id": profile.profile_id,
                "profile_name": profile.profile_name,
                "clean_fits": clean_count,
                "garments_total": len(garment_ids),
                "fits": cells,
            }
        )
    return {
        "garments": [
            {"garment_id": gid, "garment_name": groups[gid][0].garment_name}
            for gid in garment_ids
        ],
        "rows": rows,
    }


def build_anchors(profiles: list[Profile], profile_key: str) -> dict[str, Any]:
    profile = _find_profile(profiles, profile_key)
    height = profile.height_cm
    anchors: list[dict[str, Any]] = []
    shoulder_height: Decimal | None = None

    for name, fraction in ANCHOR_FRACTIONS:
        from_floor = height * fraction
        if name == "shoulder":
            shoulder_height = from_floor
        anchors.append(
            {
                "landmark": name,
                "fraction_of_height": _out(fraction, 3),
                "height_from_floor_cm": _out(from_floor, 1),
                "screen_y": _out(Decimal(1) - fraction, 4),
            }
        )

    if shoulder_height is None:  # pragma: no cover - ANCHOR_FRACTIONS always has a shoulder
        raise MapDataError("Internal error: shoulder anchor missing")

    wrist_height = shoulder_height - profile.arm_cm
    anchors.append(
        {
            "landmark": "wrist",
            "fraction_of_height": None,
            "height_from_floor_cm": _out(wrist_height, 1),
            "screen_y": _out(Decimal(1) - wrist_height / height, 4),
        }
    )
    return {
        "profile": {
            "profile_id": profile.profile_id,
            "profile_name": profile.profile_name,
            "height_cm": _out(height, 1),
            "arm_cm": _out(profile.arm_cm, 1),
        },
        "coordinate_note": "screen_y is 0.0 at the top of the head and 1.0 at the floor",
        "anchors": anchors,
    }


def build_summary(
    profiles: list[Profile],
    rules: dict[tuple[str, str], EaseRule],
    sizes: list[SizeRow],
    groups: dict[str, list[SizeRow]],
) -> dict[str, Any]:
    garment_ids = sorted(groups)
    pairs = len(profiles) * len(garment_ids)
    clean = 0
    tight_counts: dict[str, int] = {landmark: 0 for landmark in LANDMARKS}
    per_garment: list[dict[str, Any]] = []

    for garment_id in garment_ids:
        garment_rows = groups[garment_id]
        garment_clean = 0
        for profile in profiles:
            best = _rank_sizes(profile, garment_rows, rules)[0]
            if best["status"] == "fits":
                clean += 1
                garment_clean += 1
            for check in best["checks"]:
                if check["verdict"] == "tight":
                    tight_counts[check["landmark"]] += 1
        per_garment.append(
            {
                "garment_id": garment_id,
                "garment_name": garment_rows[0].garment_name,
                "garment_type": garment_rows[0].garment_type,
                "sizes": len(garment_rows),
                "clean_fits": garment_clean,
                "profiles": len(profiles),
            }
        )

    best_garment = sorted(per_garment, key=lambda g: (-g["clean_fits"], g["garment_id"]))[0]
    most_tight = sorted(
        (landmark for landmark in LANDMARKS if tight_counts[landmark] > 0),
        key=lambda name: (-tight_counts[name], LANDMARK_INDEX[name]),
    )
    return {
        "profiles": len(profiles),
        "garments": len(garment_ids),
        "size_rows": len(sizes),
        "ease_rules": len(rules),
        "profile_garment_pairs": pairs,
        "clean_fits": clean,
        "no_clean_fit": pairs - clean,
        "clean_fit_pct": _out(Decimal(clean * 100) / Decimal(pairs), 1) if pairs else None,
        "best_covered_garment": {
            "garment_id": best_garment["garment_id"],
            "garment_name": best_garment["garment_name"],
            "clean_fits": best_garment["clean_fits"],
            "profiles": best_garment["profiles"],
        },
        "most_common_tight_landmark": (
            {"landmark": most_tight[0], "times": tight_counts[most_tight[0]]}
            if most_tight
            else None
        ),
        "tight_landmarks": tight_counts,
        "garment_breakdown": per_garment,
    }


def build_ease(rules: dict[tuple[str, str], EaseRule]) -> list[dict[str, Any]]:
    by_type: dict[str, list[EaseRule]] = defaultdict(list)
    for rule in rules.values():
        by_type[rule.garment_type].append(rule)
    return [
        {
            "garment_type": garment_type,
            "landmarks": [
                {
                    "landmark": r.landmark,
                    "min_ease_cm": _out(r.min_ease_cm, 1),
                    "max_ease_cm": _out(r.max_ease_cm, 1),
                }
                for r in sorted(by_type[garment_type], key=lambda item: LANDMARK_INDEX[item.landmark])
            ],
        }
        for garment_type in sorted(by_type)
    ]


def build_profiles(profiles: list[Profile]) -> list[dict[str, Any]]:
    return [
        {
            "profile_id": p.profile_id,
            "profile_name": p.profile_name,
            "height_cm": _out(p.height_cm, 1),
            "shoulder_cm": _out(p.shoulder_cm, 1),
            "bust_cm": _out(p.bust_cm, 1),
            "waist_cm": _out(p.waist_cm, 1),
            "hips_cm": _out(p.hips_cm, 1),
            "inseam_cm": _out(p.inseam_cm, 1),
            "arm_cm": _out(p.arm_cm, 1),
        }
        for p in profiles
    ]


# --------------------------------------------------------------------------- #
# Text rendering
# --------------------------------------------------------------------------- #
def _check_line(c: dict[str, Any]) -> str:
    allowed = f"{c['min_ease_cm']:g}–{c['max_ease_cm']:g}"
    if c["verdict"] == "ok":
        detail = "ok"
    else:
        sign = "+" if c["verdict"] == "loose" else "−"
        detail = f"{c['verdict']} ({sign}{c['violation_cm']:g} cm)"
    return (
        f"  {c['landmark']:<9} body {c['body_cm']:>6g}  garment {c['garment_cm']:>6g}  "
        f"ease {c['ease_cm']:>+6g}  allowed {allowed:>9}  {detail}"
    )


def render_text(command: str, payload: Any) -> str:
    if command == "summary":
        best = payload["best_covered_garment"]
        tight = payload["most_common_tight_landmark"]
        tight_line = (
            "Most common tight landmark: none"
            if tight is None
            else f"Most common tight landmark: {tight['landmark']} ({tight['times']} {'time' if tight['times'] == 1 else 'times'})"
        )
        return "\n".join(
            [
                f"Profiles: {payload['profiles']} | Garments: {payload['garments']} "
                f"| Size rows: {payload['size_rows']} | Ease rules: {payload['ease_rules']}",
                f"Profile × garment pairs: {payload['profile_garment_pairs']} | Clean fit: "
                f"{payload['clean_fits']} ({payload['clean_fit_pct']:.1f}%) | No clean fit: "
                f"{payload['no_clean_fit']}",
                f"Best-covered garment: {best['garment_name']} — {best['clean_fits']} of "
                f"{best['profiles']} profiles get a clean fit",
                tight_line,
            ]
        )

    if command == "profiles":
        return "\n".join(
            f"{p['profile_id']} {p['profile_name']}: height={p['height_cm']:g} cm, "
            f"bust={p['bust_cm']:g}, waist={p['waist_cm']:g}, hips={p['hips_cm']:g}, "
            f"shoulder={p['shoulder_cm']:g}, arm={p['arm_cm']:g}, inseam={p['inseam_cm']:g}"
            for p in payload
        )

    if command == "ease":
        return "\n".join(
            f"{row['garment_type']}: "
            + ", ".join(
                f"{r['landmark']} {r['min_ease_cm']:g}–{r['max_ease_cm']:g} cm"
                for r in row["landmarks"]
            )
            for row in payload
        )

    if command == "size":
        profile = payload["profile"]
        lines = [
            f"{profile['profile_name']} ({profile['profile_id']}) — height "
            f"{profile['height_cm']:g} cm, bust {profile['bust_cm']:g}, waist "
            f"{profile['waist_cm']:g}, hips {profile['hips_cm']:g}",
        ]
        for g in payload["garments"]:
            line = (
                f"  {g['garment_name']} ({g['garment_type']}): size {g['recommended_size']} — "
                f"{g['status']}"
            )
            if g["status"] != "fits":
                line += f" (off by {g['total_violation_cm']:g} cm)"
            if g["runner_up"] is not None:
                line += f" | runner-up {g['runner_up']['size']}"
            lines.append(line)
        lines.append(f"Clean fits: {payload['clean_fits']} of {payload['garments_total']}")
        return "\n".join(lines)

    if command == "matrix":
        headers = ["Profile"] + [
            f"{g['garment_id']} ({g['garment_name']})" for g in payload["garments"]
        ] + ["Clean"]
        table_rows = [headers]
        for r in payload["rows"]:
            cells = []
            for f in r["fits"]:
                tag = "ok" if f["status"] == "fits" else f"off {f['total_violation_cm']:g}cm"
                cells.append(f"{f['recommended_size']} ({tag})")
            table_rows.append(
                [f"{r['profile_id']} {r['profile_name']}", *cells, f"{r['clean_fits']}/{r['garments_total']}"]
            )
        widths = [max(len(row[i]) for row in table_rows) for i in range(len(headers))]
        lines = ["  ".join(val.ljust(widths[i]) for i, val in enumerate(table_rows[0]))]
        lines.append("  ".join("-" * w for w in widths))
        for row in table_rows[1:]:
            lines.append("  ".join(val.ljust(widths[i]) for i, val in enumerate(row)).rstrip())
        return "\n".join(lines)

    if command == "fit":
        profile = payload["profile"]
        garment = payload["garment"]
        head = (
            f"{profile['profile_name']} ({profile['profile_id']}) × {garment['garment_name']} "
            f"({garment['garment_type']}) — recommended size {payload['recommended_size']}: "
            f"{payload['status']}"
        )
        if payload["status"] != "fits":
            head += f" (off by {payload['total_violation_cm']:g} cm in total)"
        lines = [head] + [_check_line(c) for c in payload["checks"]]
        if payload["alternatives"]:
            alt = ", ".join(
                f"{a['size']} ({a['status']}, off {a['total_violation_cm']:g} cm)"
                for a in payload["alternatives"]
            )
            lines.append(f"Other sizes: {alt}")
        return "\n".join(lines)

    if command == "anchors":
        profile = payload["profile"]
        lines = [f"{profile['profile_name']} ({profile['profile_id']}) — height {profile['height_cm']:g} cm"]
        for a in payload["anchors"]:
            lines.append(
                f"  {a['landmark']:<12} height from floor {a['height_from_floor_cm']:>5g} cm   "
                f"screen_y {a['screen_y']:.4f}"
            )
        return "\n".join(lines)

    raise ValueError(f"Unknown command: {command}")


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #
def _add_common_options(
    parser: argparse.ArgumentParser, default_dir: Path, *, top_level: bool
) -> None:
    """Add --profiles/--rules/--sizes/--json so they work before or after the subcommand."""
    hidden_default = argparse.SUPPRESS
    parser.add_argument(
        "--profiles",
        type=Path,
        default=default_dir / "data" / "body_profiles.csv" if top_level else hidden_default,
        help="Path to body_profiles.csv",
    )
    parser.add_argument(
        "--rules",
        type=Path,
        default=default_dir / "data" / "ease_rules.csv" if top_level else hidden_default,
        help="Path to ease_rules.csv",
    )
    parser.add_argument(
        "--sizes",
        type=Path,
        default=default_dir / "data" / "garment_sizes.csv" if top_level else hidden_default,
        help="Path to garment_sizes.csv",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        dest="as_json",
        default=False if top_level else hidden_default,
        help="Output machine-readable JSON",
    )


def default_data_dir(script_dir: Path, cwd: Path | None = None) -> Path:
    """Folder that holds the default data/ CSVs.

    Normally they sit next to the script. After `pip install .` the module lives in
    site-packages without the CSVs, so the current working directory is tried next.
    """
    if (script_dir / "data" / "ease_rules.csv").is_file():
        return script_dir
    here = cwd if cwd is not None else Path.cwd()
    if (here / "data" / "ease_rules.csv").is_file():
        return here
    return script_dir


def build_parser(default_dir: Path) -> argparse.ArgumentParser:
    parser = MapArgumentParser(
        prog="mirror_map.py",
        description="Recommend garment sizes and estimate body anchors from synthetic profiles.",
    )
    _add_common_options(parser, default_dir, top_level=True)

    common = argparse.ArgumentParser(add_help=False)
    _add_common_options(common, default_dir, top_level=False)

    subparsers = parser.add_subparsers(dest="command", required=True)
    subparsers.add_parser("summary", parents=[common], help="Totals, clean-fit rate, top garment")
    subparsers.add_parser("profiles", parents=[common], help="List the synthetic body profiles")
    subparsers.add_parser("ease", parents=[common], help="Ease rules by garment type")
    subparsers.add_parser("matrix", parents=[common], help="Profile × garment fit matrix")
    size_parser = subparsers.add_parser(
        "size", parents=[common], help="Recommended size per garment for one profile"
    )
    size_parser.add_argument("profile", help="Profile ID or name, e.g. BP_01 or Ava")
    fit_parser = subparsers.add_parser(
        "fit", parents=[common], help="Ease at every landmark for one profile and garment"
    )
    fit_parser.add_argument("profile", help="Profile ID or name")
    fit_parser.add_argument("garment", help="Garment ID or name, e.g. G01 or \"linen shirt\"")
    anchors_parser = subparsers.add_parser(
        "anchors", parents=[common], help="Landmark heights and screen_y for an overlay"
    )
    anchors_parser.add_argument("profile", help="Profile ID or name")
    return parser


def main(argv: list[str] | None = None) -> int:
    script_dir = Path(__file__).resolve().parent
    parser = build_parser(default_data_dir(script_dir))
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:  # --help (0) or usage error (1, set by MapArgumentParser)
        return exc.code if isinstance(exc.code, int) else EXIT_USAGE

    try:
        rules = load_rules(args.rules)
        sizes = load_sizes(args.sizes, rules)
        profiles = load_profiles(args.profiles)
        groups = _garment_groups(sizes)

        if args.command == "summary":
            payload: Any = build_summary(profiles, rules, sizes, groups)
        elif args.command == "profiles":
            payload = build_profiles(profiles)
        elif args.command == "ease":
            payload = build_ease(rules)
        elif args.command == "matrix":
            payload = build_matrix(profiles, rules, groups)
        elif args.command == "size":
            payload = build_size(profiles, rules, groups, args.profile)
        elif args.command == "fit":
            payload = build_fit(profiles, rules, groups, args.profile, args.garment)
        elif args.command == "anchors":
            payload = build_anchors(profiles, args.profile)
        else:
            return EXIT_USAGE
    except MapDataError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return EXIT_DATA_ERROR

    if args.as_json:
        print(json.dumps(payload, indent=2, ensure_ascii=False))
    else:
        print(render_text(args.command, payload))
    return EXIT_OK


if __name__ == "__main__":
    raise SystemExit(main())
