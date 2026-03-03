"""LLM-powered polishing for already formatted notes."""

from __future__ import annotations

from textwrap import dedent
import logging
from typing import Any

import requests


LOGGER = logging.getLogger(__name__)


class LLMNoteStylist:
    def __init__(self, api_key: str | None, model: str, base_url: str):
        self.api_key = api_key
        self.model = model
        self.base_url = (base_url or "https://api.openai.com/v1").rstrip("/")

    @property
    def enabled(self) -> bool:
        return bool(self.api_key)

    def polish(self, note_text: str) -> str | None:
        if not self.enabled:
            return None
        payload = self._build_payload(note_text)
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        url = f"{self.base_url}/chat/completions"
        resp: requests.Response | None = None
        try:
            resp = requests.post(url, headers=headers, json=payload, timeout=90)
            resp.raise_for_status()
        except requests.HTTPError as exc:
            body = ""
            if exc.response is not None:
                try:
                    body = exc.response.text[:500]
                except Exception:  # noqa: BLE001
                    body = ""
            LOGGER.warning("LLM stylist request failed: %s | %s", exc, body)
            return None
        except Exception as exc:  # noqa: BLE001
            LOGGER.warning("LLM stylist request failed: %s", exc)
            return None
        try:
            data = resp.json()
            return data["choices"][0]["message"]["content"].strip()
        except (ValueError, KeyError, IndexError) as exc:
            LOGGER.warning("Invalid LLM stylist response: %s", exc)
            return None

    def _build_payload(self, note_text: str) -> dict[str, Any]:
        instructions = dedent(
            """
            你是一名专业的小红书财经编辑。请在保持原有结构、段落顺序与所有要点完整性的前提下，对给定文本进行润色：
            - 允许微调句式、用词，让语气更加紧凑、客观。
            - 可以合并连续的空行、统一符号，例如将多余空格去除。
            - 不要删除任何条目或数据，不要新增未提供的事实。
            输出仍然使用 Markdown。
            """
        ).strip()
        messages = [
            {"role": "system", "content": "你是财经类内容编辑，负责小红书笔记排版。"},
            {"role": "user", "content": instructions + "\n\n原始文本如下：\n" + note_text},
        ]
        return {
            "model": self.model,
            "messages": messages,
        }
