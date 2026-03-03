"""Configuration helpers for the finance note bot."""

from __future__ import annotations

from dataclasses import dataclass, field
import os
from pathlib import Path
import shlex
from typing import Dict, List

from dotenv import load_dotenv


@dataclass(slots=True)
class SourceConfig:
    name: str
    url: str
    kind: str = "rss"  # rss | html | api


@dataclass(slots=True)
class MCPConfig:
    transport: str = "http"  # http | stdio
    endpoint: str | None = None
    token: str | None = None
    command: str | None = None
    args: List[str] = field(default_factory=list)
    extra_env: Dict[str, str] = field(default_factory=dict)
    timeout_seconds: int = 30
    tool_name: str = "create_note"


@dataclass(slots=True)
class AppConfig:
    sources: List[SourceConfig] = field(default_factory=list)
    lookback_hours: int = 6
    max_articles: int | None = 15
    max_note_items: int = 20
    scheduler_cron: str = "15 * * * *"  # default every hour at :15
    scheduler_misfire_grace: int = 300
    mcp: MCPConfig | None = None
    openai_api_key: str | None = None
    openai_model: str = "azure_openai/gpt-5.1-codex"
    openai_style_model: str = "azure_openai/gpt-5.1-codex"
    openai_api_base: str = "https://api.openai.com/v1"
    storage_path: Path = Path("data/cache.db")
    enable_summary_llm: bool = False
    enable_llm_writer: bool = False


def load_config() -> AppConfig:
    load_dotenv()

    bridge_default = os.getenv("FIN_RSS_BRIDGE", "http://localhost:8053")
    sources = [
        SourceConfig(
            "财联社",
            os.getenv("CLS_RSS_URL") or f"{bridge_default}/cls/telegraph",
            "rss",
        ),
        SourceConfig(
            "东方财富快讯",
            os.getenv("EASTMONEY_RSS_URL") or f"{bridge_default}/eastmoney/kuaixun",
            "rss",
        ),
        SourceConfig(
            "同花顺快讯",
            os.getenv("THS_RSS_URL") or f"{bridge_default}/ths/kuaixun",
            "rss",
        ),
    ]

    mcp = _build_mcp_config()

    openai_model = os.getenv("OPENAI_MODEL", "azure_openai/gpt-5.1-codex")
    openai_style_model = os.getenv("OPENAI_STYLE_MODEL", openai_model)
    enable_summary_llm = os.getenv("SUMMARIZER_USE_LLM", "false").lower() == "true"
    enable_llm_writer = os.getenv("NOTE_WRITER_USE_LLM", "true").lower() == "true"
    scheduler_misfire_grace = int(os.getenv("SCHEDULER_MISFIRE_GRACE", "600"))

    max_articles_env = os.getenv("MAX_ARTICLES", "15").strip()
    try:
        max_articles_value = int(max_articles_env) if max_articles_env else 15
    except ValueError:
        max_articles_value = 15
    if max_articles_value <= 0:
        max_articles_value = None

    max_note_items = int(os.getenv("MAX_NOTE_ITEMS", "20"))

    return AppConfig(
        sources=sources,
        lookback_hours=int(os.getenv("LOOKBACK_HOURS", "6")),
        max_articles=max_articles_value,
        max_note_items=max_note_items,
        scheduler_cron=os.getenv("SCHEDULER_CRON", "15 * * * *"),
        scheduler_misfire_grace=scheduler_misfire_grace,
        mcp=mcp,
        openai_api_key=os.getenv("OPENAI_API_KEY"),
        openai_model=openai_model,
        openai_style_model=openai_style_model,
        openai_api_base=os.getenv("OPENAI_API_BASE", "https://api.openai.com/v1"),
        enable_summary_llm=enable_summary_llm,
        enable_llm_writer=enable_llm_writer,
    )


def _build_mcp_config() -> MCPConfig | None:
    transport = os.getenv("XHS_MCP_TRANSPORT", "http").lower()
    timeout = int(os.getenv("XHS_MCP_TIMEOUT", "30"))

    if transport == "stdio":
        command = os.getenv("XHS_MCP_STDIO_CMD")
        if not command:
            return None
        args = shlex.split(os.getenv("XHS_MCP_STDIO_ARGS", ""))
        extra_env = {
            key.removeprefix("XHS_MCP_STDIO_ENV_"): value
            for key, value in os.environ.items()
            if key.startswith("XHS_MCP_STDIO_ENV_")
        }
        return MCPConfig(
            transport="stdio",
            command=command,
            args=args,
            extra_env=extra_env,
            timeout_seconds=timeout,
            tool_name=os.getenv("XHS_MCP_TOOL_NAME", "create_note"),
        )

    endpoint = os.getenv("XHS_MCP_ENDPOINT")
    token = os.getenv("XHS_MCP_TOKEN")
    if not (endpoint and token):
        return None
    return MCPConfig(
        transport="http",
        endpoint=endpoint,
        token=token,
        timeout_seconds=timeout,
        tool_name=os.getenv("XHS_MCP_TOOL_NAME", "create_note"),
    )
