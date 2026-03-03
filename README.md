# Finance News → Xiaohongshu Bot

This project crawls mainstream finance media, summarizes the latest highlights, renders a Xiaohongshu-ready note, and optionally publishes it through the Xiaohongshu MCP interface.

## Features
- Modular source clients (RSS + JSON API) with quick dedup and lookback window control.
- Lightweight heuristic summarizer with optional OpenAI support for higher-quality sentences.
- Jinja-based renderer outputs a polished note structure compatible with Xiaohongshu.
- Market snapshot from Eastmoney indices complements the textual digest.
- Scheduler (APScheduler cron) or one-off CLI run.
- Optional MCP publisher for automated note submission.

## Setup
```bash
python -m venv .venv
.venv\Scripts\activate  # PowerShell
pip install -r requirements.txt
cp .env.example .env  # Fill in keys
```

### (推荐) 本地 RSS 桥接器
为了保证抓取稳定性，默认使用 [china-finance-rss](https://github.com/yuxuan-made/china-finance-rss) 输出的 RSS。部署方式：

```bash
git clone https://github.com/yuxuan-made/china-finance-rss.git
cd china-finance-rss
python server.py              # 默认 8000 端口
# 或者：PORT=9000 python server.py
```

桥接器会在 `http://localhost:8053` 暴露 `/cls/telegraph`, `/eastmoney/kuaixun`, `/ths/kuaixun` 等 RSS 源。本项目中的 `SourceConfig` 默认指向这些地址，并可通过 `.env` 中的 `FIN_RSS_BRIDGE`、`CLS_RSS_URL`、`EASTMONEY_RSS_URL`、`THS_RSS_URL` 覆盖；如果想改回官方 RSS，只需在 `.env` 填写相应链接即可。

## Usage
- Run once (useful for debugging):
```bash
python main.py --once
```
- Run as daemon with cron expression from `.env`:
```bash
python main.py
```

## Environment Variables
See `.env.example` for all knobs. The most important ones:
- `OPENAI_API_KEY` / `OPENAI_API_BASE` (optional) – point to any OpenAI-compatible endpoint such as `https://api.openai.com/v1` or自建如 `http://model.mify.ai.srv/v1/`.
- `XHS_MCP_TRANSPORT` – choose `http` (use `XHS_MCP_ENDPOINT` + `XHS_MCP_TOKEN`) or `stdio`.
- `XHS_MCP_STDIO_*` – when using stdio, set `XHS_MCP_STDIO_CMD`, `XHS_MCP_STDIO_ARGS`, and pass MCP-specific env vars via `XHS_MCP_STDIO_ENV_<key>` (e.g., `phone`, `json_path`).
- `XHS_MCP_TOOL_NAME` – defaults to `create_note`; change it if your MCP exposes a different tool.
- `SCHEDULER_CRON`, `LOOKBACK_HOURS`, `MAX_ARTICLES` – control collection cadence and volume.

## Extending
- Add more sources by updating `finance_note_bot/config.py` or wiring new `SourceClient` implementations in `finance_note_bot/sources.py`.
- Customize the output template by providing a path to `NoteRenderer` in `finance_note_bot/renderer.py` or swapping in brand visuals.
- Replace the summarizer heuristics with in-house NLP/LLM models by extending `NewsSummarizer`.
