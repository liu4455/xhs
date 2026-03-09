"""Entry point for the finance note automation."""

from __future__ import annotations

import argparse
import json
import logging
import sys
import os
import time

from apscheduler.schedulers.blocking import BlockingScheduler

from finance_note_bot.config import load_config
from finance_note_bot.pipeline import FinanceNotePipeline
from finance_note_bot.smart_scheduler import SmartScheduler, AdaptiveScheduler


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

    # 检查是否启用智能调度
    use_smart_scheduler = os.getenv("USE_SMART_SCHEDULER", "true").lower() == "true"

    if args.dump_data:
        snapshot = pipeline.collect_snapshot()
        print(json.dumps(snapshot, ensure_ascii=False, indent=2))
        return 0

    if args.once:
        result = pipeline.run_once()
        logging.info("Pipeline finished with %d articles, note title=%s", result.article_count, result.digest_title)
        return 0

    if use_smart_scheduler:
        # 使用智能调度器
        logging.info("使用智能发布调度器...")
        smart_scheduler = SmartScheduler(pipeline)

        try:
            smart_scheduler.start()
            # 保持程序运行
            # import signal
            # signal.pause()  # 等待信号
             # Windows 等价写法：无限循环+短暂休眠（不占用满CPU）
            while True:
                time.sleep(1)  # 休眠1秒，可根据需要调整（比如0.5）
        except KeyboardInterrupt:
            smart_scheduler.stop()
            logging.info("智能调度器已停止")
        except Exception as e:
            logging.error(f"智能调度器错误: {e}")
            smart_scheduler.stop()
    else:
        # 使用传统调度器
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
