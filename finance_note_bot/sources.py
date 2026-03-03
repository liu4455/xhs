"""News source clients for financial media."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Iterable, List
import logging

try:
    import feedparser  # type: ignore[import]
except ImportError:  # pragma: no cover - optional dependency warning
    feedparser = None
import requests
from bs4 import BeautifulSoup


LOGGER = logging.getLogger(__name__)
DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0 Safari/537.36"
    ),
    "Referer": "https://www.thepaper.cn/",
}


@dataclass(slots=True)
class NewsItem:
    source: str
    title: str
    summary: str
    url: str
    published_at: datetime
    body: str | None = None


class SourceClient:
    def __init__(self, name: str):
        self.name = name

    def fetch_latest(self) -> List[NewsItem]:
        raise NotImplementedError


class RSSSourceClient(SourceClient):
    def __init__(self, name: str, url: str):
        super().__init__(name)
        self.url = url

    def fetch_latest(self) -> List[NewsItem]:
        LOGGER.info("Fetching RSS from %s", self.url)
        if feedparser is None:
            raise RuntimeError("feedparser is not installed; please run pip install -r requirements.txt")
        parsed = feedparser.parse(self.url)
        items: List[NewsItem] = []
        for entry in parsed.entries[:50]:
            published = _safe_date(entry.get("published_parsed"))
            summary = BeautifulSoup(entry.get("summary", ""), "html.parser").get_text(strip=True)
            items.append(
                NewsItem(
                    source=self.name,
                    title=entry.get("title", ""),
                    summary=summary,
                    url=entry.get("link", ""),
                    published_at=published,
                )
            )
        return items


class ThePaperClient(SourceClient):
    """Fetch json feed from thepaper.cn channel."""

    API_URL = r"https://www.thepaper.cn/pc/channel_\d+.jsp?json=1"

    def __init__(self, name: str, channel_url: str):
        super().__init__(name)
        self.url = channel_url

    def fetch_latest(self) -> List[NewsItem]:
        LOGGER.info("Fetching ThePaper feed from %s", self.url)
        response = requests.get(self.url, headers=DEFAULT_HEADERS, timeout=10)
        response.raise_for_status()
        data = response.json()
        items: List[NewsItem] = []
        channel_list = data.get("data", {}).get("list", [])
        if not channel_list:
            LOGGER.warning("ThePaper feed returned no data: %s", data)
        for entry in channel_list[:40]:
            published = datetime.fromtimestamp(entry.get("pubTime", 0) / 1000, tz=timezone.utc)
            summary = BeautifulSoup(entry.get("cont", ""), "html.parser").get_text(strip=True)
            items.append(
                NewsItem(
                    source=self.name,
                    title=entry.get("name", ""),
                    summary=summary,
                    url=f"https://www.thepaper.cn/newsDetail_forward_{entry.get('contId')}",
                    published_at=published,
                    body=summary,
                )
            )
        return items


def build_source_clients(configs: Iterable[object]) -> List[SourceClient]:
    clients: List[SourceClient] = []
    for cfg in configs:
        kind = getattr(cfg, "kind", None)
        name = getattr(cfg, "name", None)
        url = getattr(cfg, "url", None)

        if not (kind and name and url):
            LOGGER.warning("Invalid source config skipped: %s", cfg)
            continue

        if kind == "rss":
            clients.append(RSSSourceClient(name, url))
        elif kind == "api":
            clients.append(ThePaperClient(name, url))
        else:
            LOGGER.warning("Unsupported source kind %s for %s", kind, name)
    return clients


def _safe_date(time_struct) -> datetime:
    if time_struct is None:
        return datetime.now(timezone.utc)
    return datetime(
        time_struct.tm_year,
        time_struct.tm_mon,
        time_struct.tm_mday,
        time_struct.tm_hour,
        time_struct.tm_min,
        time_struct.tm_sec,
        tzinfo=timezone.utc,
    )
