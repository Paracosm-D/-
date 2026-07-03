# Architecture explanation

Creative Feedback Loop is a local-first CLI because the first useful version needs trust, speed, and recoverability more than a server. The operator already has generated files on disk. SQLite and static reports let the workflow run without cloud credentials, platform permissions, or a web deployment.

## The problem

AIGC asset production creates a lot of local evidence: videos, prompts, storyboards, rewrite notes, reviewer corrections, and later ad performance CSVs. Without a shared structure, the team can ship a batch but lose the reason why one creative won and another failed.

The common failure modes are concrete:

- A strong asset is remembered as "that one good video" instead of a repeatable strategy.
- A low-performing rewrite pattern appears again because the feedback never reaches the next batch.
- Prelaunch scores and delivery results live in different files, so the scoring system cannot be calibrated.
- Human review fixes are informal, so the next scoring run still uses stale machine tags.

## The approach

The project turns the workflow into a durable local pipeline:

```text
input folder
  videos / prompts / storyboards / manifest
        |
        v
scan_batch
  batches + assets
        |
        v
extract_batch
  strategy_extractions
        |
        v
review / review-import
  human_reviews
        |
        v
score_batch
  score_runs + asset_scores
        |
        v
report_prelaunch
  ranking.csv + ranking.md + asset_cards.md + asset_cards.html
        |
        v
import_performance
  performance_imports + asset_performance
        |
        v
report_calibration
  calibration.md
```

Each stage writes explicit state. Reports can be regenerated. Performance imports can be repeated. A batch can be scored first with draft tags, then scored again after human review.

## Why SQLite

SQLite matches the MVP shape:

- It is local and needs no service.
- It supports relational joins between assets, scores, reviews, and performance rows.
- It gives enough uniqueness constraints to avoid overwriting same-named assets across batches.
- It keeps the output portable for later analysis.

The trade-off is collaboration. Two operators do not get a shared multi-user database by default. That is acceptable for this MVP because the first loop is one operator handing files to delivery teammates.

## Why rule-based extraction and scoring

The extractor is intentionally a fallback rule engine in v0.1. It looks for keywords in prompt and storyboard text and writes structured tags with confidence.

This keeps the first loop runnable:

- No LLM credentials.
- No network dependency.
- Deterministic tests.
- Easy human correction through `review_sheet.csv`.

The trade-off is accuracy. Rules will miss subtle creative intent. The design handles that by making human review a first-class table and making scoring prefer `human_reviews` over `strategy_extractions`.

## Why external and internal asset IDs are separate

Ad reports use human-facing IDs like `demo_conflict_rescue`. Different batches can reuse the same external ID. The database stores assets internally as:

```text
<batch_id>::<external_asset_id>
```

This prevents a later batch from overwriting an earlier batch. Importing performance data without `--batch-id` can become ambiguous, so the importer warns and skips ambiguous rows instead of guessing.

## Why reports are files

The handoff target is an internal ad delivery workflow, not a web app. CSV, Markdown, and static HTML are practical:

- `ranking.csv` works in spreadsheets.
- `ranking.md` and `calibration.md` work in GitHub and chat.
- `asset_cards.html` gives a readable visual handoff without a server.

The trade-off is interactivity. There is no live dashboard yet. That is deliberate. The MVP proves the data loop before adding a web surface.

## Safety decisions

The project includes a few guardrails that matter for internal tools:

- CSV exports escape formula-like strings with a leading `'` to prevent spreadsheet formula execution.
- `demo` refuses to overwrite an existing workdir unless `.creative_loop_demo` marks it as managed by the tool.
- SQLite connections close after managed operations.
- User-facing errors print `ERROR`, `Cause`, and `Fix` instead of raw tracebacks. `--debug` is available when a developer needs the traceback.

## What changes later

The current architecture leaves room for the next stages:

- Replace rule extraction with an LLM or multimodal extractor while keeping the same `strategy_extractions` table.
- Add learned calibration by updating rule weights from `asset_performance`.
- Add country, audience, or channel-specific scoring runs.
- Add a web UI once the file-based loop has proven useful.

For the current command surface, read [CLI reference](reference-cli.md). For the schema, read [Data model reference](reference-data-model.md).
