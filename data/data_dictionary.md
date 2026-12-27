# MirrorMap data dictionary

All rows in this folder are **synthetic**: invented body profiles, invented garment size charts and made-up ease rules. They are not real measurements, not a real size chart, and not a fit standard. Nothing here is a medical or body-assessment tool.

MirrorMap is only the **measurement and anchor layer** that a virtual mirror needs before it can draw anything: where the body landmarks sit on a photo, and which garment size leaves a sensible amount of ease at each landmark. It has no camera, no image, no model and no overlay.

## `body_profiles.csv`

One row per synthetic body, with case-insensitive ID uniqueness. The overlay reader uses the height, shoulder width and arm length from the same table.

| Column | Type | Rule |
|---|---|---|
| `profile_id` | text | Unique, not empty, e.g. `BP_01` |
| `profile_name` | text | Not empty, e.g. `Ava` |
| `height_cm` | number > 0 | Stature in centimetres |
| `shoulder_cm` | number > 0 | Across-shoulder width (acromion to acromion) |
| `bust_cm` | number > 0 | Bust circumference |
| `waist_cm` | number > 0 | Natural waist circumference |
| `hips_cm` | number > 0 | Hip circumference |
| `inseam_cm` | number > 0 | Inside leg length, crotch to floor |
| `arm_cm` | number > 0 | Shoulder to wrist, arm hanging straight, less than `0.818 × height_cm` |

## `ease_rules.csv`

Ease = garment measurement − body measurement. A garment should be a little larger than the body; how much larger depends on the garment type and the landmark.

| Column | Type | Rule |
|---|---|---|
| `garment_type` | text | Not empty: `shirt`, `jacket`, `dress`, `trousers` |
| `landmark` | text | One of `bust`, `waist`, `hips`, `shoulder`, `sleeve`, `inseam` |
| `min_ease_cm` | number ≥ 0 | Smallest acceptable ease |
| `max_ease_cm` | number ≥ min | Largest acceptable ease |

The pair (`garment_type`, `landmark`) must be unique. A garment type only gets checked on the landmarks it has a rule for, and a garment may only measure landmarks its type has a rule for.

Which body measurement each landmark uses:

| Landmark | Garment column | Body column |
|---|---|---|
| `bust` | `bust_cm` | `bust_cm` |
| `waist` | `waist_cm` | `waist_cm` |
| `hips` | `hips_cm` | `hips_cm` |
| `shoulder` | `shoulder_cm` | `shoulder_cm` |
| `sleeve` | `sleeve_cm` | `arm_cm` |
| `inseam` | `inseam_cm` | `inseam_cm` |

## `garment_sizes.csv`

One row per garment per size. Garment inseam runs from crotch to the finished hem. IDs and size labels must be unique within their respective scopes after lowercasing.

| Column | Type | Rule |
|---|---|---|
| `garment_id` | text | Not empty; the same ID on every size row of one garment |
| `garment_name` | text | Not empty; must be the same for every size of the garment |
| `garment_type` | text | Not empty; must be the same for every size and must exist in `ease_rules.csv` |
| `size` | text | Not empty, e.g. `S`; (`garment_id`, `size`) must be unique |
| `bust_cm` | number > 0 or blank | Garment measurement; blank means "not measured for this garment" |
| `waist_cm` | number > 0 or blank | same |
| `hips_cm` | number > 0 or blank | same |
| `shoulder_cm` | number > 0 or blank | same |
| `sleeve_cm` | number > 0 or blank | same |
| `inseam_cm` | number > 0 or blank | same |

Rules for a garment:
- It must measure at least one landmark.
- Every size of the same garment must measure **the same set** of landmarks, so sizes are compared fairly.
- Every landmark a garment measures must have an ease rule for that garment type.

## How a size is chosen

For one profile and one garment, every size is scored:

- For each landmark the garment measures:
  - `ease = garment measurement − body measurement`
  - verdict `tight` if `ease < min_ease_cm`, `loose` if `ease > max_ease_cm`, otherwise `ok`.
  - `violation = how far outside the allowed range` (0 when `ok`).
  - `offset = |ease − midpoint of the allowed range|`.
- Size score = (total violation in cm, total offset in cm, position of the size in the file).
- The size with the **smallest score** is recommended. So a size that is inside every range always beats one that is not; among equally clean sizes, the one that sits most centrally in the ease ranges wins; if still tied, the size listed first in the file wins (size charts are listed small to large).
- Status is `fits` when total violation is 0, otherwise `no clean fit` (the recommended size is then the closest one, and the report shows which landmark is off).

All arithmetic uses `Decimal`, so a boundary such as ease exactly 10 cm against a 10–18 cm rule is decided exactly.

## Body anchors (`anchors` command)

Landmark heights are estimated as a fraction of stature (standard anthropometric approximations, from the floor):

| Landmark | Fraction of height |
|---|---|
| `ankle` | 0.039 |
| `knee` | 0.285 |
| `hip` | 0.530 |
| `waist` | 0.620 |
| `bust` | 0.720 |
| `shoulder` | 0.818 |
| `top_of_head` | 1.000 |

- `height_from_floor_cm = height_cm × fraction`, rounded to 0.1 cm.
- `screen_y = 1 − fraction` (0.0 at the top of the head, 1.0 at the floor) — a normalized vertical coordinate an overlay can multiply by the person's pixel height.
- `wrist` is not a fixed fraction: `wrist height = shoulder height − arm_cm` (arm hanging straight), and its `screen_y = 1 − wrist height ÷ height_cm`.

These are population averages applied to one height. They are not measured on the person and not adjusted for posture, camera angle or lens.

## Validation errors (exit code 2)

The program stops with `Error: ...` on stderr when:

- a file is missing, cannot be read, is not valid UTF-8, has no header, lacks a required column, has duplicate column names, or has malformed CSV quoting;
- there are no profiles, no ease rules or no garment sizes;
- a row has the wrong number of fields, or an empty ID, name, size or garment type;
- a `profile_id` is duplicated, a `garment_id` is reused with different letter case (`G1` and `g1`), a size label is repeated with different letter case, or a (`garment_id`, `size`) pair is duplicated;
- a size row uses a different `garment_name` or `garment_type` than another size of the same garment;
- a garment type is not in `ease_rules.csv`, or a garment measures a landmark with no rule for its type;
- a garment measures no landmark, or two sizes of the same garment measure different sets of landmarks;
- a body measurement, garment measurement, ease limit or height is not a number, is not positive (ease limits must be ≥ 0), `min_ease_cm > max_ease_cm`, or a number is out of the accepted range (more than 24 digits or an extreme exponent);
- an ease rule uses an unknown landmark or is duplicated;
- a `profile` or `garment` argument names something that is not in the data (letter case and stray spaces are ignored).

## Commands

`summary`, `profiles`, `ease`, `matrix`, `size PROFILE`, `fit PROFILE GARMENT` and `anchors PROFILE`. `matrix` prints one row per profile and one column per garment with the recommended size and either `ok` or the total violation; its `--json` has `garments` and `rows`, each cell carrying `recommended_size`, `status`, `total_violation_cm` and an `issues` list such as `waist:loose(+1)`.

Command-line usage errors (unknown command, missing arguments, unknown option) exit with code 1.
