from __future__ import annotations

import csv
from pathlib import Path

from .db import connect
from .errors import UserFacingError
from .util import csv_safe_row, loads


def report_prelaunch(db_path: str | Path, batch_id: str, out_dir: str | Path, dry_run: bool = False) -> dict:
    out = Path(out_dir).expanduser().resolve()
    rows = _ranking_rows(db_path, batch_id)
    if not rows:
        _ensure_batch_has_scores(db_path, batch_id)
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
        writer.writerows([csv_safe_row({key: row[key] for key in columns}) for row in rows])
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


def _ensure_batch_has_scores(db_path: str | Path, batch_id: str) -> None:
    with connect(db_path) as conn:
        batch = conn.execute("SELECT id FROM batches WHERE id = ?", (batch_id,)).fetchone()
        if not batch:
            raise UserFacingError(
                "批次不存在",
                f"数据库里没有 batch_id={batch_id}",
                "先运行 `python -m creative_feedback_loop run --input <dir>`，或用 demo 输出里的 batch_id。",
            )
        scored = conn.execute(
            """
            SELECT COUNT(*) AS count
            FROM assets a
            JOIN asset_scores s ON s.asset_id = a.id
            WHERE a.batch_id = ?
            """,
            (batch_id,),
        ).fetchone()["count"]
    if scored == 0:
        raise UserFacingError(
            "批次还没有评分结果",
            f"batch_id={batch_id} 已存在，但没有可报告的 asset_scores",
            "先运行 `extract` 和 `score`，或直接运行 `python -m creative_feedback_loop run --input <dir>`。",
        )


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
        recommendation = str(row["recommendation"])
        tier_class = recommendation.replace("-", "_")
        cards.append(f"""
        <article class="card">
          <header class="card__head">
            <span class="rank">#{row['rank']}</span>
            <span class="tier tier--{tier_class}">{_esc(recommendation)}</span>
          </header>
          <h2>{_esc(row['asset_id'])}</h2>
          <div class="score-row">
            <span class="score">{row['final_prelaunch_score']:.1f}</span>
            <span class="score-label">prelaunch</span>
          </div>
          <dl class="signals">
            <div><dt>Opening</dt><dd>{_esc(_join(tags.get('opening_hook')))}</dd></div>
            <div><dt>Gameplay</dt><dd>{_esc(_join(tags.get('gameplay_focus')))}</dd></div>
            <div><dt>Risk</dt><dd>{_esc(_join(tags.get('risk_notes')) or 'none')}</dd></div>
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
    :root {{
      --stage:#050505;
      --surface:#fffdf9;
      --surface-alt:#fff1f8;
      --ink:#171217;
      --muted:#6f6270;
      --pink:#ff9ed8;
      --hot:#ff5f93;
      --mint:#8eeccb;
      --custard:#ffe38a;
      --lavender:#b8a7ff;
      --border:#111;
    }}
    * {{ box-sizing:border-box; }}
    body {{
      margin:0;
      background:var(--stage);
      color:var(--ink);
      font-family:"Source Sans 3","Noto Sans SC",sans-serif;
    }}
    .stage {{
      width:min(1180px,100%);
      margin:0 auto;
      padding:40px 18px 64px;
      overflow:hidden;
    }}
    h1 {{
      color:var(--pink);
      font-family:"Pixelify Sans","DotGothic16",monospace;
      font-size:clamp(42px,8vw,96px);
      line-height:.9;
      letter-spacing:0;
      margin:0 0 24px;
      text-shadow:0 5px 0 rgba(255,95,147,.45);
    }}
    .grid {{
      display:grid;
      grid-template-columns:repeat(auto-fit,minmax(min(100%,280px),1fr));
      gap:18px;
      align-items:stretch;
    }}
    .card {{
      min-width:0;
      background:var(--surface);
      border:3px solid var(--border);
      border-radius:10px;
      box-shadow:8px 8px 0 var(--pink);
      padding:16px;
    }}
    .card__head {{
      display:flex;
      align-items:center;
      justify-content:space-between;
      gap:12px;
      margin-bottom:10px;
    }}
    .rank {{
      color:#129c9a;
      font-family:"JetBrains Mono",monospace;
      font-weight:800;
      font-size:14px;
    }}
    .tier {{
      min-height:28px;
      display:inline-flex;
      align-items:center;
      border:2px solid var(--border);
      border-radius:999px;
      padding:2px 10px;
      font-size:12px;
      font-weight:800;
      text-transform:uppercase;
    }}
    .tier--priority {{ background:var(--mint); }}
    .tier--test {{ background:var(--custard); }}
    .tier--revise {{ background:var(--lavender); }}
    .tier--revise_risk {{ background:var(--hot); color:#fff; }}
    h2 {{
      margin:0 0 14px;
      font-size:18px;
      line-height:1.2;
      font-weight:800;
      overflow-wrap:anywhere;
    }}
    .score-row {{
      display:flex;
      align-items:flex-end;
      gap:10px;
      margin-bottom:16px;
    }}
    .score {{
      font-family:"JetBrains Mono",monospace;
      font-size:44px;
      line-height:.9;
      font-weight:900;
      color:#f72585;
      font-variant-numeric:tabular-nums;
    }}
    .score-label {{
      color:var(--muted);
      font-size:12px;
      font-weight:700;
      padding-bottom:3px;
      text-transform:uppercase;
    }}
    .signals {{
      display:grid;
      gap:10px;
      margin:0;
    }}
    .signals div {{
      background:var(--surface-alt);
      border:2px solid rgba(17,17,17,.12);
      border-radius:8px;
      padding:8px 10px;
    }}
    dt {{
      font-size:12px;
      line-height:1.2;
      font-weight:800;
      color:var(--ink);
      margin:0 0 3px;
    }}
    dd {{
      margin:0;
      color:var(--muted);
      font-size:14px;
      line-height:1.25;
      overflow-wrap:anywhere;
    }}
    @media (max-width: 520px) {{
      .stage {{ padding:28px 14px 48px; }}
      h1 {{ font-size:clamp(42px,17vw,70px); }}
      .card {{ box-shadow:6px 6px 0 var(--pink); }}
    }}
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
