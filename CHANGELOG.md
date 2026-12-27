# 0.2.0 · 2026-12-27

This combined distribution is based on the supplied mirror-map-optimized and mirror-overlay-updated packages by Dina Torabi. The original source archives are unchanged.

- The new report command ranks every size, supports manual size choices and compares multiple items on the same profile. JSON includes signed garment adjustments, estimated reference points and clipping.
- An offline Persian and English tool displays editable body and garment data, a schematic figure, local photo alignment and JSON, SVG and CSV downloads. Changing sizes affects the checks and guide warnings. The clothing illustration does not model physical drape.
- Both tools use the full body profile CSV, common landmark fractions and a shared lookup for packaged data. The separate CLI commands remain available.
- CSV parsing rejects malformed quoting, duplicate column names and case-only ID or size collisions. Both profile readers require the wrist above the floor. The two legacy readers now use bounded numeric inputs to reject extreme exponents and excessively long pixel integers.
- A direct custom directory for MIRROR_OVERLAY_DATA_DIR is supported alongside a parent containing data/. Removed an unreachable SVG label expression.
- Review fixes: the environment override is resolved in default_data_dir as well as in the command-line parser, and an unusable value falls back to the normal lookup instead of an error. SVG coordinates and height labels are rounded half up again (2.25 px becomes 2.3, not 2.2; never "-0.0"; 137.424 cm becomes 137.4). Text matrix rows no longer end in padding spaces, and case-only ID collisions name both IDs. Restored the tests that had been dropped (2 MirrorMap, 5 MirrorOverlay, plus one for the invalid-override fallback).
- Added 19 tests to the 70 MirrorMap and 93 MirrorOverlay tests (182 in total), plus a separate browser workflow check. Optional Node checks compare all 4 sample profiles and a decimal-valued test profile across 6 frames, all 4 garments and 5 sizes.
