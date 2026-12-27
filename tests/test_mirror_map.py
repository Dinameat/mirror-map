# Author: Dina Torabi (https://github.com/Dinameat)
# Copyright (c) 2026 Dina Torabi. Licensed under GPL-3.0-or-later (see LICENSE).
import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
import mirror_map as mm

PROFILE_HEADER = "profile_id,profile_name,height_cm,shoulder_cm,bust_cm,waist_cm,hips_cm,inseam_cm,arm_cm"
RULE_HEADER = "garment_type,landmark,min_ease_cm,max_ease_cm"
SIZE_HEADER = (
    "garment_id,garment_name,garment_type,size,bust_cm,waist_cm,hips_cm,shoulder_cm,sleeve_cm,inseam_cm"
)


def _write(path: Path, header: str, rows: list[str], *, encoding: str = "utf-8") -> None:
    lines = ([header] if header else []) + rows
    path.write_text("\n".join(lines) + "\n", encoding=encoding)


def _size(
    gid: str,
    name: str,
    gtype: str,
    size: str,
    *,
    bust: str = "",
    waist: str = "",
    hips: str = "",
    shoulder: str = "",
    sleeve: str = "",
    inseam: str = "",
) -> str:
    return ",".join([gid, name, gtype, size, bust, waist, hips, shoulder, sleeve, inseam])


def _run(argv: list[str]) -> tuple[int, str, str]:
    stdout = io.StringIO()
    stderr = io.StringIO()
    with redirect_stdout(stdout), redirect_stderr(stderr):
        code = mm.main(argv)
    return code, stdout.getvalue(), stderr.getvalue()


class MirrorMapTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.profiles_path = self.dir / "body_profiles.csv"
        self.rules_path = self.dir / "ease_rules.csv"
        self.sizes_path = self.dir / "garment_sizes.csv"
        self._default_profiles()
        self._default_rules()
        self._default_sizes()

    def tearDown(self) -> None:
        self.tmp.cleanup()

    # ------------------------------------------------------------------ #
    # Fixtures and helpers
    # ------------------------------------------------------------------ #
    def _default_profiles(self) -> None:
        _write(
            self.profiles_path,
            PROFILE_HEADER,
            [
                "P1,Ann,170,38,90,72,98,78,58",
                "P2,Bea,160,36,84,68,92,74,55",
            ],
        )

    def _default_rules(self) -> None:
        _write(
            self.rules_path,
            RULE_HEADER,
            [
                "shirt,bust,10,18",
                "shirt,shoulder,1,3",
                "shirt,sleeve,1,4",
                "trousers,waist,0,3",
                "trousers,hips,4,8",
                "trousers,inseam,0,2",
            ],
        )

    def _default_sizes(self) -> None:
        _write(
            self.sizes_path,
            SIZE_HEADER,
            [
                _size("G1", "linen shirt", "shirt", "S", bust="100", shoulder="39.5", sleeve="59"),
                _size("G1", "linen shirt", "shirt", "M", bust="106", shoulder="41", sleeve="60"),
                _size("G1", "linen shirt", "shirt", "L", bust="112", shoulder="42.5", sleeve="61"),
                _size("G2", "wide trousers", "trousers", "S", waist="70", hips="96", inseam="78"),
                _size("G2", "wide trousers", "trousers", "M", waist="76", hips="100", inseam="80"),
            ],
        )

    def _args(self, *extra: str, profiles=None, rules=None, sizes=None) -> list[str]:
        return [
            "--profiles",
            str(profiles if profiles is not None else self.profiles_path),
            "--rules",
            str(rules if rules is not None else self.rules_path),
            "--sizes",
            str(sizes if sizes is not None else self.sizes_path),
            *extra,
        ]

    def _ok(self, *extra: str, **paths) -> tuple[str, dict]:
        """Run with the temporary fixture CSVs."""
        code, out, err = _run(self._args(*extra, **paths))
        self.assertEqual(code, 0, f"unexpected failure: stderr={err!r}")
        self.assertEqual(err, "")
        return out, json.loads(out) if "--json" in extra else {}

    def _ok_default(self, *extra: str) -> tuple[str, dict]:
        """Run with the shipped synthetic data next to the script."""
        code, out, err = _run(list(extra))
        self.assertEqual(code, 0, f"unexpected failure: stderr={err!r}")
        self.assertEqual(err, "")
        return out, json.loads(out) if "--json" in extra else {}

    def _assert_raw_error(self, argv: list[str], needle: str) -> None:
        code, out, err = _run(argv)
        self.assertEqual(code, 2, f"expected data error, got stdout={out!r} stderr={err!r}")
        self.assertEqual(out, "")
        self.assertTrue(err.startswith("Error: "), err)
        self.assertIn(needle, err)

    def _assert_data_error(self, argv_extra: tuple[str, ...], needle: str, **paths) -> None:
        code, out, err = _run(self._args(*argv_extra, **paths))
        self.assertEqual(code, 2, f"expected data error, got stdout={out!r} stderr={err!r}")
        self.assertEqual(out, "")
        self.assertTrue(err.startswith("Error: "), err)
        self.assertIn(needle, err)

    def _custom(
        self,
        *,
        profiles: list[str] | None = None,
        rules: list[str] | None = None,
        sizes: list[str] | None = None,
    ) -> None:
        if profiles is not None:
            _write(self.profiles_path, PROFILE_HEADER, profiles)
        if rules is not None:
            _write(self.rules_path, RULE_HEADER, rules)
        if sizes is not None:
            _write(self.sizes_path, SIZE_HEADER, sizes)

    # ------------------------------------------------------------------ #
    # Shipped synthetic dataset (default paths next to the script)
    # ------------------------------------------------------------------ #
    def test_shipped_summary_text(self) -> None:
        code, out, err = _run(["summary"])
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(
            out.splitlines(),
            [
                "Profiles: 4 | Garments: 4 | Size rows: 20 | Ease rules: 13",
                "Profile × garment pairs: 16 | Clean fit: 8 (50.0%) | No clean fit: 8",
                "Best-covered garment: utility jacket — 3 of 4 profiles get a clean fit",
                "Most common tight landmark: hips (1 time)",
            ],
        )

    def test_shipped_summary_json(self) -> None:
        _, data = self._ok_default("summary", "--json")
        self.assertEqual(data["profiles"], 4)
        self.assertEqual(data["garments"], 4)
        self.assertEqual(data["size_rows"], 20)
        self.assertEqual(data["ease_rules"], 13)
        self.assertEqual(data["profile_garment_pairs"], 16)
        self.assertEqual(data["clean_fits"], 8)
        self.assertEqual(data["no_clean_fit"], 8)
        self.assertEqual(data["clean_fit_pct"], 50.0)
        self.assertEqual(data["best_covered_garment"]["garment_id"], "G02")
        self.assertEqual(data["best_covered_garment"]["clean_fits"], 3)
        self.assertEqual(data["most_common_tight_landmark"], {"landmark": "hips", "times": 1})
        self.assertEqual(
            data["tight_landmarks"],
            {"bust": 0, "waist": 0, "hips": 1, "shoulder": 1, "sleeve": 1, "inseam": 0},
        )
        self.assertEqual(
            [(g["garment_id"], g["sizes"], g["clean_fits"]) for g in data["garment_breakdown"]],
            [("G01", 5, 2), ("G02", 5, 3), ("G03", 5, 3), ("G04", 5, 0)],
        )

    def test_shipped_profiles_text(self) -> None:
        code, out, err = _run(["profiles"])
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(
            out.splitlines(),
            [
                "BP_01 Ava: height=168 cm, bust=90, waist=72, hips=98, shoulder=39, arm=58, inseam=78",
                "BP_02 Mina: height=160 cm, bust=84, waist=68, hips=92, shoulder=36, arm=55, inseam=73",
                "BP_03 Sara: height=175 cm, bust=96, waist=80, hips=104, shoulder=42, arm=61, inseam=82",
                "BP_04 Nora: height=164 cm, bust=88, waist=76, hips=100, shoulder=38, arm=57, inseam=76",
            ],
        )

    def test_shipped_profiles_json(self) -> None:
        _, data = self._ok_default("profiles", "--json")
        self.assertEqual(len(data), 4)
        self.assertEqual(
            data[0],
            {
                "profile_id": "BP_01",
                "profile_name": "Ava",
                "height_cm": 168.0,
                "shoulder_cm": 39.0,
                "bust_cm": 90.0,
                "waist_cm": 72.0,
                "hips_cm": 98.0,
                "inseam_cm": 78.0,
                "arm_cm": 58.0,
            },
        )

    def test_shipped_ease_text(self) -> None:
        code, out, err = _run(["ease"])
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(
            out.splitlines(),
            [
                "dress: bust 2–6 cm, waist 0–4 cm, hips 2–6 cm, shoulder 0–2 cm",
                "jacket: bust 12–20 cm, shoulder 2–4 cm, sleeve 1–4 cm",
                "shirt: bust 10–18 cm, shoulder 1–3 cm, sleeve 1–4 cm",
                "trousers: waist 0–3 cm, hips 4–8 cm, inseam 0–2 cm",
            ],
        )

    def test_shipped_ease_json_order(self) -> None:
        _, data = self._ok_default("ease", "--json")
        self.assertEqual([row["garment_type"] for row in data], ["dress", "jacket", "shirt", "trousers"])
        shirt = data[2]
        self.assertEqual(
            shirt["landmarks"],
            [
                {"landmark": "bust", "min_ease_cm": 10.0, "max_ease_cm": 18.0},
                {"landmark": "shoulder", "min_ease_cm": 1.0, "max_ease_cm": 3.0},
                {"landmark": "sleeve", "min_ease_cm": 1.0, "max_ease_cm": 4.0},
            ],
        )

    def test_shipped_size_text_by_id(self) -> None:
        code, out, err = _run(["size", "BP_01"])
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(
            out.splitlines(),
            [
                "Ava (BP_01) — height 168 cm, bust 90, waist 72, hips 98",
                "  linen shirt (shirt): size S — fits | runner-up XS",
                "  utility jacket (jacket): size XS — fits | runner-up S",
                "  wrap dress (dress): size M — fits | runner-up S",
                "  wide-leg trousers (trousers): size L — no clean fit (off by 2 cm) | runner-up M",
                "Clean fits: 3 of 4",
            ],
        )

    def test_size_accepts_name_with_any_case_and_spaces(self) -> None:
        _, by_id = self._ok_default("size", "BP_01", "--json")
        _, by_name = self._ok_default("size", "  ava ", "--json")
        self.assertEqual(by_id, by_name)
        self.assertEqual(by_name["profile"]["profile_name"], "Ava")

    def test_size_json_fields(self) -> None:
        _, data = self._ok_default("size", "Ava", "--json")
        self.assertEqual(data["clean_fits"], 3)
        self.assertEqual(data["garments_total"], 4)
        self.assertEqual(
            [(g["garment_id"], g["recommended_size"], g["status"]) for g in data["garments"]],
            [("G01", "S", "fits"), ("G02", "XS", "fits"), ("G03", "M", "fits"), ("G04", "L", "no clean fit")],
        )
        trousers = data["garments"][3]
        self.assertEqual(trousers["total_violation_cm"], 2.0)
        self.assertEqual(
            trousers["runner_up"],
            {"size": "M", "status": "no clean fit", "total_violation_cm": 4.0, "total_offset_cm": 8.5},
        )

    def test_shipped_fit_clean_text(self) -> None:
        code, out, err = _run(["fit", "Ava", "linen shirt"])
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(
            out.splitlines(),
            [
                "Ava (BP_01) × linen shirt (shirt) — recommended size S: fits",
                "  bust      body     90  garment    106  ease    +16  allowed     10–18  ok",
                "  shoulder  body     39  garment   41.5  ease   +2.5  allowed       1–3  ok",
                "  sleeve    body     58  garment     60  ease     +2  allowed       1–4  ok",
                "Other sizes: XS (fits, off 0 cm), M (no clean fit, off 5 cm), L (no clean fit, off 12.5 cm), XL (no clean fit, off 21 cm)",
            ],
        )

    def test_shipped_fit_by_ids_matches_names(self) -> None:
        _, by_ids = self._ok_default("fit", "bp_01", "g01", "--json")
        _, by_names = self._ok_default("fit", "Ava", "LINEN SHIRT", "--json")
        self.assertEqual(by_ids, by_names)
        self.assertEqual(by_ids["recommended_size"], "S")
        self.assertEqual(by_ids["status"], "fits")
        self.assertEqual(by_ids["total_violation_cm"], 0.0)
        self.assertEqual(by_ids["total_offset_cm"], 3.0)
        self.assertEqual(
            [(c["landmark"], c["ease_cm"], c["verdict"]) for c in by_ids["checks"]],
            [("bust", 16.0, "ok"), ("shoulder", 2.5, "ok"), ("sleeve", 2.0, "ok")],
        )
        self.assertEqual(by_ids["checks"][1]["offset_cm"], 0.5)
        self.assertEqual(
            [(a["size"], a["status"], a["total_violation_cm"]) for a in by_ids["alternatives"]],
            [("XS", "fits", 0.0), ("M", "no clean fit", 5.0), ("L", "no clean fit", 12.5), ("XL", "no clean fit", 21.0)],
        )

    def test_shipped_fit_negative_ease_is_tight(self) -> None:
        code, out, err = _run(["fit", "Sara", "wrap dress"])
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(
            out.splitlines(),
            [
                "Sara (BP_03) × wrap dress (dress) — recommended size XL: no clean fit (off by 1 cm in total)",
                "  bust      body     96  garment    102  ease     +6  allowed       2–6  ok",
                "  waist     body     80  garment     84  ease     +4  allowed       0–4  ok",
                "  hips      body    104  garment    110  ease     +6  allowed       2–6  ok",
                "  shoulder  body     42  garment     41  ease     -1  allowed       0–2  tight (−1 cm)",
                "Other sizes: L (no clean fit, off 2 cm), M (no clean fit, off 15 cm), S (no clean fit, off 28 cm), XS (no clean fit, off 41 cm)",
            ],
        )

    def test_shipped_fit_loose_and_tight_on_same_size(self) -> None:
        _, data = self._ok_default("fit", "Mina", "wide-leg trousers", "--json")
        self.assertEqual(data["recommended_size"], "M")
        self.assertEqual(data["status"], "no clean fit")
        self.assertEqual(data["total_violation_cm"], 6.0)
        self.assertEqual(
            [(c["landmark"], c["ease_cm"], c["verdict"], c["violation_cm"]) for c in data["checks"]],
            [("waist", 4.0, "loose", 1.0), ("hips", 6.0, "ok", 0.0), ("inseam", 7.0, "loose", 5.0)],
        )
        # S and L both violate by 6 cm; S sits closer to the middle of the ranges and wins runner-up.
        self.assertEqual(
            [(a["size"], a["total_violation_cm"], a["total_offset_cm"]) for a in data["alternatives"]],
            [("S", 6.0, 10.5), ("XS", 13.0, 17.5), ("L", 13.0, 17.5), ("XL", 22.0, 26.5)],
        )

    def test_shipped_anchors_text(self) -> None:
        code, out, err = _run(["anchors", "BP_01"])
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(
            out.splitlines(),
            [
                "Ava (BP_01) — height 168 cm",
                "  top_of_head  height from floor   168 cm   screen_y 0.0000",
                "  shoulder     height from floor 137.4 cm   screen_y 0.1820",
                "  bust         height from floor   121 cm   screen_y 0.2800",
                "  waist        height from floor 104.2 cm   screen_y 0.3800",
                "  hip          height from floor    89 cm   screen_y 0.4700",
                "  knee         height from floor  47.9 cm   screen_y 0.7150",
                "  ankle        height from floor   6.6 cm   screen_y 0.9610",
                "  wrist        height from floor  79.4 cm   screen_y 0.5272",
            ],
        )

    def test_shipped_anchors_json(self) -> None:
        _, data = self._ok_default("anchors", "ava", "--json")
        self.assertEqual(
            data["profile"],
            {"profile_id": "BP_01", "profile_name": "Ava", "height_cm": 168.0, "arm_cm": 58.0},
        )
        self.assertIn("0.0 at the top of the head", data["coordinate_note"])
        anchors = {a["landmark"]: a for a in data["anchors"]}
        self.assertEqual(
            list(anchors),
            ["top_of_head", "shoulder", "bust", "waist", "hip", "knee", "ankle", "wrist"],
        )
        self.assertEqual(
            {k: anchors["shoulder"][k] for k in ("fraction_of_height", "height_from_floor_cm", "screen_y")},
            {"fraction_of_height": 0.818, "height_from_floor_cm": 137.4, "screen_y": 0.182},
        )
        self.assertEqual(anchors["top_of_head"]["screen_y"], 0.0)
        self.assertEqual(anchors["top_of_head"]["height_from_floor_cm"], 168.0)
        self.assertEqual(anchors["ankle"]["height_from_floor_cm"], 6.6)
        self.assertEqual(anchors["ankle"]["screen_y"], 0.961)
        self.assertEqual(anchors["knee"]["height_from_floor_cm"], 47.9)
        self.assertEqual(anchors["wrist"]["fraction_of_height"], None)
        self.assertEqual(anchors["wrist"]["height_from_floor_cm"], 79.4)
        self.assertEqual(anchors["wrist"]["screen_y"], 0.5272)

    # ------------------------------------------------------------------ #
    # Fixture-based behaviour
    # ------------------------------------------------------------------ #
    def test_fixture_summary_text(self) -> None:
        out, _ = self._ok("summary")
        self.assertEqual(
            out.splitlines(),
            [
                "Profiles: 2 | Garments: 2 | Size rows: 5 | Ease rules: 6",
                "Profile × garment pairs: 4 | Clean fit: 1 (25.0%) | No clean fit: 3",
                "Best-covered garment: linen shirt — 1 of 2 profiles get a clean fit",
                "Most common tight landmark: hips (1 time)",
            ],
        )

    def test_fixture_profiles_text(self) -> None:
        out, _ = self._ok("profiles")
        self.assertEqual(
            out.splitlines(),
            [
                "P1 Ann: height=170 cm, bust=90, waist=72, hips=98, shoulder=38, arm=58, inseam=78",
                "P2 Bea: height=160 cm, bust=84, waist=68, hips=92, shoulder=36, arm=55, inseam=74",
            ],
        )

    def test_fixture_ease_text_orders_landmarks_by_body(self) -> None:
        out, _ = self._ok("ease")
        self.assertEqual(
            out.splitlines(),
            [
                "shirt: bust 10–18 cm, shoulder 1–3 cm, sleeve 1–4 cm",
                "trousers: waist 0–3 cm, hips 4–8 cm, inseam 0–2 cm",
            ],
        )

    def test_fixture_size_text(self) -> None:
        out, _ = self._ok("size", "Ann")
        self.assertEqual(
            out.splitlines(),
            [
                "Ann (P1) — height 170 cm, bust 90, waist 72, hips 98",
                "  linen shirt (shirt): size M — fits | runner-up S",
                "  wide trousers (trousers): size M — no clean fit (off by 3 cm) | runner-up S",
                "Clean fits: 1 of 2",
            ],
        )
        out, _ = self._ok("size", "P2")
        self.assertEqual(
            out.splitlines(),
            [
                "Bea (P2) — height 160 cm, bust 84, waist 68, hips 92",
                "  linen shirt (shirt): size S — no clean fit (off by 0.5 cm) | runner-up M",
                "  wide trousers (trousers): size S — no clean fit (off by 2 cm) | runner-up M",
                "Clean fits: 0 of 2",
            ],
        )

    def test_fit_ease_exactly_at_bounds_is_ok(self) -> None:
        # S: bust ease 10 (= min), shoulder 1.5, sleeve 1 (= min) -> clean.
        # M: bust 16, shoulder 3 (= max), sleeve 2 -> clean and more central, so M wins.
        _, data = self._ok("fit", "Ann", "linen shirt", "--json")
        self.assertEqual(data["recommended_size"], "M")
        self.assertEqual(data["status"], "fits")
        self.assertEqual(
            [(c["ease_cm"], c["verdict"], c["violation_cm"]) for c in data["checks"]],
            [(16.0, "ok", 0.0), (3.0, "ok", 0.0), (2.0, "ok", 0.0)],
        )
        self.assertEqual(
            data["alternatives"],
            [
                {"size": "S", "status": "fits", "total_violation_cm": 0.0, "total_offset_cm": 6.0},
                {"size": "L", "status": "no clean fit", "total_violation_cm": 5.5, "total_offset_cm": 11.0},
            ],
        )

    def test_fit_loose_and_tight_details(self) -> None:
        out, _ = self._ok("fit", "Ann", "wide trousers")
        self.assertEqual(
            out.splitlines(),
            [
                "Ann (P1) × wide trousers (trousers) — recommended size M: no clean fit (off by 3 cm in total)",
                "  waist     body     72  garment     76  ease     +4  allowed       0–3  loose (+1 cm)",
                "  hips      body     98  garment    100  ease     +2  allowed       4–8  tight (−2 cm)",
                "  inseam    body     78  garment     80  ease     +2  allowed       0–2  ok",
                "Other sizes: S (no clean fit, off 8 cm)",
            ],
        )

    def test_fit_loose_only(self) -> None:
        out, _ = self._ok("fit", "Bea", "linen shirt")
        self.assertEqual(
            out.splitlines(),
            [
                "Bea (P2) × linen shirt (shirt) — recommended size S: no clean fit (off by 0.5 cm in total)",
                "  bust      body     84  garment    100  ease    +16  allowed     10–18  ok",
                "  shoulder  body     36  garment   39.5  ease   +3.5  allowed       1–3  loose (+0.5 cm)",
                "  sleeve    body     55  garment     59  ease     +4  allowed       1–4  ok",
                "Other sizes: M (no clean fit, off 7 cm), L (no clean fit, off 15.5 cm)",
            ],
        )

    def test_fit_json_offset_and_violation(self) -> None:
        _, data = self._ok("fit", "Ann", "wide trousers", "--json")
        self.assertEqual(
            data["garment"],
            {"garment_id": "G2", "garment_name": "wide trousers", "garment_type": "trousers"},
        )
        self.assertEqual(data["profile"], {"profile_id": "P1", "profile_name": "Ann", "height_cm": 170.0})
        self.assertEqual(data["total_violation_cm"], 3.0)
        self.assertEqual(data["total_offset_cm"], 7.5)
        self.assertEqual(
            data["checks"],
            [
                {"landmark": "waist", "body_cm": 72.0, "garment_cm": 76.0, "ease_cm": 4.0, "min_ease_cm": 0.0, "max_ease_cm": 3.0, "verdict": "loose", "violation_cm": 1.0, "offset_cm": 2.5},
                {"landmark": "hips", "body_cm": 98.0, "garment_cm": 100.0, "ease_cm": 2.0, "min_ease_cm": 4.0, "max_ease_cm": 8.0, "verdict": "tight", "violation_cm": 2.0, "offset_cm": 4.0},
                {"landmark": "inseam", "body_cm": 78.0, "garment_cm": 80.0, "ease_cm": 2.0, "min_ease_cm": 0.0, "max_ease_cm": 2.0, "verdict": "ok", "violation_cm": 0.0, "offset_cm": 1.0},
            ],
        )
        self.assertEqual(
            data["alternatives"],
            [{"size": "S", "status": "no clean fit", "total_violation_cm": 8.0, "total_offset_cm": 12.5}],
        )

    def test_anchors_fixture_text(self) -> None:
        out, _ = self._ok("anchors", "Ann")
        self.assertEqual(
            out.splitlines(),
            [
                "Ann (P1) — height 170 cm",
                "  top_of_head  height from floor   170 cm   screen_y 0.0000",
                "  shoulder     height from floor 139.1 cm   screen_y 0.1820",
                "  bust         height from floor 122.4 cm   screen_y 0.2800",
                "  waist        height from floor 105.4 cm   screen_y 0.3800",
                "  hip          height from floor  90.1 cm   screen_y 0.4700",
                "  knee         height from floor  48.5 cm   screen_y 0.7150",
                "  ankle        height from floor   6.6 cm   screen_y 0.9610",
                "  wrist        height from floor  81.1 cm   screen_y 0.5232",
            ],
        )

    def test_anchors_use_unrounded_shoulder_for_wrist(self) -> None:
        # 170 * 0.818 = 139.06 (not 139.1); wrist = 81.06 -> 81.1; screen_y = 1 - 81.06/170 = 0.5232.
        _, data = self._ok("anchors", "P1", "--json")
        wrist = data["anchors"][-1]
        self.assertEqual(wrist["height_from_floor_cm"], 81.1)
        self.assertEqual(wrist["screen_y"], 0.5232)

    def test_anchors_round_half_up(self) -> None:
        # 165 * 0.53 = 87.45 -> 87.5 (half up, not banker's rounding).
        self._custom(profiles=["P1,Ann,165,38,90,72,98,78,58"])
        _, data = self._ok("anchors", "P1", "--json")
        anchors = {a["landmark"]: a for a in data["anchors"]}
        self.assertEqual(anchors["hip"]["height_from_floor_cm"], 87.5)
        self.assertEqual(anchors["shoulder"]["height_from_floor_cm"], 135.0)
        self.assertEqual(anchors["knee"]["height_from_floor_cm"], 47.0)
        self.assertEqual(anchors["ankle"]["height_from_floor_cm"], 6.4)
        self.assertEqual(anchors["wrist"]["height_from_floor_cm"], 77.0)
        self.assertEqual(anchors["wrist"]["screen_y"], 0.5335)

    def test_large_measurements_do_not_crash(self) -> None:
        self._custom(
            profiles=["P1,Huge,1700000000000000000000000000000,38,90,72,98,78,58"],
            sizes=[_size("G1", "giant shirt", "shirt", "S", bust="1000000000000000000000000000000", shoulder="39.5", sleeve="59")],
        )
        code, out, err = _run(self._args("anchors", "P1", "--json"))
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(json.loads(out)["anchors"][1]["height_from_floor_cm"], 1.3906e30)
        code, out, err = _run(self._args("fit", "P1", "G1", "--json"))
        self.assertEqual((code, err), (0, ""))
        fit = json.loads(out)
        self.assertEqual((fit["recommended_size"], fit["status"]), ("S", "no clean fit"))
        self.assertEqual(fit["checks"][0]["ease_cm"], 1e30)

    def test_single_size_garment_has_no_runner_up(self) -> None:
        self._custom(sizes=[_size("G1", "only shirt", "shirt", "M", bust="106", shoulder="41", sleeve="60")])
        out, _ = self._ok("size", "Ann")
        self.assertEqual(
            out.splitlines(),
            [
                "Ann (P1) — height 170 cm, bust 90, waist 72, hips 98",
                "  only shirt (shirt): size M — fits",
                "Clean fits: 1 of 1",
            ],
        )
        out, _ = self._ok("fit", "Ann", "only shirt")
        self.assertEqual(len(out.splitlines()), 4)
        self.assertNotIn("Other sizes", out)
        data = self._ok("fit", "Ann", "only shirt", "--json")[1]
        self.assertEqual(data["alternatives"], [])
        data = self._ok("size", "Ann", "--json")[1]
        self.assertIsNone(data["garments"][0]["runner_up"])

    def test_summary_with_no_clean_fit_anywhere(self) -> None:
        self._custom(
            rules=["shirt,bust,10,18"],
            sizes=[_size("G1", "roomy shirt", "shirt", "M", bust="130")],
        )
        out, _ = self._ok("summary")
        self.assertEqual(
            out.splitlines(),
            [
                "Profiles: 2 | Garments: 1 | Size rows: 1 | Ease rules: 1",
                "Profile × garment pairs: 2 | Clean fit: 0 (0.0%) | No clean fit: 2",
                "Best-covered garment: roomy shirt — 0 of 2 profiles get a clean fit",
                "Most common tight landmark: none",
            ],
        )
        data = self._ok("summary", "--json")[1]
        self.assertEqual(data["clean_fits"], 0)
        self.assertEqual(data["no_clean_fit"], 2)
        self.assertEqual(data["clean_fit_pct"], 0.0)
        self.assertIsNone(data["most_common_tight_landmark"])
        self.assertEqual(data["tight_landmarks"]["bust"], 0)

    def test_summary_most_common_tight_landmark_tie_and_plural(self) -> None:
        # bust (ease 2) and shoulder (ease -2) are both tight for both profiles:
        # two tight landmarks each, tie broken by body order (bust before shoulder).
        self._custom(
            rules=["shirt,bust,10,18", "shirt,shoulder,1,3"],
            sizes=[_size("G1", "small shirt", "shirt", "S", bust="92", shoulder="40")],
            profiles=["P1,Ann,170,42,90,72,98,78,58", "P2,Bea,160,42,90,72,98,78,58"],
        )
        data = self._ok("summary", "--json")[1]
        self.assertEqual(data["most_common_tight_landmark"], {"landmark": "bust", "times": 2})
        out, _ = self._ok("summary")
        self.assertEqual(out.splitlines()[-1], "Most common tight landmark: bust (2 times)")

    def test_summary_best_garment_tie_breaks_by_id(self) -> None:
        self._custom(
            sizes=[
                _size("G1", "first shirt", "shirt", "M", bust="106", shoulder="41", sleeve="60"),
                _size("G2", "second shirt", "shirt", "M", bust="106", shoulder="41", sleeve="60"),
            ]
        )
        data = self._ok("summary", "--json")[1]
        self.assertEqual(data["best_covered_garment"]["garment_id"], "G1")
        self.assertEqual(data["best_covered_garment"]["clean_fits"], 1)

    # ------------------------------------------------------------------ #
    # Ranking rules
    # ------------------------------------------------------------------ #
    def test_central_ease_beats_file_order(self) -> None:
        self._custom(
            rules=["shirt,bust,10,20"],
            sizes=[
                _size("G1", "shirt", "shirt", "S", bust="100"),
                _size("G1", "shirt", "shirt", "M", bust="106"),
            ],
        )
        data = self._ok("fit", "Ann", "G1", "--json")[1]
        self.assertEqual(data["recommended_size"], "M")
        self.assertEqual(data["status"], "fits")
        self.assertEqual(data["total_offset_cm"], 1.0)
        self.assertEqual(
            data["alternatives"],
            [{"size": "S", "status": "fits", "total_violation_cm": 0.0, "total_offset_cm": 5.0}],
        )

    def test_smaller_central_size_still_wins(self) -> None:
        self._custom(
            rules=["shirt,bust,10,20"],
            sizes=[
                _size("G1", "shirt", "shirt", "S", bust="106"),
                _size("G1", "shirt", "shirt", "M", bust="110"),
            ],
        )
        data = self._ok("fit", "Ann", "G1", "--json")[1]
        self.assertEqual(data["recommended_size"], "S")
        self.assertEqual(data["alternatives"][0]["total_offset_cm"], 5.0)

    def test_file_order_breaks_exact_tie(self) -> None:
        self._custom(
            rules=["shirt,bust,10,20"],
            sizes=[
                _size("G1", "shirt", "shirt", "S", bust="105"),
                _size("G1", "shirt", "shirt", "M", bust="105"),
            ],
        )
        data = self._ok("fit", "Ann", "G1", "--json")[1]
        self.assertEqual(data["recommended_size"], "S")
        self.assertEqual(data["total_offset_cm"], 0.0)
        self.assertEqual(data["alternatives"][0]["total_violation_cm"], 0.0)
        self.assertEqual(data["alternatives"][0]["total_offset_cm"], 0.0)

    def test_less_total_violation_beats_smaller_offset(self) -> None:
        # S: bust clean but far from centre (offset 4), shoulder tight by 0.5 (offset 1.5) -> violation 0.5, offset 5.5.
        # M: bust clean at centre (offset 0), shoulder loose by 1 (offset 2) -> violation 1.0, offset 2.0.
        self._custom(
            rules=["shirt,bust,10,18", "shirt,shoulder,1,3"],
            sizes=[
                _size("G1", "shirt", "shirt", "S", bust="108", shoulder="38.5"),
                _size("G1", "shirt", "shirt", "M", bust="104", shoulder="42"),
            ],
        )
        data = self._ok("fit", "Ann", "G1", "--json")[1]
        self.assertEqual(data["recommended_size"], "S")
        self.assertEqual(data["status"], "no clean fit")
        self.assertEqual(data["total_violation_cm"], 0.5)
        self.assertEqual(data["total_offset_cm"], 5.5)
        self.assertEqual(
            data["alternatives"],
            [{"size": "M", "status": "no clean fit", "total_violation_cm": 1.0, "total_offset_cm": 2.0}],
        )

    def test_waist_only_garment_uses_only_its_rule(self) -> None:
        self._custom(
            rules=["trousers,waist,0,3"],
            profiles=["P1,Ann,170,38,90,60,98,78,58"],
            sizes=[
                _size("G1", "skirt", "trousers", "XS", waist="58"),
                _size("G1", "skirt", "trousers", "S", waist="64"),
                _size("G1", "skirt", "trousers", "M", waist="61"),
                _size("G1", "skirt", "trousers", "L", waist="70"),
            ],
        )
        data = self._ok("fit", "Ann", "skirt", "--json")[1]
        # XS: ease -2 (tight 2), S: ease 4 (loose 1), M: ease 1 (ok), L: ease 10 (loose 7) -> M fits.
        self.assertEqual(data["recommended_size"], "M")
        self.assertEqual(data["status"], "fits")
        self.assertEqual([c["landmark"] for c in data["checks"]], ["waist"])
        self.assertEqual(
            [(a["size"], a["status"], a["total_violation_cm"]) for a in data["alternatives"]],
            [("S", "no clean fit", 1.0), ("XS", "no clean fit", 2.0), ("L", "no clean fit", 7.0)],
        )

    def test_no_clean_fit_when_every_size_is_out(self) -> None:
        self._custom(
            rules=["trousers,waist,0,3"],
            profiles=["P1,Ann,170,38,90,60,98,78,58"],
            sizes=[
                _size("G1", "skirt", "trousers", "XS", waist="55"),
                _size("G1", "skirt", "trousers", "S", waist="64"),
                _size("G1", "skirt", "trousers", "M", waist="66"),
            ],
        )
        # XS: ease -5 tight 5; S: ease 4 loose 1; M: ease 6 loose 3 -> S is closest, still no clean fit.
        data = self._ok("fit", "Ann", "skirt", "--json")[1]
        self.assertEqual(data["recommended_size"], "S")
        self.assertEqual(data["status"], "no clean fit")
        self.assertEqual(data["total_violation_cm"], 1.0)
        self.assertEqual(data["checks"][0]["verdict"], "loose")
        self.assertEqual(
            [(a["size"], a["total_violation_cm"]) for a in data["alternatives"]],
            [("M", 3.0), ("XS", 5.0)],
        )

    def test_decimal_boundaries_are_exact(self) -> None:
        # In binary floats 90.1 - 90 = 0.09999999999999432 (< 0.1) and 90.4 - 90.3 = 0.10000000000000853 (> 0.1).
        self._custom(
            profiles=["P1,Ann,170,38,90,72,98,78,58", "P2,Bea,160,36,90.3,72,98,78,58"],
            rules=["shirt,bust,0.1,0.3"],
            sizes=[
                _size("G1", "low edge", "shirt", "S", bust="90.1"),
                _size("G2", "high edge", "shirt", "S", bust="90.3"),
                _size("G3", "too big", "shirt", "S", bust="90.4"),
            ],
        )
        ann_low = self._ok("fit", "Ann", "G1", "--json")[1]
        self.assertEqual(
            (ann_low["status"], ann_low["checks"][0]["ease_cm"], ann_low["checks"][0]["verdict"]),
            ("fits", 0.1, "ok"),
        )
        ann_high = self._ok("fit", "Ann", "G2", "--json")[1]
        self.assertEqual(
            (ann_high["status"], ann_high["checks"][0]["ease_cm"], ann_high["checks"][0]["verdict"]),
            ("fits", 0.3, "ok"),
        )
        ann_big = self._ok("fit", "Ann", "G3", "--json")[1]
        self.assertEqual(
            (ann_big["status"], ann_big["checks"][0]["ease_cm"], ann_big["checks"][0]["verdict"], ann_big["checks"][0]["violation_cm"]),
            ("no clean fit", 0.4, "loose", 0.1),
        )
        bea_low = self._ok("fit", "Bea", "G1", "--json")[1]
        self.assertEqual(
            (bea_low["status"], bea_low["checks"][0]["verdict"], bea_low["checks"][0]["violation_cm"]),
            ("no clean fit", "tight", 0.3),
        )
        bea_high = self._ok("fit", "Bea", "G3", "--json")[1]
        self.assertEqual(
            (bea_high["status"], bea_high["checks"][0]["ease_cm"], bea_high["checks"][0]["verdict"]),
            ("fits", 0.1, "ok"),
        )

    def test_zero_ease_rule_allows_exact_fit(self) -> None:
        self._custom(
            rules=["trousers,waist,0,0"],
            profiles=["P1,Ann,170,38,90,60,98,78,58"],
            sizes=[_size("G1", "exact waist", "trousers", "M", waist="60")],
        )
        data = self._ok("fit", "Ann", "G1", "--json")[1]
        self.assertEqual(
            (data["status"], data["checks"][0]["ease_cm"], data["checks"][0]["verdict"]),
            ("fits", 0.0, "ok"),
        )

    # ------------------------------------------------------------------ #
    # Lookups, flags and usage errors
    # ------------------------------------------------------------------ #
    def test_unknown_profile_is_data_error(self) -> None:
        self._assert_raw_error(
            ["size", "nobody"],
            "Unknown profile: 'nobody' (available: BP_01 (Ava), BP_02 (Mina), BP_03 (Sara), BP_04 (Nora))",
        )
        self._assert_raw_error(["fit", "nobody", "G01"], "Unknown profile: 'nobody'")
        self._assert_raw_error(["anchors", "nobody"], "Unknown profile: 'nobody'")

    def test_unknown_garment_is_data_error(self) -> None:
        self._assert_raw_error(
            ["fit", "Ava", "trousers"],
            "Unknown garment: 'trousers' (available: G01 (linen shirt), G02 (utility jacket), G03 (wrap dress), G04 (wide-leg trousers))",
        )
        self._assert_raw_error(["fit", "Ava", "G99"], "Unknown garment: 'G99'")

    def test_ambiguous_profile_name_is_data_error(self) -> None:
        self._custom(profiles=["P1,Ava,170,38,90,72,98,78,58", "P2,Ava,160,36,84,68,92,74,55"])
        self._assert_data_error(("size", "Ava"), "Profile name 'Ava' is ambiguous (matches P1, P2); use a profile ID")
        out, _ = self._ok("size", "P2")
        self.assertIn("Ava (P2)", out)

    def test_ambiguous_garment_name_is_data_error(self) -> None:
        self._custom(
            sizes=[
                _size("G1", "tee", "shirt", "M", bust="106", shoulder="41", sleeve="60"),
                _size("G2", "tee", "shirt", "M", bust="106", shoulder="41", sleeve="60"),
            ]
        )
        self._assert_data_error(("fit", "Ann", "tee"), "Garment name 'tee' is ambiguous (matches G1, G2); use a garment ID")

    def test_profile_id_wins_over_another_profiles_name(self) -> None:
        self._custom(profiles=["P1,P2,170,38,90,72,98,78,58", "P2,Bea,160,36,84,68,92,74,55"])
        _, data = self._ok("anchors", "P2", "--json")
        self.assertEqual(data["profile"]["profile_id"], "P2")
        self.assertEqual(data["profile"]["profile_name"], "Bea")

    def test_usage_errors_exit_1(self) -> None:
        for argv in (
            [],
            ["bogus"],
            ["size"],
            ["fit", "Ava"],
            ["fit"],
            ["anchors"],
            ["summary", "--nope"],
            ["summary", "--json", "extra"],
        ):
            with self.subTest(argv=argv):
                code, out, err = _run(argv)
                self.assertEqual(code, 1, f"stdout={out!r} stderr={err!r}")
                self.assertEqual(out, "")
                self.assertIn("usage:", err)

    def test_help_exits_0(self) -> None:
        for argv in (["--help"], ["fit", "--help"]):
            with self.subTest(argv=argv):
                code, out, err = _run(argv)
                self.assertEqual(code, 0)
                self.assertEqual(err, "")
                self.assertIn("usage: mirror_map.py", out)

    def test_json_flag_before_or_after_subcommand(self) -> None:
        before = self._ok("--json", "size", "Ann")
        after = self._ok("size", "Ann", "--json")
        self.assertEqual(before[1], after[1])
        self.assertEqual(before[1]["profile"]["profile_id"], "P1")

    def test_text_output_with_flags_after_subcommand(self) -> None:
        code, out, err = _run(
            [
                "fit",
                "Ann",
                "linen shirt",
                "--profiles",
                str(self.profiles_path),
                "--rules",
                str(self.rules_path),
                "--sizes",
                str(self.sizes_path),
            ]
        )
        self.assertEqual((code, err), (0, ""))
        self.assertTrue(out.startswith("Ann (P1) × linen shirt (shirt) — recommended size M: fits"))
        self.assertFalse(out.lstrip().startswith("{"))

    def test_default_paths_are_next_to_the_script_not_cwd(self) -> None:
        previous = os.getcwd()
        try:
            os.chdir(self.dir)
            code, out, err = _run(["summary"])
        finally:
            os.chdir(previous)
        self.assertEqual((code, err), (0, ""))
        self.assertIn("Profiles: 4 | Garments: 4", out)

    def test_bom_extra_columns_and_whitespace_are_tolerated(self) -> None:
        _write(
            self.profiles_path,
            PROFILE_HEADER + ",note",
            [" P1 , Ann ,170,38,90,72,98,78,58,synthetic"],
            encoding="utf-8-sig",
        )
        _write(
            self.rules_path,
            RULE_HEADER + ",source",
            [" Shirt , Bust , 10 , 18 , made up", "shirt,shoulder,1,3,x", "shirt,sleeve,1,4,x"],
            encoding="utf-8-sig",
        )
        _write(
            self.sizes_path,
            SIZE_HEADER + ",comment",
            [" G1 , linen shirt , SHIRT , S , 100 , , , 39.5 , 59 , , ok"],
            encoding="utf-8-sig",
        )
        out, _ = self._ok("profiles")
        self.assertEqual(out.splitlines(), ["P1 Ann: height=170 cm, bust=90, waist=72, hips=98, shoulder=38, arm=58, inseam=78"])
        data = self._ok("fit", "p1", "g1", "--json")[1]
        self.assertEqual((data["recommended_size"], data["status"]), ("S", "fits"))
        ease = self._ok("ease", "--json")[1]
        self.assertEqual(
            ease,
            [
                {
                    "garment_type": "shirt",
                    "landmarks": [
                        {"landmark": "bust", "min_ease_cm": 10.0, "max_ease_cm": 18.0},
                        {"landmark": "shoulder", "min_ease_cm": 1.0, "max_ease_cm": 3.0},
                        {"landmark": "sleeve", "min_ease_cm": 1.0, "max_ease_cm": 4.0},
                    ],
                }
            ],
        )

    def test_json_error_keeps_exit_2_and_empty_stdout(self) -> None:
        code, out, err = _run(["--json", "fit", "Ava", "nope"])
        self.assertEqual(code, 2)
        self.assertEqual(out, "")
        self.assertIn("Unknown garment", err)

    # ------------------------------------------------------------------ #
    # Validation: files
    # ------------------------------------------------------------------ #
    def test_missing_files(self) -> None:
        missing = self.dir / "missing.csv"
        self._assert_data_error(("summary",), "Missing body profiles file", profiles=missing)
        self._assert_data_error(("summary",), "Missing ease rules file", rules=missing)
        self._assert_data_error(("summary",), "Missing garment sizes file", sizes=missing)

    def test_directory_instead_of_file(self) -> None:
        self._assert_data_error(("summary",), "cannot open file", profiles=self.dir)
        self._assert_data_error(("summary",), "cannot open file", rules=self.dir)
        self._assert_data_error(("summary",), "cannot open file", sizes=self.dir)

    def test_invalid_utf8(self) -> None:
        restore = {
            "profiles": self._default_profiles,
            "rules": self._default_rules,
            "sizes": self._default_sizes,
        }
        targets = {"profiles": self.profiles_path, "rules": self.rules_path, "sizes": self.sizes_path}
        for name, target in targets.items():
            with self.subTest(name=name):
                target.write_bytes(b"id,name\n\xff\xfe,1\n")
                self._assert_data_error(("summary",), f"{target}: file is not valid UTF-8")
                restore[name]()
        out, _ = self._ok("summary")
        self.assertIn("Profiles: 2", out)

    def test_missing_header_and_missing_columns(self) -> None:
        _write(self.profiles_path, "", [])
        self._assert_data_error(("summary",), "missing CSV header")
        _write(self.profiles_path, "profile_id,profile_name", ["P1,Ann"])
        self._assert_data_error(
            ("summary",),
            "missing required columns: height_cm, shoulder_cm, bust_cm, waist_cm, hips_cm, inseam_cm, arm_cm",
        )

    def test_rules_missing_column_and_no_rows(self) -> None:
        _write(self.rules_path, "garment_type,landmark,min_ease_cm", ["shirt,bust,10"])
        self._assert_data_error(("summary",), "missing required columns: max_ease_cm")
        _write(self.rules_path, RULE_HEADER, [])
        self._assert_data_error(("summary",), "no ease rules found")

    def test_sizes_missing_column_and_no_rows(self) -> None:
        _write(self.sizes_path, "garment_id,garment_name,garment_type,size,bust_cm", ["G1,shirt,shirt,S,100"])
        self._assert_data_error(("summary",), "missing required columns: waist_cm, hips_cm, shoulder_cm, sleeve_cm, inseam_cm")
        _write(self.sizes_path, SIZE_HEADER, [])
        self._assert_data_error(("summary",), "no garment sizes found")

    # ------------------------------------------------------------------ #
    # Validation: body profiles
    # ------------------------------------------------------------------ #
    def test_profile_validation_errors(self) -> None:
        cases = {
            "empty id": (",Ann,170,38,90,72,98,78,58", "empty profile_id"),
            "empty name": ("P1,,170,38,90,72,98,78,58", "empty profile_name for P1"),
            "short row": ("P1,Ann,170,38,90,72,98,78", "malformed row (expected 9 columns"),
            "long row": ("P1,Ann,170,38,90,72,98,78,58,extra", "malformed row (expected 9 columns"),
            "text height": ("P1,Ann,abc,38,90,72,98,78,58", "invalid height_cm 'abc'"),
            "nan bust": ("P1,Ann,170,38,nan,72,98,78,58", "invalid bust_cm 'nan'"),
            "inf arm": ("P1,Ann,170,38,90,72,98,78,inf", "invalid arm_cm 'inf'"),
            "underscore": ("P1,Ann,170,38,90,72,98,78,5_8", "invalid arm_cm '5_8'"),
            "zero waist": ("P1,Ann,170,38,90,0,98,78,58", "waist_cm must be positive, got '0'"),
            "negative hips": ("P1,Ann,170,38,90,72,-98,78,58", "hips_cm must be positive, got '-98'"),
            "blank shoulder": ("P1,Ann,170,,90,72,98,78,58", "invalid shoulder_cm ''"),
        }
        for label, (row, needle) in cases.items():
            with self.subTest(label=label):
                self._custom(profiles=[row])
                self._assert_data_error(("profiles",), needle)

    def test_duplicate_profile_id(self) -> None:
        self._custom(profiles=["P1,Ann,170,38,90,72,98,78,58", "P1,Bea,160,36,84,68,92,74,55"])
        self._assert_data_error(("profiles",), "duplicate profile_id 'P1'")

    def test_profile_ids_differing_only_in_case_are_rejected(self) -> None:
        # Profile IDs are matched without regard to letter case, so two IDs that differ
        # only in case would make a lookup silently pick one of them.
        self._custom(profiles=["P1,Ann,170,38,90,72,98,78,58", "p1,Bea,160,36,84,68,92,74,55"])
        self._assert_data_error(("size", "P1"), "profile_id 'p1' differs only in letter case from 'P1'")
        self._assert_data_error(("size", "Bea"), "differs only in letter case")

    def test_profiles_file_with_only_blank_lines(self) -> None:
        _write(self.profiles_path, PROFILE_HEADER, [""])
        self._assert_data_error(("profiles",), "no body profiles found")

    # ------------------------------------------------------------------ #
    # Validation: ease rules
    # ------------------------------------------------------------------ #
    def test_rule_validation_errors(self) -> None:
        cases = {
            "duplicate": (["shirt,bust,10,18", "shirt,bust,1,2"], "duplicate ease rule for shirt/bust"),
            "unknown landmark": (["shirt,neck,1,2"], "unknown landmark 'neck' (must be one of bust, waist, hips, shoulder, sleeve, inseam)"),
            "min above max": (["shirt,bust,18,10"], "min_ease_cm 18 is greater than max_ease_cm 10 for shirt/bust"),
            "negative min": (["shirt,bust,-1,10"], "min_ease_cm must be zero or more, got '-1'"),
            "negative max": (["shirt,bust,0,-1"], "max_ease_cm must be zero or more, got '-1'"),
            "text limit": (["shirt,bust,abc,10"], "invalid min_ease_cm 'abc'"),
            "nan limit": (["shirt,bust,nan,10"], "invalid min_ease_cm 'nan'"),
            "blank limit": (["shirt,bust,,10"], "invalid min_ease_cm ''"),
            "short row": (["shirt,bust,10"], "malformed row (expected 4 columns: garment_type, landmark, min_ease_cm, max_ease_cm)"),
            "empty type": ([",bust,1,2"], "empty garment_type"),
        }
        for label, (rows, needle) in cases.items():
            with self.subTest(label=label):
                self._custom(rules=rows)
                self._assert_data_error(("summary",), needle)

    def test_rule_with_zero_width_range_is_allowed(self) -> None:
        self._custom(rules=["shirt,bust,5,5"], sizes=[_size("G1", "tee", "shirt", "S", bust="95")])
        data = self._ok("fit", "Ann", "G1", "--json")[1]
        self.assertEqual((data["status"], data["checks"][0]["ease_cm"]), ("fits", 5.0))

    # ------------------------------------------------------------------ #
    # Validation: garment sizes
    # ------------------------------------------------------------------ #
    def test_size_validation_errors(self) -> None:
        cases = {
            "unknown type": (["G1,hat,hat,M,10,,,,,"], "garment 'G1' (hat): garment_type 'hat' has no ease rules"),
            "no measurements": (["G1,ghost,shirt,M,,,,,,"], "garment 'G1' (ghost): no measurements on any size"),
            "different sets": (
                [
                    _size("G1", "shirt", "shirt", "S", bust="100", shoulder="40"),
                    _size("G1", "shirt", "shirt", "M", bust="106", shoulder="41", sleeve="60"),
                ],
                "garment 'G1': size 'M' measures a different set of landmarks than size 'S'",
            ),
            "no rule for landmark": (
                [_size("G1", "shirt", "shirt", "S", bust="100", hips="90", shoulder="40", sleeve="59")],
                "garment 'G1' (shirt): no ease rule for shirt/hips",
            ),
            "name mismatch": (
                [
                    _size("G1", "shirt", "shirt", "S", bust="100", shoulder="40", sleeve="59"),
                    _size("G1", "shirt!", "shirt", "M", bust="106", shoulder="41", sleeve="60"),
                ],
                "garment 'G1': size 'M' has garment_name 'shirt!', expected 'shirt'",
            ),
            "type mismatch": (
                [
                    _size("G1", "shirt", "shirt", "S", bust="100", shoulder="40", sleeve="59"),
                    _size("G1", "shirt", "jacket", "M", bust="106", shoulder="41", sleeve="60"),
                ],
                "garment 'G1': size 'M' has garment_type 'jacket', expected 'shirt'",
            ),
            "duplicate size": (
                [
                    _size("G1", "shirt", "shirt", "S", bust="100", shoulder="40", sleeve="59"),
                    _size("G1", "shirt", "shirt", "S", bust="106", shoulder="41", sleeve="60"),
                ],
                "duplicate size 'S' for garment 'G1'",
            ),
            "negative measure": ([_size("G1", "shirt", "shirt", "S", bust="-100", shoulder="40", sleeve="59")], "bust_cm must be positive, got '-100'"),
            "zero measure": ([_size("G1", "shirt", "shirt", "S", bust="0", shoulder="40", sleeve="59")], "bust_cm must be positive, got '0'"),
            "text measure": ([_size("G1", "shirt", "shirt", "S", bust="abc", shoulder="40", sleeve="59")], "invalid bust_cm 'abc'"),
            "nan measure": ([_size("G1", "shirt", "shirt", "S", bust="nan", shoulder="40", sleeve="59")], "invalid bust_cm 'nan'"),
            "empty size": ([_size("G1", "shirt", "shirt", "", bust="100", shoulder="40", sleeve="59")], "empty size for G1"),
            "empty id": ([_size("", "shirt", "shirt", "S", bust="100", shoulder="40", sleeve="59")], "empty garment_id"),
            "empty name": ([_size("G1", "", "shirt", "S", bust="100", shoulder="40", sleeve="59")], "empty garment_name for G1"),
            "empty type": ([_size("G1", "shirt", "", "S", bust="100", shoulder="40", sleeve="59")], "empty garment_type for G1"),
            "short row": (["G1,shirt,shirt,S,100,,,40,59"], "malformed row (expected 10 columns"),
            "long row": (["G1,shirt,shirt,S,100,,,40,59,,extra"], "malformed row (expected 10 columns"),
        }
        for label, (rows, needle) in cases.items():
            with self.subTest(label=label):
                self._custom(sizes=rows)
                self._assert_data_error(("summary",), needle)

    def test_garment_ids_differing_only_in_case_are_rejected(self) -> None:
        self._custom(
            sizes=[
                _size("G1", "shirt one", "shirt", "S", bust="100", shoulder="39.5", sleeve="59"),
                _size("g1", "shirt two", "shirt", "S", bust="106", shoulder="41", sleeve="60"),
            ]
        )
        self._assert_data_error(("matrix",), "garment_id 'g1' differs only in letter case from 'G1'")

    def test_same_size_name_allowed_on_different_garments(self) -> None:
        self._custom(
            sizes=[
                _size("G1", "shirt one", "shirt", "S", bust="100", shoulder="39.5", sleeve="59"),
                _size("G2", "shirt two", "shirt", "S", bust="106", shoulder="41", sleeve="60"),
            ]
        )
        data = self._ok("size", "Ann", "--json")[1]
        self.assertEqual(
            [(g["garment_id"], g["recommended_size"], g["status"]) for g in data["garments"]],
            [("G1", "S", "fits"), ("G2", "S", "fits")],
        )

    def test_default_data_dir_falls_back_to_working_directory(self) -> None:
        # Installed copies (pip install .) live in site-packages without the CSVs,
        # so the folder the command is run from is used when it has data/ease_rules.csv.
        fake_script = self.dir / "site-packages"
        fake_script.mkdir()
        project = self.dir / "project"
        (project / "data").mkdir(parents=True)
        (project / "data" / "ease_rules.csv").write_text(RULE_HEADER + "\n", encoding="utf-8")
        self.assertEqual(mm.default_data_dir(fake_script, project), project)
        # A real data folder next to the script always wins over the working directory.
        (fake_script / "data").mkdir()
        (fake_script / "data" / "ease_rules.csv").write_text(RULE_HEADER + "\n", encoding="utf-8")
        self.assertEqual(mm.default_data_dir(fake_script, project), fake_script)
        # With neither present, the script folder is returned (and the loader reports the missing file).
        empty_script = self.dir / "empty"
        empty_script.mkdir()
        self.assertEqual(mm.default_data_dir(empty_script, self.dir / "nowhere"), empty_script)

    def test_error_message_names_the_file_and_line(self) -> None:
        self._custom(profiles=["P1,Ann,170,38,90,72,98,78,58", "P2,Bea,160,36,84,68,92,0,55"])
        code, out, err = _run(self._args("summary"))
        self.assertEqual((code, out), (2, ""))
        self.assertIn(f"{self.profiles_path}:3: inseam_cm must be positive, got '0'", err)



    def test_shipped_matrix_text(self) -> None:
        code, out, err = _run(["matrix"])
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(
            out.splitlines(),
            [
                "Profile     G01 (linen shirt)  G02 (utility jacket)  G03 (wrap dress)  G04 (wide-leg trousers)  Clean",
                "----------  -----------------  --------------------  ----------------  -----------------------  -----",
                "BP_01 Ava   S (ok)             XS (ok)               M (ok)            L (off 2cm)              3/4",
                "BP_02 Mina  XS (off 1cm)       XS (off 2cm)          XS (ok)           M (off 6cm)              1/4",
                "BP_03 Sara  M (off 1cm)        M (ok)                XL (off 1cm)      XL (off 2cm)             1/4",
                "BP_04 Nora  XS (ok)            XS (ok)               M (ok)            XL (off 5cm)             3/4",
            ],
        )

    def test_shipped_matrix_json(self) -> None:
        _, data = self._ok_default("matrix", "--json")
        self.assertEqual(
            data["garments"],
            [
                {"garment_id": "G01", "garment_name": "linen shirt"},
                {"garment_id": "G02", "garment_name": "utility jacket"},
                {"garment_id": "G03", "garment_name": "wrap dress"},
                {"garment_id": "G04", "garment_name": "wide-leg trousers"},
            ],
        )
        self.assertEqual(len(data["rows"]), 4)
        ava_row = data["rows"][0]
        self.assertEqual(ava_row["profile_id"], "BP_01")
        self.assertEqual(ava_row["clean_fits"], 3)
        self.assertEqual(ava_row["garments_total"], 4)
        self.assertEqual(
            [(f["garment_id"], f["recommended_size"], f["status"], f["issues"]) for f in ava_row["fits"]],
            [
                ("G01", "S", "fits", []),
                ("G02", "XS", "fits", []),
                ("G03", "M", "fits", []),
                ("G04", "L", "no clean fit", ["waist:loose(+1)", "inseam:loose(+1)"]),
            ],
        )


if __name__ == "__main__":
    unittest.main()
