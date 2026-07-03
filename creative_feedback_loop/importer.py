from __future__ import annotations

import csv
from pathlib import Path

from .db import connect
from .errors import UserFacingError
from .util import dumps, now_iso


PERFORMANCE_FIELDS = [
    "asset_id", "platform", "country", "audience", "campaign_id", "adset_id",
    "date_start", "date_end", "spend", "impressions", "clicks", "installs",
    "ctr", "cvr", "cpi", "roi", "roas", "delivery_status",
]


def import_performance(
    db_path: str | Path,
    csv_path: str | Path,
    mapping_name: str = "default",
    batch_id: str | None = None,
    dry_run: bool = False,
) -> dict:
    path = Path(csv_path).expanduser().resolve()
    rows = _load_rows(path)
    warnings = []
    normalized = []
    for idx, row in enumerate(rows, start=2):
        asset_id = row.get("asset_id", "").strip()
        if not asset_id:
            warnings.append(f"row {idx}: missing asset_id")
            continue
        item = _normalize(row)
        normalized.append(item)
    if dry_run:
        return {"rows": len(rows), "valid_rows": len(normalized), "warnings": warnings, "dry_run": True}

    with connect(db_path) as conn:
        asset_lookup = _asset_lookup(conn, batch_id)
        valid = []
        for item in normalized:
            matches = asset_lookup.get(item["asset_id"], [])
            if not matches:
                warnings.append(f"unknown asset_id: {item['asset_id']}")
                continue
            if len(matches) > 1:
                warnings.append(f"ambiguous asset_id: {item['asset_id']} (pass --batch-id)")
                continue
            item = dict(item)
            item["external_asset_id"] = item["asset_id"]
            item["asset_id"] = matches[0]
            valid.append(item)
        cur = conn.execute(
            "INSERT INTO performance_imports(file_path, mapping_name, imported_at, row_count, warnings_json) VALUES (?, ?, ?, ?, ?)",
            (str(path), mapping_name, now_iso(), len(valid), dumps(warnings)),
        )
        import_id = cur.lastrowid
        for item in valid:
            conn.execute(
                """
                INSERT INTO asset_performance(
                  asset_id, import_id, platform, country, audience, campaign_id, adset_id,
                  date_start, date_end, spend, impressions, clicks, installs, ctr, cvr, cpi,
                  roi, roas, delivery_status, raw_row_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(asset_id, platform, country, audience, campaign_id, adset_id, date_start, date_end)
                DO UPDATE SET
                  import_id=excluded.import_id,
                  spend=excluded.spend,
                  impressions=excluded.impressions,
                  clicks=excluded.clicks,
                  installs=excluded.installs,
                  ctr=excluded.ctr,
                  cvr=excluded.cvr,
                  cpi=excluded.cpi,
                  roi=excluded.roi,
                  roas=excluded.roas,
                  delivery_status=excluded.delivery_status,
                  raw_row_json=excluded.raw_row_json
                """,
                (item["asset_id"], import_id) + tuple(item.get(field) for field in PERFORMANCE_FIELDS[1:]) + (dumps(item["raw"]),),
            )
    return {"rows": len(rows), "imported": len(valid), "warnings": warnings, "import_id": import_id, "dry_run": False}


def _asset_lookup(conn, batch_id: str | None) -> dict[str, list[str]]:
    if batch_id:
        rows = conn.execute(
            "SELECT id, external_asset_id FROM assets WHERE batch_id = ?",
            (batch_id,),
        ).fetchall()
    else:
        rows = conn.execute("SELECT id, external_asset_id FROM assets").fetchall()
    lookup: dict[str, list[str]] = {}
    for row in rows:
        lookup.setdefault(row["external_asset_id"], []).append(row["id"])
    return lookup


def _load_rows(path: Path) -> list[dict]:
    if not path.exists():
        raise UserFacingError("投放数据 CSV 不存在", str(path), "检查 --csv 路径。")
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        if not reader.fieldnames or "asset_id" not in reader.fieldnames:
            raise UserFacingError("投放数据缺少 asset_id", str(path), "CSV 必须包含 asset_id 列，用来关联素材。")
        return list(reader)


def _normalize(row: dict) -> dict:
    impressions = _int(row.get("impressions"))
    clicks = _int(row.get("clicks"))
    installs = _int(row.get("installs"))
    spend = _float(row.get("spend"))
    ctr = _float(row.get("ctr"))
    cvr = _float(row.get("cvr"))
    cpi = _float(row.get("cpi"))
    if ctr is None and impressions and clicks is not None:
        ctr = clicks / impressions
    if cvr is None and clicks and installs is not None:
        cvr = installs / clicks
    if cpi is None and installs and spend is not None:
        cpi = spend / installs
    return {
        "asset_id": row.get("asset_id", "").strip(),
        "platform": _key(row.get("platform")),
        "country": _key(row.get("country")),
        "audience": _key(row.get("audience")),
        "campaign_id": _key(row.get("campaign_id")),
        "adset_id": _key(row.get("adset_id")),
        "date_start": _key(row.get("date_start")),
        "date_end": _key(row.get("date_end")),
        "spend": spend,
        "impressions": impressions,
        "clicks": clicks,
        "installs": installs,
        "ctr": ctr,
        "cvr": cvr,
        "cpi": cpi,
        "roi": _float(row.get("roi")),
        "roas": _float(row.get("roas")),
        "delivery_status": _str(row.get("delivery_status")),
        "raw": dict(row),
    }


def _str(value) -> str | None:
    text = "" if value is None else str(value).strip()
    return text or None


def _key(value) -> str:
    return "" if value is None else str(value).strip()


def _float(value) -> float | None:
    text = "" if value is None else str(value).strip()
    if not text:
        return None
    return float(text)


def _int(value) -> int | None:
    text = "" if value is None else str(value).strip()
    if not text:
        return None
    return int(float(text))
