from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

from .analysis import report_calibration
from .db import init_db
from .errors import UserFacingError
from .extractor import extract_batch
from .importer import import_performance
from .paths import DEFAULT_DB, DEFAULT_RULES, FIXTURES_DIR, make_batch_id
from .reports import report_prelaunch
from .review import export_review_sheet, import_review_sheet
from .scanner import scan_batch
from .scoring import score_batch


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        result = args.func(args)
    except UserFacingError as exc:
        print(exc.render(), file=sys.stderr)
        if getattr(args, "debug", False):
            raise
        return 2
    except Exception as exc:
        if getattr(args, "debug", False):
            raise
        print(f"ERROR: 命令执行失败\nCause: {exc}\nFix: 加 --debug 查看 traceback，或检查输入文件格式。", file=sys.stderr)
        return 1
    if result is not None:
        print_summary(result)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="creative_feedback_loop", description="AIGC ad creative feedback loop CLI")
    parser.add_argument("--debug", action="store_true", help="show traceback for unexpected failures")
    sub = parser.add_subparsers(dest="command", required=True)
    dry_run_help = "preview planned work without writing database rows or reports"

    p = sub.add_parser("init", help="initialize SQLite database")
    add_db(p)
    p.add_argument("--dry-run", action="store_true", help=dry_run_help)
    p.set_defaults(func=cmd_init)

    p = sub.add_parser("scan", help="scan generated creative assets")
    add_db(p); add_batch(p); add_input(p); p.add_argument("--dry-run", action="store_true", help="show what would be scanned without writing")
    p.set_defaults(func=cmd_scan)

    p = sub.add_parser("extract", help="extract strategy tags")
    add_db(p); p.add_argument("--batch-id", required=True); p.add_argument("--dry-run", action="store_true", help=dry_run_help)
    p.set_defaults(func=cmd_extract)

    p = sub.add_parser("review", help="export human review sheet")
    add_db(p); p.add_argument("--batch-id", required=True, help="batch to export for human review"); p.add_argument("--out", required=True, help="directory for review_sheet.csv and review_sheet.md"); p.add_argument("--dry-run", action="store_true", help=dry_run_help)
    p.set_defaults(func=cmd_review)

    p = sub.add_parser("review-import", help="import human confirmed tags")
    add_db(p); p.add_argument("--csv", required=True, help="review_sheet.csv with confirmed tags"); p.add_argument("--dry-run", action="store_true", help=dry_run_help)
    p.set_defaults(func=cmd_review_import)

    p = sub.add_parser("score", help="score a batch")
    add_db(p); p.add_argument("--batch-id", required=True, help="batch to score"); p.add_argument("--rules", default=str(DEFAULT_RULES), help="YAML scoring rules file"); p.add_argument("--dry-run", action="store_true", help=dry_run_help)
    p.set_defaults(func=cmd_score)

    p = sub.add_parser("report-prelaunch", help="write ranking and asset cards")
    add_db(p); p.add_argument("--batch-id", required=True, help="scored batch to report"); p.add_argument("--out", required=True, help="directory for ranking.csv, ranking.md, and asset_cards.html"); p.add_argument("--dry-run", action="store_true", help=dry_run_help)
    p.set_defaults(func=cmd_report_prelaunch)

    p = sub.add_parser("import-performance", help="import ad performance CSV")
    add_db(p); p.add_argument("--csv", required=True, help="ad performance CSV containing asset_id"); p.add_argument("--batch-id", help="scope asset_id matching when multiple batches share IDs"); p.add_argument("--mapping-name", default="default", help="label for this import mapping"); p.add_argument("--dry-run", action="store_true", help=dry_run_help)
    p.set_defaults(func=cmd_import_performance)

    p = sub.add_parser("report-calibration", help="compare prelaunch score with real delivery")
    add_db(p); p.add_argument("--batch-id", required=True, help="batch with scores and performance data"); p.add_argument("--out", required=True, help="markdown file path for calibration report"); p.add_argument("--dry-run", action="store_true", help=dry_run_help)
    p.set_defaults(func=cmd_report_calibration)

    p = sub.add_parser("run", help="scan, extract, score, and report")
    add_db(p); add_batch(p); add_input(p); p.add_argument("--out", default="reports", help="parent directory for generated reports"); p.add_argument("--rules", default=str(DEFAULT_RULES), help="YAML scoring rules file"); p.add_argument("--dry-run", action="store_true", help=dry_run_help)
    p.set_defaults(func=cmd_run)

    p = sub.add_parser("demo", help="run bundled end-to-end sample")
    p.add_argument("--workdir", default="work/demo_run"); p.add_argument("--dry-run", action="store_true", help=dry_run_help)
    p.set_defaults(func=cmd_demo)
    return parser


def add_db(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--db", default=str(DEFAULT_DB), help=f"SQLite path, default {DEFAULT_DB}")


def add_batch(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--batch-id", help="batch id; generated from input path when omitted")


def add_input(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--input",
        required=True,
        help="directory containing batch_manifest.json, generated videos, prompts, or storyboards",
    )


def cmd_init(args) -> dict:
    if args.dry_run:
        return {"db": str(Path(args.db).expanduser()), "dry_run": True}
    init_db(args.db)
    return {"db": str(Path(args.db).expanduser()), "dry_run": False}


def cmd_scan(args) -> dict:
    if not args.dry_run:
        init_db(args.db)
    batch_id = args.batch_id or make_batch_id(args.input)
    return scan_batch(args.db, args.input, batch_id, args.dry_run)


def cmd_extract(args) -> dict:
    init_db(args.db)
    return extract_batch(args.db, args.batch_id, args.dry_run)


def cmd_review(args) -> dict:
    init_db(args.db)
    return export_review_sheet(args.db, args.batch_id, args.out, args.dry_run)


def cmd_review_import(args) -> dict:
    init_db(args.db)
    return import_review_sheet(args.db, args.csv, args.dry_run)


def cmd_score(args) -> dict:
    init_db(args.db)
    return score_batch(args.db, args.batch_id, args.rules, args.dry_run)


def cmd_report_prelaunch(args) -> dict:
    init_db(args.db)
    return report_prelaunch(args.db, args.batch_id, args.out, args.dry_run)


def cmd_import_performance(args) -> dict:
    init_db(args.db)
    return import_performance(args.db, args.csv, args.mapping_name, args.batch_id, args.dry_run)


def cmd_report_calibration(args) -> dict:
    init_db(args.db)
    return report_calibration(args.db, args.batch_id, args.out, args.dry_run)


def cmd_run(args) -> dict:
    batch_id = args.batch_id or make_batch_id(args.input)
    out = Path(args.out).expanduser().resolve() / batch_id
    if args.dry_run:
        scan = scan_batch(args.db, args.input, batch_id, True)
        return {
            "batch_id": batch_id,
            "scan": scan,
            "planned_steps": ["scan", "extract", "score", "report-prelaunch"],
            "report_out": str(out),
            "dry_run": True,
        }
    init_db(args.db)
    scan = scan_batch(args.db, args.input, batch_id, args.dry_run)
    extract = extract_batch(args.db, batch_id, args.dry_run)
    score = score_batch(args.db, batch_id, args.rules, args.dry_run)
    report = report_prelaunch(args.db, batch_id, out, args.dry_run)
    return {"batch_id": batch_id, "scan": scan, "extract": extract, "score": score, "report": report, "dry_run": args.dry_run}


def cmd_demo(args) -> dict:
    workdir = Path(args.workdir).expanduser().resolve()
    sample = workdir / "sample_batch"
    db = workdir / "creative_loop.sqlite"
    reports = workdir / "reports"
    marker = workdir / ".creative_loop_demo"
    if args.dry_run:
        return {"workdir": str(workdir), "dry_run": True}
    workdir.mkdir(parents=True, exist_ok=True)
    _prepare_demo_path(sample, marker, "sample_batch")
    _prepare_demo_path(db, marker, "creative_loop.sqlite")
    marker.write_text("managed by creative_feedback_loop demo\n", encoding="utf-8")
    shutil.copytree(FIXTURES_DIR / "sample_batch", sample)
    init_db(db)
    batch_id = "demo_batch"
    scan = scan_batch(db, sample, batch_id)
    extract = extract_batch(db, batch_id)
    review = export_review_sheet(db, batch_id, reports / "review")
    score = score_batch(db, batch_id, DEFAULT_RULES)
    prelaunch = report_prelaunch(db, batch_id, reports / "prelaunch")
    perf = import_performance(db, sample / "sample_ads.csv", "demo", batch_id)
    calibration = report_calibration(db, batch_id, reports / "calibration.md")
    return {
        "batch_id": batch_id,
        "db": str(db),
        "scan": scan,
        "extract": extract,
        "review": review,
        "score": score,
        "prelaunch": prelaunch,
        "performance": perf,
        "calibration": calibration,
    }


def _prepare_demo_path(path: Path, marker: Path, label: str) -> None:
    if not path.exists():
        return
    if not marker.exists():
        raise UserFacingError(
            "Demo 输出目录已有同名文件",
            f"{path} 已存在，但 {marker.name} 标记不存在，工具不会自动覆盖或删除。",
            f"换一个 --workdir，或手动移走 {label} 后再运行 demo。",
        )
    if path.is_dir():
        shutil.rmtree(path)
    else:
        path.unlink()


def print_summary(result: dict) -> None:
    print("OK")
    for key, value in result.items():
        print(f"{key}: {value}")
