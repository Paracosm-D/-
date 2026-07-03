# How to run a full creative feedback loop

Use this guide when you have a generated asset batch and want to hand off scored creatives, then compare the predictions against real ad performance later.

## Prerequisites

- Python 3.11 or newer.
- A directory containing generated videos, prompts, storyboards, or a `batch_manifest.json`.
- Optional but recommended: a real ad performance CSV with an `asset_id` column.

## Steps

1. Scan, extract, score, and report the batch.

   ```bash
   python -m creative_feedback_loop run \
     --input /path/to/generated-assets \
     --batch-id batch_001 \
     --out ./reports \
     --db ./creative_loop.sqlite
   ```

   This writes the batch to SQLite and creates prelaunch reports under `./reports/batch_001`.

2. Review the ranking.

   Send or inspect:

   ```text
   ./reports/batch_001/ranking.csv
   ./reports/batch_001/asset_cards.html
   ```

   `ranking.csv` is the delivery handoff. `asset_cards.html` gives visual context for the recommendation tier, score, opening hook, gameplay focus, and risk notes.

3. Export a human review sheet when tags need correction.

   ```bash
   python -m creative_feedback_loop review \
     --batch-id batch_001 \
     --db ./creative_loop.sqlite \
     --out ./reports/batch_001/review
   ```

   Edit `review_sheet.csv`. Keep the `asset_id` column unchanged.

4. Import the reviewed tags.

   ```bash
   python -m creative_feedback_loop review-import \
     --db ./creative_loop.sqlite \
     --csv ./reports/batch_001/review/review_sheet.csv
   ```

5. Re-score after review.

   ```bash
   python -m creative_feedback_loop score \
     --batch-id batch_001 \
     --db ./creative_loop.sqlite
   ```

6. Regenerate the prelaunch report from the reviewed tags.

   ```bash
   python -m creative_feedback_loop report-prelaunch \
     --batch-id batch_001 \
     --db ./creative_loop.sqlite \
     --out ./reports/batch_001/prelaunch-reviewed
   ```

7. Import real delivery data after the ad team sends it back.

   ```bash
   python -m creative_feedback_loop import-performance \
     --batch-id batch_001 \
     --db ./creative_loop.sqlite \
     --csv ./ads.csv
   ```

   The CSV must include `asset_id`. Supported optional columns are documented in [Data model reference](reference-data-model.md).

8. Generate calibration analysis.

   ```bash
   python -m creative_feedback_loop report-calibration \
     --batch-id batch_001 \
     --db ./creative_loop.sqlite \
     --out ./reports/batch_001/calibration.md
   ```

## Verification

Run the test suite:

```bash
python -m unittest
```

Run a no-write smoke check before processing a new folder:

```bash
python -m creative_feedback_loop run \
  --input /path/to/generated-assets \
  --out ./reports \
  --dry-run
```

## Troubleshooting

`ERROR: 输入目录不存在`

The `--input` path must be a directory. Use an existing generated batch folder, not a single file.

`ERROR: 批次不存在`

The batch is not in the selected SQLite database. Check `--db`, or run `run --input <dir> --batch-id <id>` first.

`ambiguous asset_id`

The same external asset ID appears in more than one batch. Add `--batch-id <id>` when importing performance data.

Formula-like asset IDs in CSV exports start with `'`

This is intentional CSV injection protection. Import keeps working because `review-import` strips the leading quote when matching known asset IDs.

For every command and flag, read [CLI reference](reference-cli.md).
