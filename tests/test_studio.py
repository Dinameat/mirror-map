"""Integration, safety and CLI vs browser regression tests for MirrorMap 0.2."""
from __future__ import annotations

import io
import json
import os
import shutil
import subprocess
import tempfile
import unittest
import xml.etree.ElementTree as ET
from contextlib import redirect_stderr, redirect_stdout
from dataclasses import replace
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

import mirror_map as mm
import mirror_overlay as mo
import mirror_studio as ms

ROOT = Path(__file__).resolve().parents[1]


def run(*args):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = ms.main(list(args))
    return code, out.getvalue(), err.getvalue()


class StudioTests(unittest.TestCase):
    def setUp(self):
        self.catalog = ms.load_catalog(ROOT / "data")
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.directory = Path(temp.name)

    def test_ranking_and_checks_for_every_garment(self):
        c = self.catalog
        for p in c.profiles:
            for gid, rows in c.groups.items():
                with self.subTest(p=p.profile_id, gid=gid):
                    fit = mm.build_fit(c.profiles, c.rules, c.groups, p.profile_id, gid)
                    compared = ms.compare(p, rows, c.rules)
                    self.assertEqual(fit["recommended_size"], compared["recommended_size"])
                    self.assertEqual(fit["status"], compared["status"])
                    self.assertEqual(len(compared["sizes"]), len(rows))
                    for size in compared["sizes"]:
                        for check in size["checks"]:
                            adjusted = check["ease_cm"] + check["adjustment_cm"]
                            self.assertLessEqual(check["min_ease_cm"], adjusted)
                            self.assertGreaterEqual(check["max_ease_cm"], adjusted)
                            self.assertEqual(check["violation_cm"], abs(check["adjustment_cm"]))

    def test_all_frames_match_original_projection(self):
        c = self.catalog
        for person in c.profiles:
            for frame in c.frames:
                result = ms.report(c, person.profile_id, ["G01"], frame.frame_id)
                expected = mo.build_anchors(mo.load_profiles(ROOT / "data/body_profiles.csv"),
                                            c.frames, person.profile_id, frame.frame_id)
                self.assertEqual(expected, result["placement"])
                anchors = mm.build_anchors(c.profiles, person.profile_id)["anchors"]
                self.assertEqual([a["screen_y"] for a in anchors],
                                 [p["screen_y"] for p in expected["points"] if p["kind"] == "vertical"])

    def test_multiple_garments_have_independent_selections(self):
        r = ms.report(self.catalog, "aVa", ["linen shirt", "g04"], "fr_04", ["g01=m"])
        self.assertEqual(r["clipped_points"], ["shoulder_left"])
        self.assertFalse(r["all_selected_fit"])
        shirt, pants = r["garments"]
        self.assertEqual((shirt["recommended_size"], shirt["selected_size"]), ("S", "M"))
        self.assertEqual(pants["selected_size"], "L")
        checks = pants["sizes"][0]["checks"]
        self.assertEqual([c["adjustment_cm"] for c in checks], [-1, 0, -1])
        self.assertIsNone(checks[-1]["guide"])

    def test_combination_inside_range(self):
        r = ms.report(self.catalog, "BP_01", ["G01", "G02"], "FR_02")
        self.assertTrue(r["all_selected_fit"])
        self.assertEqual(r["clipped_points"], [])

    def test_duplicate_garment_rejected(self):
        self.assertEqual(run("report", "Ava", "G03", "wrap dress")[0], 2)

    def test_size_override_validation(self):
        for extra in [["--size", "G01=bad"], ["--size", "G01=S", "--size", "G01=S"],
                      ["--size", "G02=M"], ["--size", "M"]]:
            code, out, err = run("report", "Ava", "G01", *extra)
            self.assertEqual((code, out), (2, ""))
            self.assertIn("Error", err)

    def test_bad_arguments(self):
        self.assertEqual(run("report", "Ava")[0], 1)
        self.assertEqual(run("report", "Ava", "G01", "--frame", "xyz")[0], 2)
        self.assertEqual(run("report", "Ava", "nope")[0], 2)
        self.assertEqual(run("report", "Ava", "G01", "--data-dir", str(self.directory))[0], 2)

    def test_cli_json_and_svg(self):
        path = self.directory / "result.svg"
        code, out, err = run("report", "Sara", "G03", "--svg", str(path), "--json")
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(json.loads(out)["garments"][0]["recommended_size"], "XL")
        self.assertEqual(len(ET.parse(path).findall(".//{*}circle")), 10)
        self.assertEqual(run("report", "Sara", "G03", "--svg", str(path))[0], 2)

    def test_text_shows_signed_changes(self):
        code, out, err = run("report", "Sara", "G03")
        self.assertEqual((code, err), (0, ""))
        self.assertIn("shoulder +1 cm", out)

    def test_portable_output_and_no_silent_overwrite(self):
        path = self.directory / "index.html"
        args = ("studio", "--out", str(path))
        self.assertEqual(run(*args)[0], 0)
        orig = path.read_text(encoding="utf-8")
        self.assertIn('lang="fa" dir="rtl"', orig)
        self.assertIn("connect-src 'none'", orig)
        self.assertNotIn("{{CATALOG}}", orig)
        self.assertNotIn("<script src=", orig)
        self.assertEqual(run(*args, "--lang", "en")[0], 2)
        self.assertEqual(path.read_text(encoding="utf-8"), orig)
        self.assertEqual(run(*args, "--lang", "en", "--force")[0], 0)
        self.assertIn('lang="en" dir="ltr"', path.read_text(encoding="utf-8"))

    def test_new_export_cannot_replace_data_files(self):
        path = self.directory / "body_profiles.csv"
        path.write_text("test", encoding="utf-8")
        self.assertEqual(run("studio", "--out", str(path), "--force")[0], 2)
        self.assertEqual(path.read_text(encoding="utf-8"), "test")

    def test_untrusted_text_stays_inside_catalog(self):
        attack = '</script><img src=x onerror=alert(1)>'
        c = self.catalog
        c.profiles[0] = replace(c.profiles[0], profile_name=attack)
        html = ms.build_html(c)
        self.assertNotIn(attack, html)
        parsed = json.loads(html.split('id="data" type="application/json">')[1].split('</script>')[0])
        self.assertEqual(parsed["profiles"][0]["profile_name"], attack)

    def test_html_precision_guard(self):
        self.assertEqual(ms._cm(Decimal('22.81')), 22.81)
        for value in ("0.001", "10000.1"):
            with self.assertRaises(mm.MapDataError):
                ms._cm(Decimal(value))

    def test_profile_csv_override(self):
        file = self.directory / "profile.csv"
        file.write_text(",".join(mm.PROFILE_COLUMNS)+"\nCUSTOM,Custom,168,39,90,72,98,78,58\n", encoding="utf-8")
        code, out, err = run("report", "CUSTOM", "G01", "--profiles", str(file), "--json")
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(json.loads(out)["garments"][0]["recommended_size"], "S")

    def test_ambiguous_ids_and_invalid_wrist(self):
        path = self.directory / "example.csv"
        for row in ["p1,Other,160,40,89,80,95,71,55", "P2,Other,160,40,89,80,95,71,140"]:
            path.write_text(",".join(mm.PROFILE_COLUMNS)+"\nP1,Ava,168,39,90,72,98,78,58\n"+row+"\n", encoding="utf-8")
            for lib in (mm, mo):
                with self.assertRaises(lib.MapDataError):
                    lib.load_profiles(path)

    def test_case_collisions_in_size_chart(self):
        f = self.directory / "sizes.csv"
        for row in ("g1,Shirt,shirt,M,110,,,,,", "G1,Shirt,shirt,s,103,,,,,"):
            f.write_text(",".join(mm.SIZE_COLUMNS)+"\nG1,Shirt,shirt,S,100,,,,,\n"+row+"\n", encoding="utf-8")
            with self.assertRaisesRegex(mm.MapDataError, "duplicate size|letter case"):
                mm.load_sizes(f, self.catalog.rules)

    def test_duplicate_column(self):
        path = self.directory / "profile.csv"
        path.write_text(",".join(mm.PROFILE_COLUMNS)+",arm_cm\n", encoding="utf-8")
        for lib in (mm, mo):
            with self.assertRaisesRegex(lib.MapDataError, "duplicate CSV column"):
                lib.load_profiles(path)

    def test_env_override_resolves_directory_of_any_name(self):
        for title in ("frames.csv", "body_profiles.csv"):
            shutil.copyfile(ROOT / "data" / title, self.directory / title)
        with patch.dict(os.environ, MIRROR_OVERLAY_DATA_DIR=str(self.directory)):
            parser = mo.build_parser(ROOT)
            args = parser.parse_args(["summary"])
            self.assertEqual(args.frames, self.directory / "frames.csv")
            self.assertEqual(args.profiles, self.directory / "body_profiles.csv")

    @unittest.skipUnless(shutil.which("node"), "Optional JavaScript cross-check requires Node.js")
    def test_portable_engine_matches_python(self):
        c = self.catalog
        c.profiles.append(replace(c.profiles[0], profile_id='Z', profile_name='Decimal',
                                  height_cm=Decimal("165.25"), arm_cm=Decimal("58.15"),
                                  shoulder_cm=Decimal("39.05"), bust_cm=Decimal("91.55")))
        js = """
        const e=require('./mirror_ui/engine.js');
        const {catalog,frames}=JSON.parse(require('fs').readFileSync(0,'utf8'));
        const out=[];
        for (const p of catalog.profiles) for (const f of frames)
            out.push(e.report(catalog,p,catalog.garments,f,new Map([['G01','L']])));
        console.log(JSON.stringify(out));
        """
        bundle = {"catalog": ms.studio_data(c), "frames": [vars(f) for f in c.frames]}
        output = subprocess.run(["node", "-e", js], input=json.dumps(bundle), cwd=ROOT, text=True,
                                capture_output=True, check=True, timeout=15)
        reports = json.loads(output.stdout)
        self.assertEqual(len(reports), len(c.profiles) * len(c.frames))
        for p in c.profiles:
            for frame in c.frames:
                with self.subTest(profile=p.profile_id, frame=frame.frame_id):
                    expected = ms.report(c, p.profile_id, list(c.groups), frame.frame_id, ["G01=L"])
                    self.assertEqual(expected, reports.pop(0))


if __name__ == "__main__":
    unittest.main()
