"""LLM-powered Xiaohongshu note writer."""

from __future__ import annotations

from dataclasses import dataclass
from textwrap import dedent
from typing import List

import logging
import requests

from .summarizer import NewsDigest
from .sources import NewsItem


LOGGER = logging.getLogger(__name__)


@dataclass(slots=True)
class LLMNoteWriter:
    api_key: str | None
    model: str
    base_url: str

    @property
    def enabled(self) -> bool:
        return bool(self.api_key)

    def compose(self, digest: NewsDigest, raw_items: List[NewsItem]) -> str:
        if not self.enabled:
            raise RuntimeError("LLM note writer requires OPENAI_API_KEY")

        prompt = self._build_prompt(digest, raw_items)
        payload = {
            "model": self.model,
            "messages": [
                {
                    "role": "system",
                    "content": "你是专业财经编辑，擅长撰写小红书风格的深度财经笔记。",
                },
                {"role": "user", "content": prompt},
            ],
        }
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        url = f"{self.base_url.rstrip('/')}/chat/completions"
        try:
            resp = requests.post(url, headers=headers, json=payload, timeout=120)
            resp.raise_for_status()
            data = resp.json()
            return data["choices"][0]["message"]["content"].strip()
        except Exception as exc:  # noqa: BLE001
            LOGGER.error("LLM note writer failed: %s", exc)
            raise

    def _build_prompt(self, digest: NewsDigest, raw_items: List[NewsItem]) -> str:
        summary_sections = self._format_sections(digest)
        highlights = self._format_highlights(raw_items)
        market_lines = [
            f"- {row['name']}: {row['change']}｜{row['note']}"
            for row in digest.market_table
        ] or ["- 当前无指数数据"]

        instructions = dedent(
            f"""
            以下是今天抓取的财经快讯整理结果，覆盖共 {digest.total_articles} 条信息。
            请基于摘要内容，以专业财经人的口吻，生成约1000字的小红书财经笔记：
            1. 结构建议：开头点题（1段），随后按主题分段（每段 2-4 句），最后总结与展望。
            2. 需要自然串联下列要点，突出市场影响和投资者需要关注的风险/机遇。
            3. 禁止出现具体媒体或来源名称，可使用“网络公开数据”。
            4. 结尾需包含：
               - “来源：网络公开数据”
               - “免责声明：地缘与市场信息高频波动，请结合实时数据独立判断，本内容不构成投资建议。”
               - 再新增一行“标签：#今日财经 #市场脉搏 #策略观察 #风险提示 #财经笔记”，可根据内容替换成更贴切的5个标签。
            5. 控制在 900-1100 个中文字符，保持专业、清晰、可读。

            【主题摘要】
            {summary_sections}

            【资讯亮点】
            {highlights}

            【行情速记】
            {'\n'.join(market_lines)}
            """
        ).strip()
        return instructions

    def _format_sections(self, digest: NewsDigest) -> str:
        lines: List[str] = []
        for theme in digest.themes:
            bullet_points = "；".join(bp.strip() for bp in theme.bullet_points if bp)
            lines.append(
                f"- {theme.name or '主题'}｜热度 {theme.frequency}｜要点：{theme.headline[:80]}｜摘录：{bullet_points[:160]}"
            )
        return "\n".join(lines) if lines else "- 暂无主题摘要"

    def _format_highlights(self, items: List[NewsItem]) -> str:
        limited = items[:40]
        formatted = []
        for idx, item in enumerate(limited, start=1):
            formatted.append(
                f"{idx}. {item.title[:60]}｜{(item.summary or item.body or item.title)[:120]}"
            )
        return "\n".join(formatted)
