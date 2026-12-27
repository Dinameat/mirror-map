#!/usr/bin/env python3
"""Compare sizes, place landmarks and build a portable MirrorMap report.

Based on MirrorMap and MirrorOverlay by Dina Torabi (@Dinameat).
Integration 2026-12-27. SPDX-License-Identifier: GPL-3.0-or-later
"""
from __future__ import annotations

import json
import sys
from dataclasses import asdict, dataclass
from decimal import Decimal
from pathlib import Path
from typing import Any

import mirror_map as mm
import mirror_overlay as mo
from mirror_core import ANCHOR_FRACTIONS, default_root

ROOT = Path(__file__).resolve().parent
VERSION = "0.2.0"
GUIDES = {"bust": "bust", "waist": "waist", "hips": "hip", "shoulder": "shoulder",
          "sleeve": "wrist", "inseam": None}


@dataclass
class Catalog:
    profiles: list[mm.Profile]
    rules: dict[tuple[str, str], mm.EaseRule]
    groups: dict[str, list[mm.SizeRow]]
    frames: list[mo.Frame]


def load_catalog(directory: Path, profiles: Path | None = None) -> Catalog:
    rules = mm.load_rules(directory / "ease_rules.csv")
    sizes = mm.load_sizes(directory / "garment_sizes.csv", rules)
    people = mm.load_profiles(profiles if profiles is not None else directory / "body_profiles.csv")
    frames = mo.load_frames(directory / "frames.csv")
    return Catalog(people, rules, mm._garment_groups(sizes), frames)


def _number(value: Any) -> Any:
    return float(value) if isinstance(value, Decimal) else value


def _plain(obj: dict[str, Any]) -> dict[str, Any]:
    return {key: _number(value) for key, value in obj.items()}


def compare(profile: mm.Profile, rows: list[mm.SizeRow], rules: dict, selected: str | None = None) -> dict:
    """Rank the complete chart. Keep a manual choice separate from the best size."""
    ranked = mm._rank_sizes(profile, rows, rules)
    results = []
    for rank, fit in enumerate(ranked, start=1):
        checks = []
        for detail in fit["checks"]:
            # Signed change to the garment which reaches the nearest allowable boundary.
            change = detail["violation_cm"] * (-1 if detail["verdict"] == "loose" else 1)
            checks.append({**_plain(detail), "guide": GUIDES[detail["landmark"]],
                           "adjustment_cm": float(change) if change else 0})
        results.append({"rank": rank, "size": fit["size"], "status": fit["status"],
                        "total_violation_cm": float(fit["total_violation_cm"]),
                        "total_offset_cm": float(fit["total_offset_cm"]), "checks": checks})
    first = rows[0]
    best = results[0]["size"]
    chosen = best if selected is None else selected.strip()
    match = next((f for f in results if f["size"].lower() == chosen.lower()), None)
    if match is None:
        raise mm.MapDataError(f"Unknown size {chosen!r} for {first.garment_id}. "
                              f"Available sizes: {', '.join(r.size for r in rows)}")
    return {"garment_id": first.garment_id, "garment_name": first.garment_name,
            "garment_type": first.garment_type, "recommended_size": best,
            "selected_size": match["size"], "status": match["status"], "sizes": results}


def report(catalog: Catalog, profile: str, garments: list[str], frame: str,
           overrides: list[str] | None = None) -> dict:
    person = mm._find_profile(catalog.profiles, profile)
    rows_by_id = {}
    for key in garments:
        rows = mm._find_garment(catalog.groups, key)
        gid = rows[0].garment_id
        if gid in rows_by_id:
            raise mm.MapDataError(f"Duplicate selection {gid!r}")
        rows_by_id[gid] = rows
    if not rows_by_id:
        raise mm.MapDataError("Select at least one garment")
    chosen = {}
    for spec in overrides or []:
        key, sep, size = spec.partition("=")
        if not sep or not size.strip():
            raise mm.MapDataError("--size expects GARMENT=SIZE, for example G01=M")
        gid = mm._find_garment(rows_by_id, key)[0].garment_id
        if gid in chosen:
            raise mm.MapDataError(f"More than one size supplied for {gid}")
        chosen[gid] = size
    overlay_person = mo.Profile(person.profile_id, person.profile_name, person.height_cm,
                                person.shoulder_cm, person.arm_cm)
    placement = mo.build_anchors([overlay_person], catalog.frames, person.profile_id, frame)
    items = [compare(person, rows, catalog.rules, chosen.get(gid)) for gid, rows in rows_by_id.items()]
    return {"version": VERSION, "profile": _plain(asdict(person)), "garments": items,
            "all_selected_fit": all(item["status"] == "fits" for item in items),
            "placement": placement, "clipped_points": [p["point"] for p in placement["points"]
                                                       if not p["inside"]]}


def render_text(result: dict) -> str:
    name = result["profile"]["profile_name"]
    frame = result["placement"]["frame"]
    clipped = ", ".join(result["clipped_points"]) or "none"
    lines = [f"{name} | {frame['frame_name']} | clipped points: {clipped}"]
    for item in result["garments"]:
        lines.append(f"{item['garment_name']} | best {item['recommended_size']} | "
                     f"selected {item['selected_size']} ({item['status']})")
        for size in item["sizes"]:
            changes = ", ".join(f"{c['landmark']} {c['adjustment_cm']:+g} cm"
                                for c in size["checks"] if c["verdict"] != "ok")
            lines.append(f"  {size['rank']}. {size['size']} | {size['status']}"
                         + (f" | garment changes: {changes}" if changes else ""))
    lines.append("Each garment is checked independently. Changes show distance to the target range.")
    return "\n".join(lines)


def _cm(value: Decimal) -> float:
    # Browser calculations operate on integer hundredths of a centimetre.
    if value > 10000 or value != value.quantize(Decimal("0.01")):
        raise mm.MapDataError(f"HTML needs measurements up to 10000 cm with at most 2 decimal places: {value}")
    return float(value)


def studio_data(catalog: Catalog) -> dict:
    profiles = [{k: _cm(v) if isinstance(v, Decimal) else v for k, v in asdict(p).items()}
                for p in catalog.profiles]
    garments = []
    for rows in catalog.groups.values():
        first = rows[0]
        rules = {}
        for landmark in first.measurements:
            rule = catalog.rules[first.garment_type, landmark]
            rules[landmark] = [_cm(rule.min_ease_cm), _cm(rule.max_ease_cm)]
        sizes = [{"size": r.size, "measurements": {k: _cm(v) for k, v in r.measurements.items()}}
                 for r in rows]
        garments.append({"garment_id": first.garment_id, "garment_name": first.garment_name,
                         "garment_type": first.garment_type, "rules": rules, "sizes": sizes})
    return {"version": VERSION, "profiles": profiles, "garments": garments,
            "fields": mm.LANDMARK_BODY_FIELD, "guides": GUIDES,
            "fractions": {k: float(v) for k, v in ANCHOR_FRACTIONS}}


def build_html(catalog: Catalog, lang: str = "fa") -> str:
    """Inline trusted UI sources and a non-executable JSON data block."""
    if lang not in ("fa", "en"):
        raise mm.MapDataError("Language must be fa or en")
    ui = ROOT / "mirror_ui"
    html = (ui / "template.html").read_text(encoding="utf-8")
    for marker, path in [("STYLE", "style.css"), ("ENGINE", "engine.js"), ("ART", "figure.js"), ("UI", "studio.js")]:
        html = html.replace("{{" + marker + "}}", (ui / path).read_text(encoding="utf-8"))
    html = html.replace("{{LANG}}", lang).replace("{{DIR}}", "rtl" if lang == "fa" else "ltr")
    data = json.dumps(studio_data(catalog), ensure_ascii=True, allow_nan=False)
    return html.replace("{{CATALOG}}", data.replace("<", r"\u003c").replace(">", r"\u003e").replace("&", r"\u0026"))


def write_output(path: Path, content: str, suffix: str, force: bool) -> None:
    if path.suffix.lower() != suffix:
        raise mm.MapDataError(f"Output must end in {suffix}")
    try:
        with path.open("w" if force else "x", encoding="utf-8") as handle:
            handle.write(content)
    except FileExistsError as exc:
        raise mm.MapDataError(f"{path} exists. Pick a new filename or use --force") from exc


def main(argv: list[str] | None = None) -> int:
    parser = mm.MapArgumentParser(description=__doc__, prog="mirror-studio")
    parser.add_argument("--version", action="version", version=VERSION)
    sub = parser.add_subparsers(dest="command", required=True)
    rep = sub.add_parser("report", help="Compare one or more garments and project anchors")
    rep.add_argument("profile", help="Profile name or ID")
    rep.add_argument("garments", nargs="+", help="Garment names or IDs")
    rep.add_argument("--frame", help="Frame name or ID, default first row")
    rep.add_argument("--size", action="append", metavar="ID=SIZE", help="Select a size, repeat per garment")
    rep.add_argument("--json", action="store_true", help="Emit complete size checks and projected points")
    rep.add_argument("--svg", type=Path, help="Save a transparent guide overlay")
    html = sub.add_parser("studio", help="Create a self-contained offline HTML tool")
    html.add_argument("--out", type=Path, default=Path("MirrorMap.html"))
    html.add_argument("--lang", choices=["fa", "en"], default="fa")
    for cmd in (html, rep):
        cmd.add_argument("--data-dir", type=Path, default=default_root(ROOT, None, "ease_rules.csv") / "data")
        cmd.add_argument("--profiles", type=Path, help="Use this body profile CSV instead of the default")
        cmd.add_argument("--force", action="store_true", help="Replace an existing output file")
    try:
        args = parser.parse_args(argv)
        catalog = load_catalog(args.data_dir, args.profiles)
        if args.command == "studio":
            write_output(args.out, build_html(catalog, args.lang), ".html", args.force)
            print(f"Saved {args.out}. It contains the supplied profiles and garment measurements.")
        else:
            result = report(catalog, args.profile, args.garments, args.frame or catalog.frames[0].frame_id, args.size)
            if args.svg:
                write_output(args.svg, mo.build_svg(result["placement"], note="estimated landmarks"), ".svg", args.force)
            print(json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False)
                  if args.json else render_text(result))
    except SystemExit as exc:
        return int(exc.code or 0)
    except (mm.MapDataError, mo.MapDataError, OSError, ValueError, ArithmeticError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
