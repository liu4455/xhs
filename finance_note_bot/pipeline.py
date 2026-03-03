"""End-to-end pipeline for crawling, summarizing, rendering, and publishing."""

from __future__ import annotations

from dataclasses import dataclass, asdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
import logging
import time
from typing import Iterable, List

from tenacity import retry, stop_after_attempt, wait_exponential

from .config import AppConfig
from .market import fetch_indices_snapshot
from .publisher import PublisherProtocol, create_publisher
from .renderer import NoteRenderer
from .sources import NewsItem, SourceClient, build_source_clients
from .summarizer import NewsSummarizer, NewsDigest
from .stylist import LLMNoteStylist
from .note_writer import LLMNoteWriter

LOGGER = logging.getLogger(__name__)


@dataclass(slots=True)
class PipelineResult:
    note_text: str
    digest_title: str
    published_note_id: str | None
    article_count: int


class FinanceNotePipeline:
    def __init__(self, config: AppConfig):
        self.config = config
        self.clients: List[SourceClient] = build_source_clients(config.sources)
        self.summarizer = NewsSummarizer(
            openai_api_key=config.openai_api_key,
            model=config.openai_model,
            base_url=config.openai_api_base,
            enable_llm=config.enable_summary_llm,
            max_note_items=config.max_note_items,
        )
        stylist = LLMNoteStylist(
            api_key=config.openai_api_key,
            model=config.openai_style_model,
            base_url=config.openai_api_base,
        )
        self.renderer = NoteRenderer(stylist=stylist)
        self.note_writer = None
        if config.enable_llm_writer and config.openai_api_key:
            self.note_writer = LLMNoteWriter(
                api_key=config.openai_api_key,
                model=config.openai_style_model,
                base_url=config.openai_api_base,
            )
        self.publisher: PublisherProtocol | None = create_publisher(config.mcp)
        Path(config.storage_path).parent.mkdir(parents=True, exist_ok=True)

    @retry(wait=wait_exponential(multiplier=1, min=4, max=10), stop=stop_after_attempt(3))
    def _publish(self, title: str, text: str, topics: List[str], images: List[str]) -> str:
        assert self.publisher
        LOGGER.info("Delaying publish by 15 seconds before invoking publisher")
        time.sleep(15)
        result = self.publisher.publish(title=title, content=text, topics=topics, images=images)
        return result.get("note_id", "")

    def run_once(self) -> PipelineResult:
        items = self._fetch_all()
        filtered = self._filter_recent(items)
        market_snapshot = fetch_indices_snapshot()
        digest = self.summarizer.build_digest(filtered, market_snapshot)
        digest.note_title = "财经新闻速递"
        note_text = self._render_note(digest, filtered)
        published_id = None
        if self.publisher:
            published_id = self._publish(digest.note_title, note_text, ["财经速递", "今日市场"], digest.chart_paths)
        return PipelineResult(note_text, digest.note_title, published_id, len(filtered))

    def collect_snapshot(self) -> dict:
        items = self._fetch_all()
        filtered = self._filter_recent(items)
        market_snapshot = fetch_indices_snapshot()
        digest = self.summarizer.build_digest(filtered, market_snapshot)
        digest.note_title = "财经新闻速递"
        note_text = self._render_note(digest, filtered)
        snapshot = {
            "fetched_items": [_serialize_news_item(item) for item in items],
            "filtered_items": [_serialize_news_item(item) for item in filtered],
            "market_snapshot": market_snapshot,
            "digest": asdict(digest),
            "note_text": note_text,
            "publisher_enabled": self.publisher is not None,
        }
        return snapshot

    def _fetch_all(self) -> List[NewsItem]:
        collected: List[NewsItem] = []
        for client in self.clients:
            try:
                collected.extend(client.fetch_latest())
            except Exception as exc:  # noqa: BLE001
                LOGGER.error("Failed to fetch from %s: %s", client.name, exc)
        LOGGER.info("Fetched %d articles", len(collected))
        return collected

    def _filter_recent(self, items: Iterable[NewsItem]) -> List[NewsItem]:
        cutoff = datetime.now(timezone.utc) - timedelta(hours=self.config.lookback_hours)
        seen = set()
        filtered: List[NewsItem] = []
        limit = self.config.max_articles
        for item in sorted(items, key=lambda i: i.published_at, reverse=True):
            if item.published_at < cutoff:
                continue
            key = (item.source, item.title)
            if key in seen:
                continue
            seen.add(key)
            filtered.append(item)
            if limit is not None and len(filtered) >= limit:
                break
        LOGGER.info("Filtered down to %d articles", len(filtered))
        return filtered

    def _render_note(self, digest: "NewsDigest", raw_items: List[NewsItem]) -> str:
        if self.note_writer and self.note_writer.enabled:
            try:
                return self.note_writer.compose(digest, raw_items)
            except Exception:
                LOGGER.exception("LLM note writer failed, fallback to template renderer")
        return self.renderer.render(digest)

def _serialize_news_item(item: NewsItem) -> dict:
    return {
        "source": item.source,
        "title": item.title,
        "summary": item.summary,
        "url": item.url,
        "published_at": item.published_at.isoformat(),
        "body": item.body,
    }
