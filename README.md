# Finance News → Xiaohongshu Bot

This project crawls mainstream finance media, summarizes the latest highlights, renders a Xiaohongshu-ready note, and optionally publishes it through the Xiaohongshu MCP interface.

## 项目概述

这是一个**财经新闻自动发布到小红书的自动化系统**，主要功能是抓取主流财经媒体的最新新闻，自动摘要整理，并生成符合小红书风格的笔记发布。

## Features
- Modular source clients (RSS + JSON API) with quick dedup and lookback window control.
- Lightweight heuristic summarizer with optional OpenAI support for higher-quality sentences.
- Jinja-based renderer outputs a polished note structure compatible with Xiaohongshu.
- Market snapshot from Eastmoney indices complements the textual digest.
- Scheduler (APScheduler cron) or one-off CLI run.
- Optional MCP publisher for automated note submission.

## 核心架构

### 1. finance_note_bot/ - 主要业务逻辑模块
- **config.py** - 配置管理，从环境变量加载所有配置
- **pipeline.py** - 核心执行流程，协调整个数据处理流程
- **sources.py** - 新闻源客户端（支持RSS和API两种方式）
- **summarizer.py** - 新闻摘要器（启发式 + 可选LLM）
- **renderer.py** - 笔记渲染器（使用Jinja2模板）
- **stylist.py** - LLM润色器，优化文本风格
- **note_writer.py** - LLM笔记生成器（完全用LLM生成）
- **market.py** - 市场数据获取（股票指数行情）
- **publisher.py** - 发布器（通过MCP协议发布）

### 2. xhs_mcp_server/ - 小红书MCP服务器
- **server.py** - MCP服务器实现（create_note工具）
- **write_xiaohongshu.py** - 使用Selenium实现小红书发布

### 3. 工作流程
```
1. 获取新闻（财联社、东方财富、同花顺等）
2. 过滤和去重（时间窗口、数量限制）
3. 生成摘要和市场数据
4. 渲染笔记（模板或LLM）
5. 发布到小红书（通过MCP）
```

### 4. 核心特性
- 支持多种新闻源（RSS + JSON API）
- 智能摘要和分类（基于关键词匹配）
- LLM增强（可选的摘要和润色）
- 市场数据集成（上证指数、深证成指、沪深300）
- 定时任务调度（APScheduler cron）
- 小红书自动发布（Selenium + MCP）
- 调试模式（--dump-data）

## 配置要点

### 新闻源配置
- 默认使用本地RSS桥接器（推荐部署`china-finance-rss`）
- 支持自定义RSS URL

### LLM配置
- 支持OpenAI兼容的API端点
- 两种LLM功能：摘要增强 + 笔记生成

### MCP配置
- 支持HTTP和stdio两种传输方式
- stdio方式使用本地Python环境

### 调度配置
- 默认每小时的第15分钟执行
- 可自定义cron表达式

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
