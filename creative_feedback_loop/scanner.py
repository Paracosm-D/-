from __future__ import annotations

import json
from pathlib import Path

from .db import connect
from .errors import UserFacingError
from .util import dumps, now_iso, sha256_paths

VIDEO_EXTS = {".mp4", ".mov", ".m4v", ".webm"}
TEXT_EXTS = {".md", ".txt", ".json"}


def _asset_id_from_path(path: Path) -> str:
    return path.stem.replace(" ", "_")


def _internal_asset_id(batch_id: str, external_asset_id: str) -> str:
    return f"{batch_id}::{external_asset_id}"


def _find_related(video: Path, candidates: list[Path], keywords: tuple[str, ...]) -> Path | None:
    stem = video.stem.lower()
    for path in candidates:
        name = path.name.lower()
        if video.stem.lower() in name and any(k in name for k in keywords):
            return path
    for path in candidates:
        if stem in path.stem.lower():
            return path
    return None


def discover_assets(input_dir: str | Path) -> tuple[list[dict], list[str]]:
    root = Path(input_dir).expanduser().resolve()
    if not root.exists() or not root.is_dir():
        raise UserFacingError(
            "输入目录不存在",
            f"{root} 不是可读取目录",
            "检查 --input 路径，或先运行 `python -m creative_feedback_loop demo` 查看示例。",
        )

    manifest = root / "batch_manifest.json"
    warnings: list[str] = []
    if manifest.exists():
        try:
            raw = json.loads(manifest.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise UserFacingError(
                "素材清单格式错误",
                f"{manifest} 不是有效 JSON: {exc}",
                "修复 batch_manifest.json，或移除它让工具自动扫描目录。",
            ) from exc
        assets = raw.get("assets", raw if isinstance(raw, list) else [])
        normalized = []
        for item in assets:
            video = _abs(root, item.get("generated_video_path") or item.get("video"))
            prompt = _abs(root, item.get("prompt_path") or item.get("prompt"))
            storyboard = _abs(root, item.get("storyboard_path") or item.get("storyboard"))
            asset_id = item.get("asset_id") or item.get("id") or _asset_id_from_path(Path(video or prompt or storyboard))
            normalized.append({
                "id": asset_id,
                "source_competitor": item.get("source_competitor"),
                "source_video": item.get("source_video"),
                "generated_video_path": video,
                "prompt_path": prompt,
                "storyboard_path": storyboard,
            })
        return normalized, warnings

    videos = [p for p in root.rglob("*") if p.is_file() and p.suffix.lower() in VIDEO_EXTS]
    texts = [p for p in root.rglob("*") if p.is_file() and p.suffix.lower() in TEXT_EXTS]
    if not videos and not texts:
        warnings.append("No video or text files found.")
    assets = []
    source_paths = videos or texts
    for source in source_paths:
        prompt = _find_related(source, texts, ("prompt", "提示词"))
        storyboard = _find_related(source, texts, ("storyboard", "分镜", "改写"))
        video = source if source.suffix.lower() in VIDEO_EXTS else None
        if not prompt and source.suffix.lower() in TEXT_EXTS:
            prompt = source
        assets.append({
            "id": _asset_id_from_path(source),
            "source_competitor": None,
            "source_video": None,
            "generated_video_path": str(video.resolve()) if video else None,
            "prompt_path": str(prompt.resolve()) if prompt else None,
            "storyboard_path": str(storyboard.resolve()) if storyboard else None,
        })
    return assets, warnings


def _abs(root: Path, value: str | None) -> str | None:
    if not value:
        return None
    p = Path(value)
    return str((p if p.is_absolute() else root / p).resolve())


def scan_batch(db_path: str | Path, input_dir: str | Path, batch_id: str, dry_run: bool = False) -> dict:
    assets, warnings = discover_assets(input_dir)
    if dry_run:
        return {"batch_id": batch_id, "assets": len(assets), "warnings": warnings, "dry_run": True}

    root = Path(input_dir).expanduser().resolve()
    created = now_iso()
    with connect(db_path) as conn:
        conn.execute(
            "INSERT OR IGNORE INTO batches(id, input_path, created_at) VALUES (?, ?, ?)",
            (batch_id, str(root), created),
        )
        for asset in assets:
            asset_warnings = []
            for field in ("generated_video_path", "prompt_path", "storyboard_path"):
                if not asset.get(field):
                    asset_warnings.append(f"missing {field}")
            content_hash = sha256_paths([
                asset.get("generated_video_path"),
                asset.get("prompt_path"),
                asset.get("storyboard_path"),
            ])
            stored_asset_id = _stored_asset_id(conn, batch_id, asset["id"])
            conn.execute(
                """
                INSERT INTO assets(
                    id, batch_id, external_asset_id, source_competitor, source_video, generated_video_path,
                    prompt_path, storyboard_path, content_hash, created_at, scan_status,
                    scan_warnings_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                  batch_id=excluded.batch_id,
                  external_asset_id=excluded.external_asset_id,
                  source_competitor=excluded.source_competitor,
                  source_video=excluded.source_video,
                  generated_video_path=excluded.generated_video_path,
                  prompt_path=excluded.prompt_path,
                  storyboard_path=excluded.storyboard_path,
                  content_hash=excluded.content_hash,
                  scan_status=excluded.scan_status,
                  scan_warnings_json=excluded.scan_warnings_json
                """,
                (
                    stored_asset_id, batch_id, asset["id"],
                    asset.get("source_competitor"), asset.get("source_video"),
                    asset.get("generated_video_path"), asset.get("prompt_path"), asset.get("storyboard_path"),
                    content_hash, created, "ok" if not asset_warnings else "warning", dumps(asset_warnings),
                ),
            )
    return {"batch_id": batch_id, "assets": len(assets), "warnings": warnings, "dry_run": False}


def _stored_asset_id(conn, batch_id: str, external_asset_id: str) -> str:
    row = conn.execute(
        "SELECT id FROM assets WHERE batch_id = ? AND external_asset_id = ? LIMIT 1",
        (batch_id, external_asset_id),
    ).fetchone()
    if row:
        return row["id"]
    return _internal_asset_id(batch_id, external_asset_id)
