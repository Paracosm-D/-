# Getting started with Creative Feedback Loop

This tutorial takes you from a clean checkout to a working AIGC creative feedback loop. By the end, you will have a demo batch, a prelaunch ranking, asset cards, imported ad performance, and a calibration report.

## What you need

- Python 3.11 or newer.
- A shell in the repository root.
- No external API keys. The MVP uses bundled fixtures, SQLite, and rule-based extraction.

## Step 1: Run the bundled demo

```bash
python -m creative_feedback_loop demo
```

This command creates `work/demo_run`, copies the bundled sample batch, initializes SQLite, scans assets, extracts rewrite tags, scores the assets, imports sample ad data, and writes reports.

You should see output that starts with:

```text
OK
batch_id: demo_batch
db: .../work/demo_run/creative_loop.sqlite
```

The useful files are:

- `work/demo_run/reports/review/review_sheet.csv`
- `work/demo_run/reports/prelaunch/ranking.csv`
- `work/demo_run/reports/prelaunch/asset_cards.html`
- `work/demo_run/reports/calibration.md`

## Step 2: Preview a batch run without writing files

```bash
python -m creative_feedback_loop run \
  --input creative_feedback_loop/fixtures/sample_batch \
  --out work/tutorial-smoke \
  --dry-run
```

This checks that the input can be scanned and shows the planned report directory without writing database rows or reports.

You should see:

```text
OK
planned_steps: ['scan', 'extract', 'score', 'report-prelaunch']
dry_run: True
```

## Step 3: Run the sample batch for real

```bash
python -m creative_feedback_loop run \
  --input creative_feedback_loop/fixtures/sample_batch \
  --batch-id tutorial_batch \
  --out work/tutorial-reports \
  --db work/tutorial.sqlite
```

This writes records to `work/tutorial.sqlite` and generates prelaunch reports under:

```text
work/tutorial-reports/tutorial_batch
```

Open `asset_cards.html` in a browser or send `ranking.csv` to the ad delivery teammate.

## Step 4: Export and import human review

```bash
python -m creative_feedback_loop review \
  --batch-id tutorial_batch \
  --db work/tutorial.sqlite \
  --out work/tutorial-review
```

Edit `work/tutorial-review/review_sheet.csv` if you want to correct the extracted tags. Then import it:

```bash
python -m creative_feedback_loop review-import \
  --db work/tutorial.sqlite \
  --csv work/tutorial-review/review_sheet.csv
```

Score again after review so confirmed tags take priority over draft extraction:

```bash
python -m creative_feedback_loop score \
  --batch-id tutorial_batch \
  --db work/tutorial.sqlite
```

## Step 5: Import real performance and calibrate

The fixture includes a sample ad performance CSV. Import it:

```bash
python -m creative_feedback_loop import-performance \
  --batch-id tutorial_batch \
  --db work/tutorial.sqlite \
  --csv creative_feedback_loop/fixtures/sample_batch/sample_ads.csv
```

Then generate the calibration report:

```bash
python -m creative_feedback_loop report-calibration \
  --batch-id tutorial_batch \
  --db work/tutorial.sqlite \
  --out work/tutorial-calibration.md
```

Open `work/tutorial-calibration.md`. It groups each asset into one of four buckets: hit, misjudge, missed winner, or correct filter.

## What you built

You built the full local feedback loop:

```text
generated assets
-> strategy extraction
-> human review
-> prelaunch score
-> handoff reports
-> ad performance import
-> calibration report
```

For command details, read [CLI reference](reference-cli.md). For the data model behind the reports, read [Data model reference](reference-data-model.md).
