# MirrorMap 0.2.0

**Original projects by Dina Torabi** · [MirrorMap](https://github.com/Dinameat/mirror-map) · [MirrorOverlay](https://github.com/Dinameat/mirror-overlay)

MirrorMap compares finished garment measurements to a body profile using explicit ease ranges. MirrorOverlay places ten estimated reference points on a frame. This version uses one profile table for both tasks and adds a portable fitting report.

## شروع سریع

۱. پس از استخراج بسته، فایل `MirrorMap.html` را در مرورگر باز کنید. نصب برنامه یا اتصال به اینترنت لازم نیست.

۲. از «ویرایش اندازه‌ها» برای وارد کردن قد، عرض سرشانه، طول دست، دور سینه، دور کمر، دور باسن و قد داخل پا به سانتی‌متر استفاده کنید. طول دست از سرشانه تا مچ و قد داخل پای بدن از فاق تا زمین اندازه‌گیری می‌شود. در جدول لباس، طول درز داخلی شلوار را از فاق تا دمپا وارد کنید. حداکثر دو رقم اعشار مجاز است.

۳. لباس را انتخاب کنید. از «جدول لباس» برای وارد کردن اندازه‌های نهایی لباس در هر سایز استفاده کنید. برای سینه، کمر و باسن دور کامل لباس را وارد کنید. پس از تأیید، برنامه دوباره سایزها را رتبه‌بندی می‌کند. با انتخاب هر سایز می‌توانید اختلاف آن را با بدن ببینید.

۴. «پیشنهاد» سایزی است که تمام معیارهای واردشده را برآورده می‌کند. اگر همهٔ سایزها ایراد داشته باشند، «نزدیک‌ترین سایز» نمایش داده می‌شود. برای دیدن مقدار اختلاف روی نام هر اندازه در جدول بزنید. بررسی هم‌زمان دو لباس، هر قطعه را جداگانه ارزیابی می‌کند.

۵. در «انتخاب عکس» از عکس تمام‌قد و روبه‌رو استفاده کنید. سه لغزنده را روی بالای سر، کف پا و محور میانی بدن تنظیم کنید. خطوط دیگر از نسبت‌های تقریبی به دست می‌آیند. عکس در همین مرورگر می‌ماند و در خروجی‌های ابزار گنجانده نمی‌شود.

۶. قبل از بستن فایل، از «خروجی» گزارش، خطوط راهنما یا دو جدول CSV را ذخیره کنید. HTML اولیه با ویرایش عوض نمی‌شود. گزارش و جدول بدن شامل اطلاعات اندازه‌گیری‌اند. برای استفادهٔ دوباره با پایتون، دو جدول را همراه فایل‌های قواعد و کادر در یک پوشه قرار دهید و از دستورهای بخش بعد استفاده کنید.

**محدودیت‌ها** — تمام جدول‌ها و قواعد اولیه آموزشی‌اند. شکل لباس روی مدل صرفاً طرح راهنماست. برنامه از روی عکس اندازه‌گیری نمی‌کند، لباس را روی عکس نمی‌پوشاند و کشسانی، چین پارچه، پرسپکتیو یا وضعیت اندام را شبیه‌سازی نمی‌کند.

## Run locally

Open `MirrorMap.html` in a recent browser with JavaScript enabled. Choose **EN** for English. The sample report is self-contained. For a fresh build from a source checkout, use Python 3.9+ from this directory. There are no runtime dependencies outside the standard library.

```bash
python3 mirror_studio.py studio --lang en --out studio-en.html
python3 mirror_studio.py report Ava G01 G04 --frame FR_04 --size G01=M
python3 mirror_studio.py report Sara G03 --frame FR_01 --json --svg guides.svg
python3 mirror_map.py matrix
python3 mirror_overlay.py check FR_04
python3 -m unittest discover -s tests -v
```

The optional install command `python3 -m pip install .` adds `mirror-map`, `mirror-overlay` and `mirror-studio`. Data and UI resources ship inside the wheel. The commands also work from source. For each new studio export, use a fresh filename or supply `--force` to replace it.

## What changes a recommendation?

For each point, ease is the garment dimension minus the corresponding body dimension. Both endpoints of the allowed interval count as in range. The lowest sum of absolute distances outside the allowed intervals wins. Ties go to the closest aggregate distance from interval midpoints and then to the first row in chart order. The selected size and recommended size remain distinct.

For example, the supplied Ava profile gives the linen shirt size S. Choosing M puts bust ease 4 cm above the maximum and shoulder ease 1 cm above it. For the trousers, L comes closest with both waist and inseam 1 cm over their limits. Neither a closest size nor the default ease table guarantees a good fit.

A positive `adjustment_cm` means extra garment length or circumference needed to reach the lower limit. A negative value means excess over the upper limit. These are differences on finished measurements. They do not specify pattern changes or seam allowances. The sleeve uses arm length and the wrist level. Inseam has no inferred crotch point. Multiple items are scored independently, without a model of fabric layering.

## Save and reuse measurements

The controls use integer hundredths of a centimetre for comparisons in the browser. At most two decimal places and positive values up to 10,000 cm are supported for body and garment dimensions in the portable report. The CLI uses Decimal arithmetic. Default profiles, garments, ease rules and frames are all synthetic.

| Output | Contents |
| --- | --- |
| MirrorMap-report.json | Current profile, selected garments, all ranked sizes and checks, frame and points |
| MirrorMap-guides.svg | Ten reference points and guide lines on a transparent background |
| body_profiles.csv | Current measurements under the fixed name Custom and ID CUSTOM |
| garment_sizes.csv | All garment rows including edits to finished dimensions |

Edits live in the current tab. To reuse them, save both CSVs from Export. Put them into a new folder called `my-data` with copies of `data/ease_rules.csv` and `data/frames.csv`. The catalog can also be edited with a UTF-8 CSV editor. Use new IDs when adding garments. Keep the same set of measured points for all sizes of a garment and add a rule for each measured point. Use full circumferences for bust, waist and hips. Review the ease limits for the actual cut and fabric.

```bash
python3 mirror_studio.py report CUSTOM G01 G04 --data-dir my-data --json
python3 mirror_studio.py studio --data-dir my-data --out private.html
python3 mirror_studio.py report CUSTOM G03 --profiles my-data/body_profiles.csv
```

Use the last example to pair the saved body with the original garment chart. The generated HTML contains the supplied profile and garment tables. Treat personalized HTML, JSON and CSV files as private. On CSV export, a leading apostrophe protects text labels starting with spreadsheet formula characters.

## Frame geometry and privacy

The drawing is schematic. The browser accepts local JPEG, PNG or WebP images up to 20 MiB, 50 megapixels and 20,000 pixels per side, with a minimum side of 20 pixels. A photo replaces the drawing. Align its crown, floor and centre with the sliders. Projected landmarks use the supplied height and the model fractions. Shoulder endpoints additionally use shoulder width. The wrist uses arm length. Wrist height marks a horizontal level at the central axis. It does not detect a hand. Points outside a frame are reported before rounding.

The CLI works with frame dimensions. The browser preview uses an illustration frame or the dimensions of the chosen photo. To reproduce it with the CLI, copy the frame fields in `placement.frame` into a row of `frames.csv`, excluding the derived `body_span_px` column. The image bytes and file name are omitted from all four browser exports. The page makes no network requests and uses no persistent browser storage. There is no pose detection, live camera capture, trained model or garment transfer.

## Development

- [MirrorMap commands](docs/map.md) and [profile, fit and garment data](data/data_dictionary.md)
- [MirrorOverlay commands](docs/overlay.md) and [frame definitions](docs/overlay-data.md)
- [Changes in this release](CHANGELOG.md)
- `mirror_core.py` contains shared anchor fractions and data lookup.
- `mirror_studio.py` joins the two models and generates a portable file from `mirror_ui/`.
- `python3 mirror_studio.py studio --out MirrorMap.html --force` rebuilds the included HTML after edits.
- The Python suite runs using unittest: 182 tests (70 MirrorMap, 93 MirrorOverlay, 19 studio). If Node.js 18+ is present, it also compares the portable engine with Python. An optional browser smoke test is available in `qa/browser_smoke.py`. It uses Playwright and Chromium only for development.
- The studio commands use exit status 0 for success, 1 for argument errors and 2 for invalid data or failed output.

## Credits and license

Original MirrorMap and MirrorOverlay code, data, tests and documentation by [Dina Torabi](https://github.com/Dinameat). Integration and new tools dated 2026-12-27. See [NOTICE](NOTICE) and [GNU GPL v3 or later](LICENSE). This archive includes the sources used to generate the portable report.
