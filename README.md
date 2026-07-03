# Creative Feedback Loop

本项目是一个本地可执行的 AIGC 投放素材反馈闭环工具。它把批量生成素材、改写策略记录、预投放评分、投放结果导入、误差分析和评分体系迭代连接起来。

## Quick Start

```bash
python -m creative_feedback_loop demo
```

Demo 会使用内置样例完成：

1. 扫描素材
2. 提取改写策略标签
3. 导出人审表
4. 预投放评分
5. 生成排序和素材卡
6. 导入真实投放 CSV
7. 输出校准报告

成功后看输出里的路径，最有用的是：

- `reports/prelaunch/ranking.csv`：给投放同学看的排序表。
- `reports/prelaunch/asset_cards.html`：可视化素材卡。
- `reports/review/review_sheet.csv`：人工确认标签用的表。
- `reports/calibration.md`：预估分和真实投放结果的误差复盘。

## Documentation

- [Getting started tutorial](docs/tutorial-getting-started.md)：从 demo 到完整校准报告的第一条可运行闭环。
- [How to run a full creative feedback loop](docs/how-to-run-feedback-loop.md)：处理真实生成批次、人工确认、导入投放数据、生成校准报告。
- [CLI reference](docs/reference-cli.md)：所有命令、参数、输出和失败处理。
- [Data model reference](docs/reference-data-model.md)：SQLite 表、字段、约束和输入 CSV/manifest 格式。
- [Architecture explanation](docs/explanation-architecture.md)：为什么 MVP 用本地 CLI、SQLite、规则抽取和文件报告。

## Run Your Batch

```bash
python -m creative_feedback_loop run --input /path/to/generated-assets --out ./reports
```

输入目录可以包含 `batch_manifest.json`，推荐格式见 `creative_feedback_loop/fixtures/sample_batch/batch_manifest.json`。没有 manifest 时，工具会递归扫描视频和文本文件。

## Main Commands

```bash
python -m creative_feedback_loop init
python -m creative_feedback_loop scan --input ./sample --batch-id batch_001
python -m creative_feedback_loop extract --batch-id batch_001
python -m creative_feedback_loop review --batch-id batch_001 --out ./reports/review
python -m creative_feedback_loop review-import --csv ./reports/review/review_sheet.csv
python -m creative_feedback_loop score --batch-id batch_001
python -m creative_feedback_loop report-prelaunch --batch-id batch_001 --out ./reports/prelaunch
python -m creative_feedback_loop import-performance --batch-id batch_001 --csv ./ads.csv
python -m creative_feedback_loop report-calibration --batch-id batch_001 --out ./reports/calibration.md
```

所有会写入数据库或报告的命令都支持 `--dry-run`。默认数据库在 `~/.creative_loop/creative_loop.sqlite`，可用 `--db ./creative_loop.sqlite` 改到项目目录。

## Common Fixes

- `ERROR: 输入目录不存在`：检查 `--input` 是目录，不是单个文件。
- `ERROR: 批次不存在`：先运行 `run --input <dir>`，或复制 demo 输出里的 `batch_id`。
- `ambiguous asset_id`：多个 batch 里有同名素材，导入投放数据时加 `--batch-id <id>`。

## Tests

```bash
python -m unittest
```

## Current Limits

- 目前抽取是规则兜底，不调用外部 LLM。
- Demo 视频是占位文件，工具只记录素材路径，不做视频内容识别。
- 校准报告使用轻量启发式 performance index，后续可替换为学习型模型。
