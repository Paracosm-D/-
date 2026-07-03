# Changelog

All notable changes to this project are documented here.

## [0.1.0.0] - 2026-07-03

### Added

- Added the first runnable Creative Feedback Loop CLI for scanning generated assets, extracting rewrite strategy tags, scoring creatives before launch, importing real ad performance, and producing calibration analysis.
- Added SQLite persistence for batches, assets, strategy extractions, human reviews, score runs, imported performance rows, and score-vs-performance reports.
- Added human handoff outputs, including review CSV/Markdown, prelaunch ranking CSV/Markdown, macaron pixel-style asset card HTML, and calibration Markdown.
- Added bundled sample data and `demo` / `run` workflows so a new user can verify the full loop locally without external services.
- Added project design, engineering, DX, and implementation documents for the AIGC creative feedback loop workflow.

### Fixed

- Protected exported CSV cells from formula injection while preserving review-sheet reimport for formula-like asset IDs.
- Prevented `demo` from deleting user-owned folders unless the workdir was previously marked as managed by the demo command.
- Ensured SQLite connections close after each managed database operation.

### Changed

- Replaced the placeholder repository README with setup, command, troubleshooting, and testing guidance for the local CLI workflow.
