# CLI reference

Creative Feedback Loop exposes a Python module entry point and an installed console script.

```bash
python -m creative_feedback_loop <command> [options]
creative-loop <command> [options]
```

The module entry point is always available from the repository checkout. The `creative-loop` script is available after installing the package.

## Global option

| Option | Type | Default | Effect |
|---|---|---|---|
| `--debug` | flag | off | Re-raises unexpected exceptions and shows tracebacks. Without this flag, user-facing errors use `ERROR / Cause / Fix`. |

## Shared options

| Option | Type | Default | Used by | Effect |
|---|---|---|---|---|
| `--db` | path | `~/.creative_loop/creative_loop.sqlite` | all database commands | SQLite database path. Parent directories are created. |
| `--batch-id` | string | generated for `scan` and `run`; required elsewhere | batch commands | Logical batch identifier. Generated IDs use input directory name plus timestamp. |
| `--input` | directory path | required | `scan`, `run` | Directory containing `batch_manifest.json`, generated videos, prompts, or storyboards. |
| `--out` | directory or file path | command-specific | report commands | Destination for generated reports. |
| `--dry-run` | flag | off | all mutating/reporting commands | Shows planned work without writing database rows or reports. |

## `init`

Initialize the SQLite schema.

```bash
python -m creative_feedback_loop init --db ./creative_loop.sqlite
```

Options:

| Option | Required | Default | Effect |
|---|---:|---|---|
| `--db` | no | `~/.creative_loop/creative_loop.sqlite` | Database path. |
| `--dry-run` | no | off | Prints the target DB path without creating tables. |

## `scan`

Discover assets in an input directory and store them in a batch.

```bash
python -m creative_feedback_loop scan \
  --input ./sample_batch \
  --batch-id batch_001 \
  --db ./creative_loop.sqlite
```

Accepted input:

- `batch_manifest.json` with an `assets` array.
- Or recursive files with video extensions `.mp4`, `.mov`, `.m4v`, `.webm`.
- Or text files `.md`, `.txt`, `.json` when no videos exist.

Options:

| Option | Required | Default | Effect |
|---|---:|---|---|
| `--input` | yes | none | Input directory. |
| `--batch-id` | no | generated | Batch ID. |
| `--db` | no | default DB | Database path. |
| `--dry-run` | no | off | Counts discovered assets without writing. |

## `extract`

Extract draft rewrite strategy tags for a scanned batch.

```bash
python -m creative_feedback_loop extract \
  --batch-id batch_001 \
  --db ./creative_loop.sqlite
```

The MVP extractor is rule-based. It reads prompt and storyboard text and writes `strategy_extractions`.

## `review`

Export a human review sheet.

```bash
python -m creative_feedback_loop review \
  --batch-id batch_001 \
  --db ./creative_loop.sqlite \
  --out ./reports/review
```

Outputs:

- `review_sheet.csv`
- `review_sheet.md`

CSV columns:

| Column | Meaning |
|---|---|
| `asset_id` | External asset ID used by the operator and ad reports. |
| `opening_hook` | Draft or confirmed opening hook tags. |
| `gameplay_focus` | Draft or confirmed gameplay focus tags. |
| `emotion_strategy` | Draft or confirmed emotion strategy tags. |
| `cta_style` | CTA timing/style tag. |
| `risk_notes` | Risk tags. |
| `reviewer` | Optional reviewer name. |
| `notes` | Optional human notes. |

## `review-import`

Import a reviewed CSV and write `human_reviews`.

```bash
python -m creative_feedback_loop review-import \
  --db ./creative_loop.sqlite \
  --csv ./reports/review/review_sheet.csv
```

If a reviewed asset ID is unknown, the row is skipped and listed in the command result.

## `score`

Score a batch using confirmed human tags when available, otherwise draft extraction tags.

```bash
python -m creative_feedback_loop score \
  --batch-id batch_001 \
  --db ./creative_loop.sqlite
```

Options:

| Option | Required | Default | Effect |
|---|---:|---|---|
| `--rules` | no | bundled `creative_feedback_loop/rules/v0.1.yaml` | Rule file path. Missing files fall back to built-in defaults. |

Scoring fields:

- `hook_score`
- `clarity_score`
- `predicted_ctr_score`
- `predicted_cvr_score`
- `novelty_score`
- `risk_score`
- `final_prelaunch_score`
- `confidence`

Scores are bounded to `0..100`.

## `report-prelaunch`

Write ranking and asset card reports for a scored batch.

```bash
python -m creative_feedback_loop report-prelaunch \
  --batch-id batch_001 \
  --db ./creative_loop.sqlite \
  --out ./reports/prelaunch
```

Outputs:

- `ranking.csv`
- `ranking.md`
- `asset_cards.md`
- `asset_cards.html`

Recommendation tiers:

| Tier | Rule |
|---|---|
| `priority` | score >= 75 and risk <= 45 |
| `test` | score >= 65 |
| `revise-risk` | risk >= 60 |
| `revise` | fallback |

## `import-performance`

Import real ad delivery data.

```bash
python -m creative_feedback_loop import-performance \
  --batch-id batch_001 \
  --db ./creative_loop.sqlite \
  --csv ./ads.csv
```

Required CSV column:

- `asset_id`

Optional CSV columns:

- `platform`
- `country`
- `audience`
- `campaign_id`
- `adset_id`
- `date_start`
- `date_end`
- `spend`
- `impressions`
- `clicks`
- `installs`
- `ctr`
- `cvr`
- `cpi`
- `roi`
- `roas`
- `delivery_status`

If `ctr`, `cvr`, or `cpi` are missing, the importer derives them from impressions, clicks, installs, and spend when possible.

## `report-calibration`

Compare prelaunch score against imported performance.

```bash
python -m creative_feedback_loop report-calibration \
  --batch-id batch_001 \
  --db ./creative_loop.sqlite \
  --out ./reports/calibration.md
```

Buckets:

| Bucket | Meaning |
|---|---|
| `hit` | High predicted score and high actual performance index. |
| `misjudge` | High predicted score and low actual performance index. |
| `missed_winner` | Low predicted score and high actual performance index. |
| `correct_filter` | Low predicted score and low actual performance index. |
| `no_data` | Missing predicted score or actual performance data. |

## `run`

Run scan, extract, score, and prelaunch report in one command.

```bash
python -m creative_feedback_loop run \
  --input ./sample_batch \
  --batch-id batch_001 \
  --out ./reports \
  --db ./creative_loop.sqlite
```

The report directory is `<out>/<batch-id>`.

## `demo`

Run the bundled end-to-end sample.

```bash
python -m creative_feedback_loop demo
```

Options:

| Option | Required | Default | Effect |
|---|---:|---|---|
| `--workdir` | no | `work/demo_run` | Demo output directory. |
| `--dry-run` | no | off | Prints the planned workdir without writing. |

Safety behavior:

The demo only deletes and recreates `sample_batch` or `creative_loop.sqlite` when the workdir contains `.creative_loop_demo`. Without that marker, it refuses to overwrite user-owned files.

## Related

- [Getting started tutorial](tutorial-getting-started.md)
- [How to run a full creative feedback loop](how-to-run-feedback-loop.md)
- [Data model reference](reference-data-model.md)
