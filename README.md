# MirrorMap
**Created by Dina Torabi** — GitHub: [@Dinameat](https://github.com/Dinameat)

> **Attribution:** This project was designed and built by Dina Torabi. If you reuse or adapt the code, please keep this credit and link back to [@Dinameat/mirror-map](https://github.com/Dinameat/mirror-map). Released under the [GNU GPL v3.0 or later](LICENSE): modified versions must stay open source under the same license and keep the author's name.

A small, educational Python CLI project that is the **measurement and anchor layer** for a virtual mirror: from a **synthetic** body profile, it recommends which garment size leaves a sensible amount of ease at each landmark, explains every measurement, and estimates where body landmarks sit vertically (`screen_y`) so a future overlay knows where to draw.

> **Status:** v0.1.0 working. `mirror_map.py` and 70 unit tests are in place and passing. All data is made up for practice, not a real body, a real size chart or a real fit standard. Standard library only, Python 3.9+.

## Why this project
The virtual mirror has to answer two questions before it can draw anything on a person: **which size should this garment be**, and **where on the body are the bust, waist, hip, shoulder and wrist**. MirrorMap answers those two questions with numbers only. It has no camera, no image, no machine-learning model and no overlay; those come later, on top of this layer.

It practises rule-based decisions (ease ranges, violation, tie-breaking), unit-free exact arithmetic with `Decimal`, coordinate normalisation (`screen_y`), strict CSV validation, tests and honest documentation. It follows FabricYield (fabric before cutting) and WashDay (caring for the garment) in the same series of small public projects.

## What it does
A command-line program reads three CSVs — body profiles, ease rules and a garment size chart — and prints a short text report (or JSON with `--json`).

```text
$ python3 mirror_map.py summary
Profiles: 4 | Garments: 4 | Size rows: 20 | Ease rules: 13
Profile × garment pairs: 16 | Clean fit: 8 (50.0%) | No clean fit: 8
Best-covered garment: utility jacket — 3 of 4 profiles get a clean fit
Most common tight landmark: hips (1 time)
```

```text
$ python3 mirror_map.py size Ava
Ava (BP_01) — height 168 cm, bust 90, waist 72, hips 98
  linen shirt (shirt): size S — fits | runner-up XS
  utility jacket (jacket): size XS — fits | runner-up S
  wrap dress (dress): size M — fits | runner-up S
  wide-leg trousers (trousers): size L — no clean fit (off by 2 cm) | runner-up M
Clean fits: 3 of 4
```

```text
$ python3 mirror_map.py fit Ava "linen shirt"
Ava (BP_01) × linen shirt (shirt) — recommended size S: fits
  bust      body     90  garment    106  ease    +16  allowed     10–18  ok
  shoulder  body     39  garment   41.5  ease   +2.5  allowed       1–3  ok
  sleeve    body     58  garment     60  ease     +2  allowed       1–4  ok
Other sizes: XS (fits, off 0 cm), M (no clean fit, off 5 cm), L (no clean fit, off 12.5 cm), XL (no clean fit, off 21 cm)
```

```text
$ python3 mirror_map.py fit Sara "wrap dress"
Sara (BP_03) × wrap dress (dress) — recommended size XL: no clean fit (off by 1 cm in total)
  bust      body     96  garment    102  ease     +6  allowed       2–6  ok
  waist     body     80  garment     84  ease     +4  allowed       0–4  ok
  hips      body    104  garment    110  ease     +6  allowed       2–6  ok
  shoulder  body     42  garment     41  ease     -1  allowed       0–2  tight (−1 cm)
Other sizes: L (no clean fit, off 2 cm), M (no clean fit, off 15 cm), S (no clean fit, off 28 cm), XS (no clean fit, off 41 cm)
```

```text
$ python3 mirror_map.py anchors BP_01
Ava (BP_01) — height 168 cm
  top_of_head  height from floor   168 cm   screen_y 0.0000
  shoulder     height from floor 137.4 cm   screen_y 0.1820
  bust         height from floor   121 cm   screen_y 0.2800
  waist        height from floor 104.2 cm   screen_y 0.3800
  hip          height from floor    89 cm   screen_y 0.4700
  knee         height from floor  47.9 cm   screen_y 0.7150
  ankle        height from floor   6.6 cm   screen_y 0.9610
  wrist        height from floor  79.4 cm   screen_y 0.5272
```

```text
$ python3 mirror_map.py ease
dress: bust 2–6 cm, waist 0–4 cm, hips 2–6 cm, shoulder 0–2 cm
jacket: bust 12–20 cm, shoulder 2–4 cm, sleeve 1–4 cm
shirt: bust 10–18 cm, shoulder 1–3 cm, sleeve 1–4 cm
trousers: waist 0–3 cm, hips 4–8 cm, inseam 0–2 cm
```

```text
$ python3 mirror_map.py matrix
Profile     G01 (linen shirt)  G02 (utility jacket)  G03 (wrap dress)  G04 (wide-leg trousers)  Clean
----------  -----------------  --------------------  ----------------  -----------------------  -----
BP_01 Ava   S (ok)             XS (ok)               M (ok)            L (off 2cm)              3/4
BP_02 Mina  XS (off 1cm)       XS (off 2cm)          XS (ok)           M (off 6cm)              1/4
BP_03 Sara  M (off 1cm)        M (ok)                XL (off 1cm)      XL (off 2cm)             1/4
BP_04 Nora  XS (ok)            XS (ok)               M (ok)            XL (off 5cm)             3/4
```

Every profile against every garment in one table: the recommended size and either `ok` or how many centimetres it is off in total, plus the clean-fit count per profile. With `--json` the same table comes out as `garments` (columns) and `rows`, where each cell also lists its `issues` (for example `waist:loose(+1)`).

### Commands
- `summary` — counts, clean-fit rate over every profile × garment pair, the garment that fits the most profiles, and the landmark that most often comes out tight.
- `profiles` — the synthetic body profiles.
- `ease` — the allowed ease range for each garment type and landmark.
- `matrix` — the full profile × garment fit matrix: recommended size per cell, `ok` or how far off it is, and clean-fit count per profile.
- `size PROFILE` — for one profile (`BP_01` or `Ava`; letter case and stray spaces are ignored), the recommended size and runner-up for every garment.
- `fit PROFILE GARMENT` — the full ease check for one profile and one garment (`G01` or `"linen shirt"`), with every landmark's body size, garment size, ease, verdict and violation, plus how the other sizes rank.
- `anchors PROFILE` — landmark heights from the floor and `screen_y` for an overlay.

### Flags
`--profiles PATH`, `--rules PATH`, `--sizes PATH` (defaults: `data/body_profiles.csv`, `data/ease_rules.csv`, `data/garment_sizes.csv` next to the script), and `--json` for machine-readable output on any command. Flags work before or after the command name.

### Exit codes
- `0` — success.
- `1` — command-line usage error (unknown command, missing arguments, unknown option); message on stderr.
- `2` — data error (missing or unreadable CSV, bad header, invalid value, unknown profile or garment); `Error: ...` on stderr, nothing on stdout.

## How numbers are calculated
- **Ease** = garment measurement − body measurement. Which body column each landmark uses: bust → `bust_cm`, waist → `waist_cm`, hips → `hips_cm`, shoulder → `shoulder_cm`, sleeve → `arm_cm` (shoulder to wrist), inseam → `inseam_cm`.
- **Verdict** per landmark: `tight` if ease < minimum, `loose` if ease > maximum, otherwise `ok`. A value exactly on a limit is `ok`.
- **Violation** = how far the ease sits outside the allowed range (0 when `ok`). **Offset** = distance from the middle of the allowed range.
- **Size score** = (total violation, total offset, position in the file). The smallest score wins, so a size inside every range always beats one that is not; among clean sizes the most central wins; an exact tie goes to the size listed first (charts are listed small to large). `matrix` uses the same recommendation for every profile × garment cell.
- **Status** is `fits` when total violation is 0, otherwise `no clean fit` and the recommended size is the closest one.
- All arithmetic uses `Decimal`, so a boundary such as ease 10 cm against a 10–18 cm rule is decided exactly.
- **Anchors:** landmark height from the floor = height × fraction, where the fractions are standard population approximations: ankle 0.039, knee 0.285, hip 0.530, waist 0.620, bust 0.720, shoulder 0.818, top of head 1.000. `screen_y = 1 − fraction`, so 0.0 is the top of the head and 1.0 is the floor; multiply it by the person's pixel height to place an overlay line. **Wrist** = shoulder height − arm length, with `screen_y = 1 − wrist height ÷ height`. Heights are shown to 0.1 cm (half up) and `screen_y` to 4 decimals.

## Dataset (all synthetic)
- `data/body_profiles.csv` — 4 invented profiles: BP_01 Ava (168 cm), BP_02 Mina (160), BP_03 Sara (175), BP_04 Nora (164), each with shoulder, bust, waist, hips, inseam and arm measurements.
- `data/ease_rules.csv` — 13 invented ease rules across shirt, jacket, dress and trousers.
- `data/garment_sizes.csv` — 20 rows: 4 garments (linen shirt, utility jacket, wrap dress, wide-leg trousers) × 5 sizes (XS–XL).
- `data/data_dictionary.md` — every column, rule and error condition.

Validation is strict: missing files, unreadable files, invalid UTF-8, missing headers or columns, wrong field counts, empty IDs/names/sizes, duplicate profile IDs or (`garment_id`, `size`) pairs, IDs that differ only in letter case (`P1` and `p1` would otherwise collide when looked up), non-numeric / `nan` / `inf` / non-positive measurements, negative ease limits, `min > max`, unknown or duplicated ease rules, a garment type without rules, a garment with no measurements, sizes of one garment measuring different landmarks, a landmark without a rule, and unknown or ambiguous profile/garment names all stop with exit code 2. UTF-8 BOM, extra columns, surrounding spaces and letter case in lookups and garment types are tolerated.

## Folder layout
```text
mirror-map/
├── mirror_map.py              # the whole CLI (standard library only)
├── pyproject.toml             # packaging metadata; installs the `mirror-map` command
├── tests/test_mirror_map.py   # 70 unittest tests
├── data/
│   ├── body_profiles.csv
│   ├── ease_rules.csv
│   ├── garment_sizes.csv
│   └── data_dictionary.md
├── .github/workflows/tests.yml
├── README.md
├── LICENSE                    # GNU GPL v3.0 or later
├── NOTICE                     # attribution
└── .gitignore
```

## How to run
No installation is needed; Python 3.9 or newer is enough.

```bash
cd mirror-map
python3 mirror_map.py summary
python3 mirror_map.py size BP_01
python3 mirror_map.py fit BP_01 "linen shirt"
python3 mirror_map.py anchors BP_01
python3 mirror_map.py --json fit Ava G04
python3 -m unittest discover -s tests -v
```

Optional: `pip install .` puts a `mirror-map` command on your PATH; run it from the project folder (so it can find `data/`) or pass `--profiles`, `--rules` and `--sizes`. The program prints its report to the terminal (standard output); errors go to standard error.

## Limitations
- Every profile, garment, measurement and ease range is invented for practice.
- The anchor fractions are population averages applied to one height. They are not measured on the person and not corrected for posture, camera angle or lens distortion.
- Only a handful of vertical landmarks are estimated; there are no horizontal coordinates, no pose detection, no silhouette and no image of any kind.
- The ease rules are a simple made-up model; real fit also depends on fabric stretch, cut, style and personal preference.
- Not a medical, health or body-assessment tool, and not a guarantee that a garment will fit.

## Author & License
Created by **Dina Torabi** ([@Dinameat](https://github.com/Dinameat)). Licensed under the [GNU General Public License v3.0 or later](LICENSE) (GPL-3.0-or-later). You may use, modify and share it, including commercially, but any copy or modified version must keep the copyright notice and credit to Dina Torabi, and anything you distribute based on it must stay under the same GPL license with its source code available. You may not claim you wrote it or remove the author's name.
