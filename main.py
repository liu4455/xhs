"""Entry point for the finance note automation."""

from __future__ import annotations

import argparse
import json
import logging
import sys

from apscheduler.schedulers.blocking import BlockingScheduler

from finance_note_bot.config import load_config
from finance_note_bot.pipeline import FinanceNotePipeline


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Finance news to Xiaohongshu note bot")
    parser.add_argument("--once", action="store_true", help="Run pipeline once and exit")
    parser.add_argument("--dump-data", action="store_true", help="Print fetched/filter/digest data and exit")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    config = load_config()
    pipeline = FinanceNotePipeline(config)

    if args.dump_data:
        snapshot = pipeline.collect_snapshot()
        print(json.dumps(snapshot, ensure_ascii=False, indent=2))
        return 0

    if args.once:
        result = pipeline.run_once()
        logging.info("Pipeline finished with %d articles, note title=%s", result.article_count, result.digest_title)
        return 0

    scheduler = BlockingScheduler()
    cron_fields = config.scheduler_cron.split()
    if len(cron_fields) != 5:
        raise ValueError(f"Invalid cron expression: {config.scheduler_cron}")
    scheduler.add_job(
        pipeline.run_once,
        "cron",
        minute=cron_fields[0],
        hour=cron_fields[1],
        day=cron_fields[2],
        month=cron_fields[3],
        day_of_week=cron_fields[4],
        id="finance-note-job",
        replace_existing=True,
        misfire_grace_time=config.scheduler_misfire_grace,
        coalesce=True,
    )
    logging.info("Scheduler started with cron %s", config.scheduler_cron)
    scheduler.start()
    return 0


if __name__ == "__main__":
    sys.exit(main())
