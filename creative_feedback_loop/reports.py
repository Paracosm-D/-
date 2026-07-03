from __future__ import annotations

import csv
from pathlib import Path

from .db import connect
from .util import loads


def report_prelaunch(db_path: str | Path, batch_id: str, out_dir: str | Path, dry_run: bool = False) -> dict:
    out = Path(out_dir).expanduser().resolve()
    rows = _ranking_rows(db_path, batch_id)
    if dry_run:
        return {"batch_id": batch_id, "assets": len(rows), "out": str(out), "dry_run": True}

    out.mkdir(parents=True, exist_ok=True)
    ranking_csv = out / "ranking.csv"
    ranking_md = out / "ranking.md"
    cards_md = out / "asset_cards.md"
    cards_html = out / "asset_cards.html"

    columns = [
        "rank", "asset_id", "final_prelaunch_score", "confidence", "hook_score",
        "clarity_score", "predicted_ctr_score", "predicted_cvr_score", "risk_score",
        "recommendation",
    ]
    with ranking_csv.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=columns)
        writer.writeheader()
        writer.writerows([{key: row[key] for key in columns} for row in rows])
    ranking_md.write_text(_ranking_markdown(batch_id, rows), encoding="utf-8")
    cards_md.write_text(_cards_markdown(batch_id, rows), encoding="utf-8")
    cards_html.write_text(_cards_html(batch_id, rows), encoding="utf-8")
    return {
        "batch_id": batch_id,
        "assets": len(rows),
        "ranking_csv": str(ranking_csv),
        "ranking_md": str(ranking_md),
        "asset_cards_md": str(cards_md),
        "asset_cards_html": str(cards_html),
        "dry_run": False,
    }


def _ranking_rows(db_path: str | Path, batch_id: str) -> list[dict]:
    with connect(db_path) as conn:
        rows = conn.execute(
            """
            SELECT a.external_asset_id AS asset_id, a.generated_video_path, a.prompt_path, a.storyboard_path,
                   s.hook_score, s.clarity_score, s.predicted_ctr_score, s.predicted_cvr_score,
                   s.novelty_score, s.risk_score, s.final_prelaunch_score, s.confidence,
                   s.score_inputs_json, s.score_breakdown_json
            FROM assets a
            JOIN asset_scores s ON s.id = (
              SELECT id FROM asset_scores
              WHERE asset_id = a.id
              ORDER BY scored_at DESC, id DESC
              LIMIT 1
            )
            WHERE a.batch_id = ?
            ORDER BY s.final_prelaunch_score DESC, s.confidence DESC, a.id
            """,
            (batch_id,),
        ).fetchall()
    result = []
    for idx, row in enumerate(rows, start=1):
        data = dict(row)
        data["rank"] = idx
        data["recommendation"] = _recommendation(data["final_prelaunch_score"], data["risk_score"])
        data["tags"] = loads(data.get("score_inputs_json"), {})
        data["breakdown"] = loads(data.get("score_breakdown_json"), {})
        result.append(data)
    return result


def _recommendation(score: float, risk: float) -> str:
    if score >= 75 and risk <= 45:
        return "priority"
    if score >= 65:
        return "test"
    if risk >= 60:
        return "revise-risk"
    return "revise"


def _ranking_markdown(batch_id: str, rows: list[dict]) -> str:
    lines = [
        f"# Prelaunch Ranking: {batch_id}",
        "",
        "| Rank | Asset | Score | Confidence | Risk | Action |",
        "|---:|---|---:|---:|---:|---|",
    ]
    for row in rows:
        lines.append(
            f"| {row['rank']} | `{row['asset_id']}` | {row['final_prelaunch_score']:.2f} | "
            f"{row['confidence']:.2f} | {row['risk_score']:.2f} | {row['recommendation']} |"
        )
    if not rows:
        lines.append("| - | No scored assets | - | - | - | Run scan/extract/score first |")
    return "\n".join(lines) + "\n"


def _cards_markdown(batch_id: str, rows: list[dict]) -> str:
    lines = [f"# Asset Cards: {batch_id}", ""]
    for row in rows:
        tags = row.get("tags") or {}
        lines += [
            f"## #{row['rank']} {row['asset_id']}",
            "",
            f"- Score: {row['final_prelaunch_score']:.2f}",
            f"- Recommendation: {row['recommendation']}",
            f"- Opening: {_join(tags.get('opening_hook'))}",
            f"- Gameplay: {_join(tags.get('gameplay_focus'))}",
            f"- Emotion: {_join(tags.get('emotion_strategy'))}",
            f"- Risk: {_join(tags.get('risk_notes')) or 'none'}",
            f"- Video: {row.get('generated_video_path') or ''}",
            "",
        ]
    return "\n".join(lines) + "\n"


def _cards_html(batch_id: str, rows: list[dict]) -> str:
    cards = []
    for row in rows:
        tags = row.get("tags") or {}
        cards.append(f"""
        <article class="card">
          <div class="rank">#{row['rank']}</div>
          <h2>{_esc(row['asset_id'])}</h2>
          <div class="score">{row['final_prelaunch_score']:.1f}</div>
          <p>{_esc(row['recommendation'])}</p>
          <dl>
            <dt>Opening</dt><dd>{_esc(_join(tags.get('opening_hook')))}</dd>
            <dt>Gameplay</dt><dd>{_esc(_join(tags.get('gameplay_focus')))}</dd>
            <dt>Risk</dt><dd>{_esc(_join(tags.get('risk_notes')) or 'none')}</dd>
          </dl>
        </article>
        """)
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>CREATIVE LOOP - {batch_id}</title>
  <style>
    body {{ margin:0; background:#050505; color:#171014; font-family: Inter, Arial, sans-serif; }}
    .stage {{ max-width:1120px; margin:0 auto; padding:42px 20px 64px; }}
    h1 {{ color:#ff7bc8; font-family: monospace; font-size:clamp(34px,7vw,82px); letter-spacing:0; margin:0 0 28px; }}
    .grid {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(240px,1fr)); gap:16px; }}
    .card {{ background:#fff8fd; border:3px solid #111; border-radius:8px; box-shadow:8px 8px 0 #ff9ed6; padding:18px; }}
    .rank {{ color:#17bebb; font-weight:800; }}
    h2 {{ font-size:18px; overflow-wrap:anywhere; }}
    .score {{ font-size:42px; font-weight:900; color:#f72585; }}
    dt {{ font-weight:800; margin-top:10px; }}
    dd {{ margin:2px 0 0; color:#514650; }}
  </style>
</head>
<body><main class="stage"><h1>CREATIVE LOOP</h1><section class="grid">{''.join(cards)}</section></main></body>
</html>
"""


def _join(value) -> str:
    if not value:
        return ""
    if isinstance(value, list):
        return ", ".join(str(v) for v in value)
    return str(value)


def _esc(value: str) -> str:
    return str(value).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
