"""智能发布调度器 - 避免规律性发布"""

import os
import time
import random
import datetime
import json
from typing import Optional, Dict, List
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.interval import IntervalTrigger
from apscheduler.events import EVENT_JOB_ERROR, EVENT_JOB_MISSED

from .config import load_config


class SmartScheduler:
    """智能发布调度器，避免被检测为自动化发布"""

    def __init__(self, pipeline):
        self.pipeline = pipeline
        self.config = pipeline.config
        self.scheduler = BackgroundScheduler()
        self.post_history = []
        self.failure_count = 0
        self.last_post_time = None
        self.scheduler_state_file = "data/scheduler_state.json"

        # 加载历史状态
        self._load_state()

        # 设置事件监听
        self.scheduler.add_listener(self._on_job_error, EVENT_JOB_ERROR | EVENT_JOB_MISSED)

    def _load_state(self):
        """加载调度器状态"""
        try:
            if os.path.exists(self.scheduler_state_file):
                with open(self.scheduler_state_file, 'r', encoding='utf-8') as f:
                    state = json.load(f)
                    self.post_history = state.get('post_history', [])
                    self.failure_count = state.get('failure_count', 0)
                    self.last_post_time = state.get('last_post_time')
        except Exception:
            self.post_history = []
            self.failure_count = 0
            self.last_post_time = None

    def _save_state(self):
        """保存调度器状态"""
        try:
            os.makedirs(os.path.dirname(self.scheduler_state_file), exist_ok=True)
            state = {
                'post_history': self.post_history,
                'failure_count': self.failure_count,
                'last_post_time': self.last_post_time
            }
            with open(self.scheduler_state_file, 'w', encoding='utf-8') as f:
                json.dump(state, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def _on_job_error(self, event):
        """处理任务错误"""
        if event.exception:
            self.failure_count += 1
            self._save_state()

            # 失败后增加冷却时间
            if self.failure_count > 3:
                print(f"连续失败 {self.failure_count} 次，延长冷却时间")
                # 这里可以添加更复杂的重试策略

    def _get_next_publish_time(self) -> datetime.datetime:
        """获取下一个发布时间，避免规律性"""
        now = datetime.datetime.now()

        # 基础时间配置（从环境变量获取）
        base_cron = self.config.scheduler_cron

        # 如果是第一次发布，使用基础时间
        if not self.post_history:
            return self._parse_cron_to_datetime(base_cron, now)

        # 计算与上次发布的时间间隔
        if self.last_post_time:
            hours_since_last = (now - self.last_post_time).total_seconds() / 3600

            # 如果距离上次发布太近，增加随机延迟
            if hours_since_last < 4:  # 4小时内
                delay_hours = random.uniform(4, 8)
                next_time = self.last_post_time + datetime.timedelta(hours=delay_hours)
                return max(next_time, now + datetime.timedelta(minutes=30))

        # 根据失败次数调整时间
        if self.failure_count > 0:
            # 失败次数越多，间隔越长
            extra_delay = self.failure_count * 2
            base_time = self._parse_cron_to_datetime(base_cron, now)
            return base_time + datetime.timedelta(hours=extra_delay)

        # 添加随机偏移（±30分钟到2小时）
        variance = random.uniform(-0.5, 2.0)  # -30分钟到2小时
        base_time = self._parse_cron_to_datetime(base_cron, now)

        # 确保时间不会在过去
        adjusted_time = base_time + datetime.timedelta(hours=variance)
        if adjusted_time < now:
            adjusted_time = now + datetime.timedelta(hours=random.uniform(1, 3))

        return adjusted_time

    def _parse_cron_to_datetime(self, cron_expr: str, base_time: datetime.datetime) -> datetime.datetime:
        """将cron表达式转换为下一个具体时间"""
        try:
            # 解析cron表达式
            parts = cron_expr.split()
            if len(parts) != 5:
                raise ValueError("Invalid cron expression")

            minute, hour, day, month, weekday = parts

            # 创建触发器
            trigger = CronTrigger(
                minute=minute,
                hour=hour,
                day=day,
                month=month,
                day_of_week=weekday
            )

            # 获取下一个执行时间
            next_run = trigger.get_next_fire_time(base_time, base_time)
            return next_run if next_run else base_time + datetime.timedelta(hours=1)

        except Exception:
            # 如果解析失败，返回基础时间+随机偏移
            return base_time + datetime.timedelta(hours=random.uniform(1, 3))

    def _should_post_now(self) -> bool:
        """判断现在是否应该发布"""
        now = datetime.datetime.now()

        # 检查是否在发布时间窗口内
        if self.last_post_time:
            hours_since_last = (now - self.last_post_time).total_seconds() / 3600

            # 最小发布间隔
            if hours_since_last < 2:  # 2小时内不重复发布
                return False

        # 随机化发布概率（避免100%准时发布）
        publish_probability = 0.8  # 80%概率准时发布
        if random.random() > publish_probability:
            # 20%概率跳过这次发布
            print("随机跳过本次发布，避免规律性")
            return False

        return True

    def _smart_post_job(self):
        """智能发布任务"""
        try:
            print("=== 开始智能发布任务 ===")

            # 检查是否应该发布
            if not self._should_post_now():
                print("当前时间不适合发布，跳过")
                return

            # 随机延迟（模拟人类行为）
            delay = random.uniform(10, 60)  # 10-60秒随机延迟
            print(f"随机延迟 {delay:.1f} 秒后开始发布...")
            time.sleep(delay)

            # 执行发布
            result = self.pipeline.run_once()

            # 记录发布历史
            now = datetime.datetime.now()
            self.last_post_time = now
            self.post_history.append({
                'timestamp': now.isoformat(),
                'success': result,
                'failure_count': self.failure_count
            })

            # 保留最近50条记录
            if len(self.post_history) > 50:
                self.post_history = self.post_history[-50:]

            # 重置失败计数
            if result:
                self.failure_count = 0

            # 保存状态
            self._save_state()

            print(f"发布完成，结果: {'成功' if result else '失败'}")

        except Exception as e:
            print(f"发布任务出错: {str(e)}")
            self.failure_count += 1
            self._save_state()

    def start(self):
        """启动调度器"""
        print("启动智能发布调度器...")

        # 立即执行一次（如果需要）
        if os.getenv("ONCE", "false").lower() == "true":
            self._smart_post_job()
            return

        # 启动调度器
        self.scheduler.start()
        print("智能调度器已启动")

        # 打印下次发布时间
        next_time = self._get_next_publish_time()
        print(f"下次发布时间: {next_time.strftime('%Y-%m-%d %H:%M:%S')}")

    def stop(self):
        """停止调度器"""
        if self.scheduler.running:
            self.scheduler.shutdown()
            print("智能调度器已停止")

    def get_status(self) -> Dict:
        """获取调度器状态"""
        return {
            'running': self.scheduler.running,
            'last_post_time': self.last_post_time.isoformat() if self.last_post_time else None,
            'failure_count': self.failure_count,
            'post_history_count': len(self.post_history),
            'next_scheduled_time': self._get_next_publish_time().isoformat() if self.scheduler.running else None
        }

    def force_post(self):
        """强制发布（绕过时间检查）"""
        print("执行强制发布...")
        self._smart_post_job()


class AdaptiveScheduler:
    """自适应调度器 - 根据发布效果动态调整策略"""

    def __init__(self, pipeline):
        self.pipeline = pipeline
        self.config = pipeline.config
        self.performance_data = {
            'success_rate': 0.8,
            'avg_response_time': 30,
            'best_publish_hours': [9, 11, 14, 16, 19, 21],
            'post_intervals': [4, 6, 8]  # 小时
        }
        self.state_file = "data/adaptive_scheduler_state.json"
        self._load_performance_data()

    def _load_performance_data(self):
        """加载性能数据"""
        try:
            if os.path.exists(self.state_file):
                with open(self.state_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    self.performance_data.update(data.get('performance_data', {}))
        except Exception:
            pass

    def _save_performance_data(self):
        """保存性能数据"""
        try:
            os.makedirs(os.path.dirname(self.state_file), exist_ok=True)
            data = {
                'performance_data': self.performance_data,
                'last_updated': datetime.datetime.now().isoformat()
            }
            with open(self.state_file, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def update_performance(self, success: bool, response_time: float):
        """更新性能数据"""
        # 更新成功率
        if success:
            self.performance_data['success_rate'] = min(0.95, self.performance_data['success_rate'] + 0.01)
        else:
            self.performance_data['success_rate'] = max(0.1, self.performance_data['success_rate'] - 0.05)

        # 更新响应时间
        self.performance_data['avg_response_time'] = (
            self.performance_data['avg_response_time'] * 0.8 + response_time * 0.2
        )

        self._save_performance_data()

    def get_optimal_publish_time(self) -> datetime.datetime:
        """获取最优发布时间"""
        now = datetime.datetime.now()

        # 根据成功率调整策略
        if self.performance_data['success_rate'] < 0.5:
            # 成功率低，增加间隔时间
            interval = max(8, random.choice(self.performance_data['post_intervals']))
        else:
            interval = random.choice(self.performance_data['post_intervals'])

        # 选择最佳发布时段
        best_hours = self.performance_data['best_publish_hours']
        next_hour = random.choice(best_hours)

        # 计算下一个发布时间
        if now.hour < next_hour:
            next_time = now.replace(hour=next_hour, minute=random.randint(0, 59))
        else:
            next_time = (now + datetime.timedelta(days=1)).replace(
                hour=random.choice(best_hours),
                minute=random.randint(0, 59)
            )

        # 添加随机偏移
        variance = random.uniform(-0.5, 1.5)  # -30分钟到1.5小时
        next_time += datetime.timedelta(hours=variance)

        return next_time