"""Market data helpers."""

from __future__ import annotations

import logging
import os
from typing import List

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry


LOGGER = logging.getLogger(__name__)

INDEX_IDS = {
    "上证指数": "1.000001",
    "深证成指": "0.399001",
    "沪深300": "1.000300",
}

SINA_CODES = {
    "上证指数": "sh000001",
    "深证成指": "sz399001",
    "沪深300": "sh000300",
}


def _build_session() -> requests.Session:
    session = requests.Session()
    retry = Retry(
        total=3,
        backoff_factor=1,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=["GET"],
    )
    adapter = HTTPAdapter(max_retries=retry)
    session.mount("https://", adapter)
    session.mount("http://", adapter)
    return session


def fetch_indices_snapshot() -> List[dict]:
    ids = ",".join(INDEX_IDS.values())
    custom_url = os.getenv("MARKET_SNAPSHOT_URL")
    url = custom_url or (
        "https://push2.eastmoney.com/api/qt/ulist.np/get?"
        "fltt=2&fields=f2,f3,f14,f152&secids=" + ids
    )
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
        "Referer": "https://quote.eastmoney.com/",
    }
    session = _build_session()
    try:
        resp = session.get(url, headers=headers, timeout=10)
        resp.raise_for_status()
        data = resp.json().get("data", {}).get("diff", [])
    except Exception as exc:  # noqa: BLE001
        LOGGER.warning("Failed to fetch market snapshot from Eastmoney, fallback to Sina: %s", exc)
        fallback = _fetch_from_sina(session, headers)
        if fallback:
            return fallback
        return [
            {"name": name, "change": "--", "note": "行情获取失败"}
            for name in INDEX_IDS.keys()
        ]

    snapshot = []
    for row in data:
        name = row.get("f14", "未知指数")
        change = row.get("f3")  # percent
        latest = row.get("f2")
        note = "涨" if (change or 0) > 0 else "跌" if (change or 0) < 0 else "平"
        snapshot.append(
            {
                "name": name,
                "change": f"{change:.2f}%" if isinstance(change, (int, float)) else "--",
                "note": f"最新 {latest}" if latest else note,
            }
        )
    return snapshot


def _fetch_from_sina(session: requests.Session, headers: dict) -> List[dict]:
    codes = ",".join(SINA_CODES.values())
    url = f"http://hq.sinajs.cn/list={codes}"
    local_headers = {
        **headers,
        "Referer": "https://finance.sina.com.cn/",
        "Accept-Language": "zh-CN,zh;q=0.9",
    }
    try:
        resp = session.get(url, headers=local_headers, timeout=5)
        resp.raise_for_status()
    except Exception as exc:  # noqa: BLE001
        LOGGER.error("Failed to fetch market snapshot from Sina: %s", exc)
        return []

    snapshot: List[dict] = []
    lines = [line.strip() for line in resp.text.splitlines() if line.strip()]
    for name, code in SINA_CODES.items():
        prefix = f"var hq_str_{code}="
        line = next((ln for ln in lines if ln.startswith(prefix)), "")
        if not line or "\"" not in line:
            continue
        payload = line.split("\"", 1)[1].rstrip(";")
        parts = payload.split(",")
        if len(parts) < 4:
            continue
        try:
            current = float(parts[3])
            previous = float(parts[2]) if parts[2] else 0.0
        except ValueError:
            continue
        change_pct = ((current - previous) / previous * 100) if previous else 0.0
        note = f"现价 {current:.2f}" if current else "--"
        snapshot.append(
            {
                "name": name,
                "change": f"{change_pct:.2f}%",
                "note": note,
            }
        )
    return snapshot
