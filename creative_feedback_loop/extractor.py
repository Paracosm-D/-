from __future__ import annotations

from pathlib import Path

from .db import connect
from .util import dumps, now_iso, read_text_safe, sha256_text

EXTRACTOR_VERSION = "rule-fallback-v0.1"


TAG_RULES = {
    "opening_hook": {
        "conflict": ["冲突", "失败", "反击", "危机", "输掉", "救"],
        "curiosity_gap": ["为什么", "竟然", "秘密", "反转", "差一点"],
        "static_intro": ["静态", "站立", "展示角色", "角色展示"],
    },
    "gameplay_focus": {
        "clear_feedback": ["反馈", "胜利", "升级", "消除", "奖励", "结果"],
        "unclear_feedback": ["不清", "模糊", "看不懂", "弱化玩法"],
    },
    "cta_style": {
        "natural_late": ["最后", "结尾", "12秒", "后置"],
        "too_early": ["过早", "第3秒", "开头cta", "提前cta"],
    },
    "emotion_strategy": {
        "urgency": ["紧急", "快", "倒计时", "马上"],
        "relief": ["解压", "治愈", "爽", "放松"],
    },
}


def _pick_tags(text: str, group: str) -> list[str]:
    found = []
    lower = text.lower()
    for tag, needles in TAG_RULES[group].items():
        if any(needle.lower() in lower for needle in needles):
            found.append(tag)
    return found


def extract_for_asset(prompt_text: str, storyboard_text: str) -> dict:
    text = "\n".join([prompt_text, storyboard_text]).strip()
    opening = _pick_tags(text, "opening_hook") or ["curiosity_gap"]
    gameplay = _pick_tags(text, "gameplay_focus") or ["clear_feedback"]
    cta = _pick_tags(text, "cta_style") or ["natural_late"]
    emotion = _pick_tags(text, "emotion_strategy") or ["urgency"]
    risk_notes = []
    if "static_intro" in opening:
        risk_notes.append("low_hook_energy")
    if "unclear_feedback" in gameplay:
        risk_notes.append("low_clarity")
    if "too_early" in cta:
        risk_notes.append("cta_too_early")
    confidence = 0.72 if text else 0.35
    return {
        "rewrite_goal": "improve_front_funnel_performance",
        "opening_hook": opening,
        "emotion_strategy": emotion,
        "character_focus": ["hero_closeup"] if "角色" in text else [],
        "gameplay_focus": gameplay,
        "selling_point": ["easy_win"] if "容易" in text or "简单" in text else [],
        "pace_level": "fast" if any(word in text for word in ["快", "紧急", "倒计时"]) else "medium",
        "visual_density": "medium",
        "cta_style": cta[0],
        "risk_notes": risk_notes,
        "evidence": {
            "opening_hook": _evidence(text, opening[0]),
            "gameplay_focus": _evidence(text, gameplay[0]),
        },
        "confidence": confidence,
    }


def _evidence(text: str, tag: str) -> str:
    for line in text.splitlines():
        if line.strip():
            return line.strip()[:120]
    return f"rule fallback inferred {tag}"


def extract_batch(db_path: str | Path, batch_id: str, dry_run: bool = False) -> dict:
    with connect(db_path) as conn:
        assets = conn.execute("SELECT * FROM assets WHERE batch_id = ? ORDER BY id", (batch_id,)).fetchall()
        if dry_run:
            return {"batch_id": batch_id, "assets": len(assets), "dry_run": True}
        count = 0
        for asset in assets:
            prompt = read_text_safe(asset["prompt_path"])
            storyboard = read_text_safe(asset["storyboard_path"])
            tags = extract_for_asset(prompt, storyboard)
            input_hash = sha256_text(prompt + "\n" + storyboard)
            evidence = "; ".join(v for v in tags.get("evidence", {}).values() if v)
            conn.execute(
                """
                INSERT OR IGNORE INTO strategy_extractions(
                    asset_id, extractor_version, input_hash, draft_tags_json,
                    evidence_text, confidence, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (asset["id"], EXTRACTOR_VERSION, input_hash, dumps(tags), evidence, tags["confidence"], now_iso()),
            )
            count += 1
    return {"batch_id": batch_id, "assets": count, "dry_run": False}
