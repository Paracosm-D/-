# Data model reference

Creative Feedback Loop stores all runtime state in SQLite. The default database is:

```text
~/.creative_loop/creative_loop.sqlite
```

Use `--db <path>` to choose a project-local database.

## Tables

### `batches`

One row per generated asset batch.

| Column | Type | Required | Meaning |
|---|---|---:|---|
| `id` | `TEXT PRIMARY KEY` | yes | Batch identifier. |
| `input_path` | `TEXT` | yes | Resolved input directory. |
| `created_at` | `TEXT` | yes | ISO timestamp. |
| `operator` | `TEXT` | no | Reserved for the asset maker. |
| `notes` | `TEXT` | no | Reserved notes. |

### `assets`

One row per creative asset inside a batch.

| Column | Type | Required | Meaning |
|---|---|---:|---|
| `id` | `TEXT PRIMARY KEY` | yes | Internal ID, normally `<batch_id>::<external_asset_id>`. |
| `batch_id` | `TEXT` | yes | References `batches.id`. |
| `external_asset_id` | `TEXT` | yes | Human-facing ID from manifest, file stem, or ad report. |
| `source_competitor` | `TEXT` | no | Competitor source from manifest. |
| `source_video` | `TEXT` | no | Source video identifier from manifest. |
| `generated_video_path` | `TEXT` | no | Resolved generated video path. |
| `prompt_path` | `TEXT` | no | Resolved prompt path. |
| `storyboard_path` | `TEXT` | no | Resolved storyboard path. |
| `content_hash` | `TEXT` | no | SHA-256 over available source files or path strings. |
| `created_at` | `TEXT` | yes | ISO timestamp. |
| `scan_status` | `TEXT` | yes | `ok` or `warning`. |
| `scan_warnings_json` | `TEXT` | yes | JSON array of missing fields. |

Constraint:

```text
UNIQUE(batch_id, external_asset_id)
```

This lets the same external asset ID exist in separate batches without overwriting earlier records.

### `strategy_extractions`

Draft rewrite strategy tags extracted from prompt and storyboard text.

| Column | Type | Required | Meaning |
|---|---|---:|---|
| `id` | `INTEGER PRIMARY KEY AUTOINCREMENT` | yes | Extraction row ID. |
| `asset_id` | `TEXT` | yes | References `assets.id`. |
| `extractor_version` | `TEXT` | yes | Current value: `rule-fallback-v0.1`. |
| `input_hash` | `TEXT` | yes | SHA-256 of prompt plus storyboard text. |
| `draft_tags_json` | `TEXT` | yes | Extracted tag JSON. |
| `evidence_text` | `TEXT` | no | Short evidence text used for review. |
| `confidence` | `REAL` | yes | `0.72` when text exists, `0.35` when empty. |
| `created_at` | `TEXT` | yes | ISO timestamp. |

Constraint:

```text
UNIQUE(asset_id, extractor_version, input_hash)
```

### `human_reviews`

Human-confirmed tags imported from `review_sheet.csv`.

| Column | Type | Required | Meaning |
|---|---|---:|---|
| `id` | `INTEGER PRIMARY KEY AUTOINCREMENT` | yes | Review row ID. |
| `asset_id` | `TEXT` | yes | References `assets.id`. |
| `reviewer` | `TEXT` | no | Reviewer name from CSV. |
| `confirmed_tags_json` | `TEXT` | yes | Confirmed tag JSON. |
| `notes` | `TEXT` | no | Notes from CSV. |
| `reviewed_at` | `TEXT` | yes | ISO timestamp. |

Scoring uses the latest human review when one exists. Otherwise it uses the latest strategy extraction.

### `score_runs`

One row per scoring pass.

| Column | Type | Required | Meaning |
|---|---|---:|---|
| `id` | `INTEGER PRIMARY KEY AUTOINCREMENT` | yes | Score run ID. |
| `rules_version` | `TEXT` | yes | Rule version, normally `v0.1`. |
| `rules_path` | `TEXT` | yes | Rule file path or `bundled`. |
| `created_at` | `TEXT` | yes | ISO timestamp. |
| `notes` | `TEXT` | no | Currently `score batch`. |

### `asset_scores`

Per-asset prelaunch scores from a score run.

| Column | Type | Required | Meaning |
|---|---|---:|---|
| `asset_id` | `TEXT` | yes | References `assets.id`. |
| `score_run_id` | `INTEGER` | yes | References `score_runs.id`. |
| `hook_score` | `REAL` | yes | Opening hook score. |
| `clarity_score` | `REAL` | yes | Gameplay clarity score. |
| `predicted_ctr_score` | `REAL` | yes | Front-funnel click prediction score. |
| `predicted_cvr_score` | `REAL` | yes | Conversion potential score. |
| `novelty_score` | `REAL` | yes | Novelty score. |
| `risk_score` | `REAL` | yes | Risk score. Higher is worse. |
| `final_prelaunch_score` | `REAL` | yes | Weighted score bounded to `0..100`. |
| `confidence` | `REAL` | yes | Extractor or human review confidence. |
| `score_inputs_json` | `TEXT` | yes | Tags used for scoring. |
| `score_breakdown_json` | `TEXT` | yes | Normalized scoring inputs. |
| `scored_at` | `TEXT` | yes | ISO timestamp. |

The default final score formula is:

```text
hook_score * 0.25
+ clarity_score * 0.20
+ predicted_ctr_score * 0.25
+ predicted_cvr_score * 0.20
- risk_score * 0.10
```

### `performance_imports`

One row per ad performance CSV import.

| Column | Type | Required | Meaning |
|---|---|---:|---|
| `id` | `INTEGER PRIMARY KEY AUTOINCREMENT` | yes | Import row ID. |
| `file_path` | `TEXT` | yes | Resolved CSV path. |
| `mapping_name` | `TEXT` | yes | Label for this import mapping. |
| `imported_at` | `TEXT` | yes | ISO timestamp. |
| `row_count` | `INTEGER` | yes | Count of valid imported rows. |
| `warnings_json` | `TEXT` | yes | Unknown or ambiguous asset IDs. |

### `asset_performance`

Normalized ad performance rows linked to assets.

| Column | Type | Required | Meaning |
|---|---|---:|---|
| `asset_id` | `TEXT` | yes | References `assets.id`. |
| `import_id` | `INTEGER` | yes | References `performance_imports.id`. |
| `platform` | `TEXT` | no | Ad platform. |
| `country` | `TEXT` | no | Country or region. |
| `audience` | `TEXT` | no | Audience label. |
| `campaign_id` | `TEXT` | no | Campaign ID. |
| `adset_id` | `TEXT` | no | Ad set ID. |
| `date_start` | `TEXT` | no | Start date. |
| `date_end` | `TEXT` | no | End date. |
| `spend` | `REAL` | no | Spend. |
| `impressions` | `INTEGER` | no | Impressions. |
| `clicks` | `INTEGER` | no | Clicks. |
| `installs` | `INTEGER` | no | Installs. |
| `ctr` | `REAL` | no | Click-through rate. Derived if missing. |
| `cvr` | `REAL` | no | Click-to-install rate. Derived if missing. |
| `cpi` | `REAL` | no | Cost per install. Derived if missing. |
| `roi` | `REAL` | no | ROI. |
| `roas` | `REAL` | no | ROAS. |
| `delivery_status` | `TEXT` | no | Delivery state. |
| `raw_row_json` | `TEXT` | yes | Original CSV row as JSON. |

Constraint:

```text
UNIQUE(asset_id, platform, country, audience, campaign_id, adset_id, date_start, date_end)
```

Repeated imports update matching rows instead of duplicating them.

## Input manifest

Recommended `batch_manifest.json` shape:

```json
{
  "assets": [
    {
      "asset_id": "demo_conflict_rescue",
      "source_competitor": "competitor_a",
      "source_video": "competitor_a_001",
      "generated_video_path": "videos/demo_conflict_rescue.mp4",
      "prompt_path": "prompts/demo_conflict_rescue.md",
      "storyboard_path": "storyboards/demo_conflict_rescue.md"
    }
  ]
}
```

The scanner also accepts `id`, `video`, `prompt`, and `storyboard` aliases.

## Related

- [CLI reference](reference-cli.md)
- [How to run a full creative feedback loop](how-to-run-feedback-loop.md)
- [Architecture explanation](explanation-architecture.md)
