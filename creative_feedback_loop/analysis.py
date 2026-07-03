from __future__ import annotations

from pathlib import Path

from .db import connect
from .errors import UserFacingError


def report_calibration(db_path: str | Path, batch_id: str, out_path: str | Path, dry_run: bool = False) -> dict:
    out = Path(out_path).expanduser().resolve()
    rows = _calibration_rows(db_path, batch_id)
    if not rows:
        raise UserFacingError(
            "批次不存在或没有素材",
            f"数据库里没有可校准的 batch_id={batch_id}",
            "先运行 demo 或 `run --input <dir>`，再导入真实投放 CSV。",
        )
    buckets = {"hit": 0, "misjudge": 0, "missed_winner": 0, "correct_filter": 0, "no_data": 0}
    for row in rows:
        buckets[row["bucket"]] += 1
    if dry_run:
        return {"batch_id": batch_id, "assets": len(rows), "buckets": buckets, "out": str(out), "dry_run": True}
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(_markdown(batch_id, rows, buckets), encoding="utf-8")
    return {"batch_id": batch_id, "assets": len(rows), "buckets": buckets, "report": str(out), "dry_run": False}


def _calibration_rows(db_path: str | Path, batch_id: str) -> list[dict]:
    with connect(db_path) as conn:
        rows = conn.execute(
            """
            SELECT a.external_asset_id AS asset_id,
                   s.final_prelaunch_score,
                   s.confidence,
                   AVG(p.ctr) AS ctr,
                   AVG(p.cvr) AS cvr,
                   AVG(p.cpi) AS cpi,
                   SUM(COALESCE(p.spend, 0)) AS spend,
                   SUM(COALESCE(p.installs, 0)) AS installs
            FROM assets a
            LEFT JOIN asset_scores s ON s.id = (
              SELECT id FROM asset_scores
              WHERE asset_id = a.id
              ORDER BY scored_at DESC, id DESC
              LIMIT 1
            )
            LEFT JOIN asset_performance p ON p.asset_id = a.id
            WHERE a.batch_id = ?
            GROUP BY a.id
            ORDER BY s.final_prelaunch_score DESC, a.id
            """,
            (batch_id,),
        ).fetchall()
    result = []
    for row in rows:
        item = dict(row)
        item["performance_index"] = _performance_index(item)
        item["bucket"] = _bucket(item.get("final_prelaunch_score"), item.get("performance_index"))
        item["action"] = _action(item["bucket"])
        result.append(item)
    return result


def _performance_index(row: dict) -> float | None:
    if row.get("ctr") is None and row.get("cvr") is None and row.get("cpi") is None:
        return None
    ctr_score = min(100.0, (row.get("ctr") or 0.0) * 2000.0)
    cvr_score = min(100.0, (row.get("cvr") or 0.0) * 500.0)
    cpi = row.get("cpi")
    cpi_score = 50.0 if cpi is None else max(0.0, min(100.0, 100.0 - cpi * 12.0))
    return round(ctr_score * 0.45 + cvr_score * 0.35 + cpi_score * 0.20, 2)


def _bucket(predicted: float | None, actual: float | None) -> str:
    if predicted is None or actual is None:
        return "no_data"
    high_pred = predicted >= 70
    high_actual = actual >= 65
    if high_pred and high_actual:
        return "hit"
    if high_pred and not high_actual:
        return "misjudge"
    if not high_pred and high_actual:
        return "missed_winner"
    return "correct_filter"


def _action(bucket: str) -> str:
    return {
        "hit": "keep and scale similar strategy",
        "misjudge": "tighten risk and clarity weights",
        "missed_winner": "inspect hidden winning tag and add positive weight",
        "correct_filter": "keep filter logic",
        "no_data": "wait for delivery data",
    }[bucket]


def _markdown(batch_id: str, rows: list[dict], buckets: dict) -> str:
    lines = [
        f"# Calibration Report: {batch_id}",
        "",
        "## Summary",
        "",
    ]
    for key in ("hit", "misjudge", "missed_winner", "correct_filter", "no_data"):
        lines.append(f"- {key}: {buckets[key]}")
    lines += [
        "",
        "## Assets",
        "",
        "| Asset | Predicted | Actual Index | Bucket | Action |",
        "|---|---:|---:|---|---|",
    ]
    for row in rows:
        predicted = _fmt(row.get("final_prelaunch_score"))
        actual = _fmt(row.get("performance_index"))
        lines.append(f"| `{row['asset_id']}` | {predicted} | {actual} | {row['bucket']} | {row['action']} |")
    return "\n".join(lines) + "\n"


def _fmt(value) -> str:
    return "-" if value is None else f"{float(value):.2f}"
