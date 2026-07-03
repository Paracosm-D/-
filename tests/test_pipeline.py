from __future__ import annotations

import csv
import shutil
import tempfile
import unittest
from pathlib import Path

from creative_feedback_loop.cli import main
from creative_feedback_loop.analysis import report_calibration
from creative_feedback_loop.db import connect, init_db
from creative_feedback_loop.extractor import extract_batch
from creative_feedback_loop.importer import import_performance
from creative_feedback_loop.paths import FIXTURES_DIR
from creative_feedback_loop.reports import report_prelaunch
from creative_feedback_loop.review import export_review_sheet, import_review_sheet
from creative_feedback_loop.scanner import scan_batch
from creative_feedback_loop.scoring import score_batch, score_tags


class PipelineTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.sample = self.root / "sample_batch"
        shutil.copytree(FIXTURES_DIR / "sample_batch", self.sample)
        self.db = self.root / "creative_loop.sqlite"
        init_db(self.db)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_happy_path(self) -> None:
        scan = scan_batch(self.db, self.sample, "batch_001")
        self.assertEqual(scan["assets"], 3)
        self.assertEqual(scan_batch(self.db, self.sample, "batch_001")["assets"], 3)

        extract = extract_batch(self.db, "batch_001")
        self.assertEqual(extract["assets"], 3)

        review = export_review_sheet(self.db, "batch_001", self.root / "review")
        self.assertTrue(Path(review["csv"]).exists())
        with Path(review["csv"]).open("a", encoding="utf-8", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(["unknown_asset", "conflict", "clear_feedback", "urgency", "natural_late", "", "tester", "skip"])
        imported_review = import_review_sheet(self.db, review["csv"])
        self.assertEqual(imported_review["imported"], 3)

        score = score_batch(self.db, "batch_001", None)
        self.assertEqual(score["assets"], 3)

        prelaunch = report_prelaunch(self.db, "batch_001", self.root / "prelaunch")
        self.assertTrue(Path(prelaunch["ranking_csv"]).exists())
        self.assertTrue(Path(prelaunch["asset_cards_html"]).exists())

        perf = import_performance(self.db, self.sample / "sample_ads.csv", "test")
        self.assertEqual(perf["imported"], 3)
        import_performance(self.db, self.sample / "sample_ads.csv", "test")
        with connect(self.db) as conn:
            count = conn.execute("SELECT COUNT(*) AS c FROM asset_performance").fetchone()["c"]
        self.assertEqual(count, 3)

        calibration = report_calibration(self.db, "batch_001", self.root / "calibration.md")
        self.assertTrue(Path(calibration["report"]).exists())
        self.assertIn("hit", calibration["buckets"])

    def test_same_external_asset_id_across_batches_does_not_overwrite(self) -> None:
        scan_batch(self.db, self.sample, "batch_001")
        scan_batch(self.db, self.sample, "batch_002")
        with connect(self.db) as conn:
            count = conn.execute("SELECT COUNT(*) AS c FROM assets").fetchone()["c"]
            batch_001_count = conn.execute("SELECT COUNT(*) AS c FROM assets WHERE batch_id = 'batch_001'").fetchone()["c"]
            batch_002_count = conn.execute("SELECT COUNT(*) AS c FROM assets WHERE batch_id = 'batch_002'").fetchone()["c"]
        self.assertEqual(count, 6)
        self.assertEqual(batch_001_count, 3)
        self.assertEqual(batch_002_count, 3)

        ambiguous = import_performance(self.db, self.sample / "sample_ads.csv", "test")
        self.assertEqual(ambiguous["imported"], 0)
        self.assertTrue(any("ambiguous" in warning for warning in ambiguous["warnings"]))

        scoped = import_performance(self.db, self.sample / "sample_ads.csv", "test", "batch_002")
        self.assertEqual(scoped["imported"], 3)

    def test_missing_input_raises_user_error(self) -> None:
        with self.assertRaises(Exception):
            scan_batch(self.db, self.root / "missing", "batch_missing")

    def test_score_tags_bounds(self) -> None:
        score = score_tags({"opening_hook": ["conflict"], "gameplay_focus": ["clear_feedback"], "cta_style": "natural_late"})
        self.assertGreaterEqual(score["final_prelaunch_score"], 0)
        self.assertLessEqual(score["final_prelaunch_score"], 100)

    def test_invalid_performance_csv(self) -> None:
        bad = self.root / "bad.csv"
        bad.write_text("id,clicks\nx,1\n", encoding="utf-8")
        with self.assertRaises(Exception):
            import_performance(self.db, bad)

    def test_report_unknown_batch_is_user_facing_error(self) -> None:
        with self.assertRaises(Exception) as ctx:
            report_prelaunch(self.db, "missing_batch", self.root / "missing")
        self.assertIn("批次不存在", str(ctx.exception))

    def test_csv_exports_escape_formula_like_asset_ids(self) -> None:
        manifest = self.sample / "batch_manifest.json"
        manifest.write_text(
            """{
  "assets": [
    {
      "asset_id": "=HYPERLINK(\\"https://attacker.example\\",\\"click\\")",
      "generated_video_path": "videos/conflict_rescue.mp4",
      "prompt_path": "prompts/conflict_rescue_prompt.md",
      "storyboard_path": "storyboards/conflict_rescue_storyboard.md"
    }
  ]
}
""",
            encoding="utf-8",
        )
        scan_batch(self.db, self.sample, "batch_csv")
        extract_batch(self.db, "batch_csv")

        review = export_review_sheet(self.db, "batch_csv", self.root / "csv_review")
        with Path(review["csv"]).open("r", encoding="utf-8", newline="") as f:
            review_rows = list(csv.DictReader(f))
        self.assertEqual(review_rows[0]["asset_id"], "'=HYPERLINK(\"https://attacker.example\",\"click\")")
        self.assertEqual(import_review_sheet(self.db, review["csv"])["imported"], 1)

        score_batch(self.db, "batch_csv", None)
        prelaunch = report_prelaunch(self.db, "batch_csv", self.root / "csv_prelaunch")
        with Path(prelaunch["ranking_csv"]).open("r", encoding="utf-8", newline="") as f:
            ranking_rows = list(csv.DictReader(f))
        self.assertEqual(ranking_rows[0]["asset_id"], "'=HYPERLINK(\"https://attacker.example\",\"click\")")

    def test_demo_refuses_to_overwrite_unmanaged_workdir(self) -> None:
        workdir = self.root / "existing_demo"
        sample = workdir / "sample_batch"
        sample.mkdir(parents=True)
        sentinel = sample / "keep.txt"
        sentinel.write_text("do not delete", encoding="utf-8")

        exit_code = main(["demo", "--workdir", str(workdir)])

        self.assertEqual(exit_code, 2)
        self.assertEqual(sentinel.read_text(encoding="utf-8"), "do not delete")

    def test_demo_can_rerun_managed_workdir(self) -> None:
        workdir = self.root / "managed_demo"
        self.assertEqual(main(["demo", "--workdir", str(workdir)]), 0)
        stale = workdir / "sample_batch" / "stale.txt"
        stale.write_text("replace me", encoding="utf-8")

        self.assertEqual(main(["demo", "--workdir", str(workdir)]), 0)

        self.assertFalse(stale.exists())
        self.assertTrue((workdir / ".creative_loop_demo").exists())


if __name__ == "__main__":
    unittest.main()
