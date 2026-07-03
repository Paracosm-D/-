from __future__ import annotations

import csv
from pathlib import Path

from .db import connect
from .errors import UserFacingError
from .util import csv_safe_row, dumps, loads, now_iso


REVIEW_COLUMNS = [
    "asset_id",
    "opening_hook",
    "gameplay_focus",
    "emotion_strategy",
    "cta_style",
    "risk_notes",
    "reviewer",
    "notes",
]


def export_review_sheet(db_path: str | Path, batch_id: str, out_dir: str | Path, dry_run: bool = False) -> dict:
    out = Path(out_dir).expanduser().resolve()
    with connect(db_path) as conn:
        rows = conn.execute(
            """
            SELECT a.id, a.external_asset_id, se.draft_tags_json, se.confidence, se.evidence_text
            FROM assets a
            LEFT JOIN strategy_extractions se ON se.id = (
              SELECT id FROM strategy_extractions
              WHERE asset_id = a.id
              ORDER BY created_at DESC, id DESC
              LIMIT 1
            )
            WHERE a.batch_id = ?
            ORDER BY a.id
            """,
            (batch_id,),
        ).fetchall()
    if dry_run:
        return {"batch_id": batch_id, "rows": len(rows), "out": str(out), "dry_run": True}

    out.mkdir(parents=True, exist_ok=True)
    csv_path = out / "review_sheet.csv"
    md_path = out / "review_sheet.md"
    with csv_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=REVIEW_COLUMNS)
        writer.writeheader()
        for row in rows:
            tags = loads(row["draft_tags_json"], {})
            writer.writerow(csv_safe_row({
                "asset_id": row["external_asset_id"],
                "opening_hook": _join(tags.get("opening_hook")),
                "gameplay_focus": _join(tags.get("gameplay_focus")),
                "emotion_strategy": _join(tags.get("emotion_strategy")),
                "cta_style": tags.get("cta_style", ""),
                "risk_notes": _join(tags.get("risk_notes")),
                "reviewer": "",
                "notes": "",
            }))
    md_path.write_text(_review_markdown(batch_id, rows), encoding="utf-8")
    return {"batch_id": batch_id, "rows": len(rows), "csv": str(csv_path), "markdown": str(md_path), "dry_run": False}


def import_review_sheet(db_path: str | Path, csv_path: str | Path, dry_run: bool = False) -> dict:
    path = Path(csv_path).expanduser().resolve()
    if not path.exists():
        raise UserFacingError("人审文件不存在", str(path), "传入 review 命令导出的 review_sheet.csv。")
    rows = _read_csv(path)
    if dry_run:
        return {"rows": len(rows), "dry_run": True}
    with connect(db_path) as conn:
        known = {r["external_asset_id"]: r["id"] for r in conn.execute("SELECT id, external_asset_id FROM assets")}
        imported = 0
        skipped = []
        for row in rows:
            asset_id = _lookup_asset_id(row.get("asset_id", "").strip(), known)
            if not asset_id or asset_id not in known:
                skipped.append(asset_id or "<empty>")
                continue
            tags = {
                "opening_hook": _split(row.get("opening_hook")),
                "gameplay_focus": _split(row.get("gameplay_focus")),
                "emotion_strategy": _split(row.get("emotion_strategy")),
                "cta_style": row.get("cta_style", "").strip() or "natural_late",
                "risk_notes": _split(row.get("risk_notes")),
                "confidence": 0.9,
            }
            conn.execute(
                """
                INSERT INTO human_reviews(asset_id, reviewer, confirmed_tags_json, notes, reviewed_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    known[asset_id],
                    row.get("reviewer", "").strip() or None,
                    dumps(tags),
                    row.get("notes", "").strip() or None,
                    now_iso(),
                ),
            )
            imported += 1
    return {"rows": len(rows), "imported": imported, "skipped": skipped, "dry_run": False}


def _review_markdown(batch_id: str, rows) -> str:
    lines = [f"# Review Sheet: {batch_id}", "", "| Asset | Confidence | Evidence |", "|---|---:|---|"]
    for row in rows:
        lines.append(f"| `{row['external_asset_id']}` | {row['confidence'] or ''} | {_cell(row['evidence_text'] or '')} |")
    return "\n".join(lines) + "\n"


def _read_csv(path: Path) -> list[dict]:
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        if not reader.fieldnames or "asset_id" not in reader.fieldnames:
            raise UserFacingError("人审 CSV 缺少 asset_id", str(path), "使用 review 命令导出的模板，或增加 asset_id 列。")
        return list(reader)


def _split(value: str | None) -> list[str]:
    if not value:
        return []
    return [item.strip() for item in value.replace("，", ",").split(",") if item.strip()]


def _join(value) -> str:
    if not value:
        return ""
    if isinstance(value, list):
        return ", ".join(str(v) for v in value)
    return str(value)


def _lookup_asset_id(value: str, known: dict[str, str]) -> str:
    if value in known:
        return value
    if value.startswith("'") and value[1:] in known:
        return value[1:]
    return value


def _cell(value: str) -> str:
    return value.replace("|", "\\|").replace("\n", " ")[:180]
