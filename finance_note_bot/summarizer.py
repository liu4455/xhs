"""Summarization helpers for Xiaohongshu notes."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timezone
import re
import logging
import os
from typing import Iterable, List

import requests

from .sources import NewsItem

LOGGER = logging.getLogger(__name__)

STOP_WORDS = {
    "的",
    "了",
    "与",
    "和",
    "及",
    "是",
    "在",
    "对",
    "与",
    "将",
    "等",
    "今年",
}


@dataclass(slots=True)
class ThemeDigest:
    name: str
    headline: str
    sentiment: str
    bullet_points: List[str]
    metrics: List[str] = field(default_factory=list)
    frequency: int = 0


@dataclass(slots=True)
class NewsItemDigest:
    source: str
    title: str
    summary: str
    published_at: str
    sentiment: str
    count: int = 1


@dataclass(slots=True)
class NewsDigest:
    publish_date: str
    themes: List[ThemeDigest]
    market_table: List[dict]
    note_title: str
    news_items: List[NewsItemDigest]
    total_articles: int
    displayed_articles: int
    chart_paths: List[str] = field(default_factory=list)


class NewsSummarizer:
    def __init__(
        self,
        openai_api_key: str | None = None,
        model: str = "gpt-4o-mini",
        base_url: str = "https://api.openai.com/v1",
        enable_llm: bool = False,
        max_note_items: int = 20,
    ):
        self.openai_api_key = openai_api_key
        self.model = model
        self.base_url = base_url.rstrip("/") if base_url else "https://api.openai.com/v1"
        self.enable_llm = enable_llm and bool(openai_api_key)
        self.max_note_items = max(5, max_note_items)

    def build_digest(self, items: Iterable[NewsItem], market_snapshot: List[dict]) -> NewsDigest:
        sorted_items = sorted(items, key=lambda i: i.published_at, reverse=True)
        themes = self._build_theme_digests(sorted_items[:10])
        title = self._make_title(themes)
        news_items = self._build_news_items(sorted_items)
        return NewsDigest(
            publish_date=datetime.now(timezone.utc).astimezone().strftime("%Y-%m-%d %H:%M"),
            themes=themes,
            market_table=market_snapshot,
            note_title=title,
            news_items=news_items,
            total_articles=len(sorted_items),
            displayed_articles=len(news_items),
        )

    def _build_theme_digests(self, items: List[NewsItem]) -> List[ThemeDigest]:
        keywords = Counter()
        for item in items:
            for token in self._tokenize(item.title + " " + (item.summary or "")):
                keywords[token] += 1
        common = [kw for kw, _ in keywords.most_common(3)] or ["宏观动态"]

        themes: List[ThemeDigest] = []
        seen_names: set[str] = set()
        for keyword in common:
            related = [i for i in items if keyword in i.title or keyword in (i.summary or "")]
            if not related:
                placeholder = ThemeDigest(
                    name=keyword,
                    headline="暂无有效资讯",
                    sentiment="neutral",
                    bullet_points=["等待下一轮抓取"],
                    metrics=["无数据"],
                )
                themes.append(placeholder)
                continue
            bullet_points = [self._summarize_item(i) for i in related[:3]]
            sentiment = self._guess_sentiment(" ".join(bp for bp in bullet_points if bp))
            display_name = self._trim_theme_name(related[0].title)
            if display_name in seen_names:
                continue
            seen_names.add(display_name)
            themes.append(
                ThemeDigest(
                    name=display_name,
                    headline=related[0].title,
                    sentiment=sentiment,
                    bullet_points=bullet_points,
                    metrics=[self._extract_numbers(related)],
                    frequency=len(related),
                )
            )
        return themes

    def _build_news_items(self, items: List[NewsItem]) -> List[NewsItemDigest]:
        buckets: dict[str, NewsItemDigest] = {}
        order: list[str] = []
        for item in items:
            key = self._normalize(item.title)
            summary = self._clip_text(self._summarize_item(item), limit=50)
            sentiment = self._guess_sentiment(item.summary or item.title)
            if key not in buckets:
                buckets[key] = NewsItemDigest(
                    source=item.source,
                    title=item.title,
                    summary=summary,
                    published_at=self._format_timestamp(item.published_at),
                    sentiment=sentiment,
                    count=1,
                )
                order.append(key)
            else:
                buckets[key].count += 1
        aggregated = [buckets[k] for k in order]
        limited = aggregated[: self.max_note_items]
        return limited

    def _summarize_item(self, item: NewsItem) -> str:
        if self.enable_llm:
            try:
                return self._llm_summary(item)
            except Exception as exc:  # noqa: BLE001
                LOGGER.warning("LLM summary failed, fallback to heuristic: %s", exc)
        body = item.summary or item.body or item.title
        return body[:120]

    def _llm_summary(self, item: NewsItem) -> str:
        prompt = (
            "请用一句话概括下面的财经快讯，突出数据或政策影响，语气客观：\n"
            f"标题：{item.title}\n"
            f"内容：{item.summary or item.body or ''}"
        )
        headers = {
            "Authorization": f"Bearer {self.openai_api_key}",
            "Content-Type": "application/json",
        }
        data = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": "你是资深财经编辑。"},
                {"role": "user", "content": prompt},
            ],
        }
        url = f"{self.base_url}/chat/completions"
        resp = requests.post(url, headers=headers, json=data, timeout=30)
        try:
            resp.raise_for_status()
        except requests.HTTPError as exc:  # type: ignore[attr-defined]
            LOGGER.warning("LLM HTTP %s: %s", resp.status_code, resp.text[:200])
            raise
        content = resp.json()["choices"][0]["message"]["content"]
        return content.strip()

    @staticmethod
    def _tokenize(text: str) -> List[str]:
        tokens = []
        for token in text.replace("-", " ").replace("/", " ").split():
            token = token.strip().lower()
            if len(token) <= 1 or token in STOP_WORDS:
                continue
            tokens.append(token)
        return tokens

    @staticmethod
    def _guess_sentiment(text: str) -> str:
        positives = ["上涨", "利好", "扩张", "改善", "增长", "上调"]
        negatives = ["下跌", "承压", "收缩", "下调", "亏损", "警惕"]
        score = 0
        for word in positives:
            if word in text:
                score += 1
        for word in negatives:
            if word in text:
                score -= 1
        if score > 0:
            return "positive"
        if score < 0:
            return "negative"
        return "neutral"

    @staticmethod
    def _extract_numbers(items: List[NewsItem]) -> str:
        numbers = []
        for item in items:
            summary = (item.summary or item.body or "")
            for chunk in summary.split("，")[:2]:
                if any(char.isdigit() for char in chunk):
                    numbers.append(chunk.strip())
        return "；".join(numbers[:3]) or "暂无数据"

    @staticmethod
    def _make_title(themes: List[ThemeDigest]) -> str:
        if not themes:
            return "市场速递"
        keywords = list(dict.fromkeys(theme.name for theme in themes if theme.name))
        primary = keywords[0] if keywords else "市场"
        primary = primary[:6]
        secondary = keywords[1][:4] if len(keywords) > 1 else ""
        if secondary:
            return f"{primary}·{secondary}速递"
        return f"{primary}速递"

    @staticmethod
    def _trim_theme_name(title: str) -> str:
        clean = title.replace("【", "").replace("】", "")
        for splitter in ("｜", "|", "—", "-", "，", "："):
            if splitter in clean:
                clean = clean.split(splitter)[0]
                break
        clean = clean.strip()
        return clean[:12] or title[:12]

    @staticmethod
    def _format_timestamp(ts: datetime) -> str:
        return ts.astimezone().strftime("%H:%M")

    @staticmethod
    def _normalize(title: str) -> str:
        cleaned = re.sub(r"\s+", "", title)
        cleaned = re.sub(r"[【】\-｜|：:，,。！？!?.]", "", cleaned)
        return cleaned.lower()

    @staticmethod
    def _clip_text(text: str, limit: int = 50) -> str:
        collapsed = " ".join(text.split())
        return collapsed if len(collapsed) <= limit else collapsed[: limit - 1] + "…"
