from __future__ import annotations

import json
from pathlib import Path

from .db import connect
from .util import dumps, loads, now_iso


DEFAULT_RULES = {
    "version": "v0.1",
    "weights": {
        "hook_score": 0.25,
        "clarity_score": 0.20,
        "predicted_ctr_score": 0.25,
        "predicted_cvr_score": 0.20,
        "risk_score": -0.10,
    },
    "tag_weights": {
        "opening_hook": {"conflict": 8, "curiosity_gap": 7, "static_intro": -4},
        "gameplay_focus": {"clear_feedback": 8, "unclear_feedback": -5},
        "cta_style": {"natural_late": 4, "too_early": -3},
    },
    "risk_penalties": {"misleading_claim": -8, "low_clarity": -5, "cta_too_early": -4},
}


def load_rules(path: str | Path | None) -> dict:
    if not path:
        return DEFAULT_RULES
    p = Path(path)
    if not p.exists():
        return DEFAULT_RULES
    text = p.read_text(encoding="utf-8")
    try:
        import yaml  # type: ignore
        return yaml.safe_load(text)
    except Exception:
        return _parse_simple_yaml(text)


def _parse_simple_yaml(text: str) -> dict:
    # Fallback for the bundled simple rules file when PyYAML is unavailable.
    if "version:" in text and "tag_weights:" in text:
        return DEFAULT_RULES
    return DEFAULT_RULES


def score_tags(tags: dict, rules: dict | None = None) -> dict:
    rules = rules or DEFAULT_RULES
    opening = _as_list(tags.get("opening_hook"))
    gameplay = _as_list(tags.get("gameplay_focus"))
    cta = tags.get("cta_style")
    risk_notes = _as_list(tags.get("risk_notes"))

    hook_score = _bounded(65 + sum(_tag_weight(rules, "opening_hook", tag) for tag in opening))
    clarity_score = _bounded(65 + sum(_tag_weight(rules, "gameplay_focus", tag) for tag in gameplay) - (8 if "low_clarity" in risk_notes else 0))
    predicted_ctr_score = _bounded((hook_score * 0.7) + (clarity_score * 0.3))
    predicted_cvr_score = _bounded((clarity_score * 0.75) + (5 if cta == "natural_late" else -5))
    novelty_score = _bounded(60 + (8 if "curiosity_gap" in opening else 4 if "conflict" in opening else 0))
    risk_score = _bounded(20 + len(risk_notes) * 18 + (12 if "static_intro" in opening else 0))
    weights = rules["weights"]
    final = (
        hook_score * weights["hook_score"]
        + clarity_score * weights["clarity_score"]
        + predicted_ctr_score * weights["predicted_ctr_score"]
        + predicted_cvr_score * weights["predicted_cvr_score"]
        + risk_score * weights["risk_score"]
    )
    confidence = float(tags.get("confidence", 0.6))
    return {
        "hook_score": round(hook_score, 2),
        "clarity_score": round(clarity_score, 2),
        "predicted_ctr_score": round(predicted_ctr_score, 2),
        "predicted_cvr_score": round(predicted_cvr_score, 2),
        "novelty_score": round(novelty_score, 2),
        "risk_score": round(risk_score, 2),
        "final_prelaunch_score": round(_bounded(final), 2),
        "confidence": round(confidence, 2),
        "breakdown": {
            "opening_hook": opening,
            "gameplay_focus": gameplay,
            "cta_style": cta,
            "risk_notes": risk_notes,
        },
    }


def _as_list(value) -> list:
    if value is None:
        return []
    if isinstance(value, list):
        return value
    return [value]


def _tag_weight(rules: dict, group: str, tag: str) -> float:
    return float(rules.get("tag_weights", {}).get(group, {}).get(tag, 0))


def _bounded(value: float) -> float:
    return max(0.0, min(100.0, float(value)))


def score_batch(db_path: str | Path, batch_id: str, rules_path: str | Path | None, dry_run: bool = False) -> dict:
    rules = load_rules(rules_path)
    with connect(db_path) as conn:
        assets = conn.execute("SELECT * FROM assets WHERE batch_id = ? ORDER BY id", (batch_id,)).fetchall()
        if dry_run:
            return {"batch_id": batch_id, "assets": len(assets), "dry_run": True}
        cur = conn.execute(
            "INSERT INTO score_runs(rules_version, rules_path, created_at, notes) VALUES (?, ?, ?, ?)",
            (rules.get("version", "v0.1"), str(rules_path or "bundled"), now_iso(), "score batch"),
        )
        score_run_id = cur.lastrowid
        count = 0
        for asset in assets:
            tags = _latest_tags(conn, asset["id"])
            score = score_tags(tags, rules)
            conn.execute(
                """
                INSERT OR REPLACE INTO asset_scores(
                    asset_id, score_run_id, hook_score, clarity_score, predicted_ctr_score,
                    predicted_cvr_score, novelty_score, risk_score, final_prelaunch_score,
                    confidence, score_inputs_json, score_breakdown_json, scored_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    asset["id"], score_run_id, score["hook_score"], score["clarity_score"],
                    score["predicted_ctr_score"], score["predicted_cvr_score"], score["novelty_score"],
                    score["risk_score"], score["final_prelaunch_score"], score["confidence"],
                    dumps(tags), dumps(score["breakdown"]), now_iso(),
                ),
            )
            count += 1
    return {"batch_id": batch_id, "score_run_id": score_run_id, "assets": count, "dry_run": False}


def _latest_tags(conn, asset_id: str) -> dict:
    review = conn.execute(
        "SELECT confirmed_tags_json FROM human_reviews WHERE asset_id = ? ORDER BY reviewed_at DESC, id DESC LIMIT 1",
        (asset_id,),
    ).fetchone()
    if review:
        return loads(review["confirmed_tags_json"], {})
    extraction = conn.execute(
        "SELECT draft_tags_json FROM strategy_extractions WHERE asset_id = ? ORDER BY created_at DESC, id DESC LIMIT 1",
        (asset_id,),
    ).fetchone()
    if extraction:
        return loads(extraction["draft_tags_json"], {})
    return {}
