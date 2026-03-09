#!/usr/bin/env python3
"""测试反检测发布器的功能"""

import os
import time
import sys
from pathlib import Path

# 添加项目路径
sys.path.append(str(Path(__file__).parent))

from xhs_mcp_server.write_xiaohongshu_anti_detection import XiaohongshuAntiDetectionPoster


def test_anti_detection_features():
    """测试反检测功能"""
    print("=== 测试反检测发布器 ===\n")

    # 测试标题和内容
    test_title = "财经新闻测试"
    test_content = """今日市场分析：
股市方面，A股今日表现强势，三大指数全线飘红。
科技板块领涨，新能源车板块表现亮眼。
市场情绪乐观，资金流向科技股。

来源：网络公开信息
免责声明：仅供参考，不构成投资建议"""

    print("1. 测试浏览器配置...")
    try:
        poster = XiaohongshuAntiDetectionPoster()
        print("   ✓ 浏览器配置成功")
    except Exception as e:
        print(f"   ✗ 浏览器配置失败: {e}")
        return

    print("\n2. 测试页面访问...")
    try:
        poster.driver.get("https://creator.xiaohongshu.com")
        time.sleep(2)
        print("   ✓ 页面访问成功")
    except Exception as e:
        print(f"   ✗ 页面访问失败: {e}")
        poster.close()
        return

    print("\n3. 测试人类行为模拟...")
    try:
        # 模拟浏览行为
        poster.human_sim.human_scroll(direction='down', amount=3)
        print("   ✓ 滚动模拟成功")

        # 模拟鼠标移动
        element = poster.driver.find_element(By.TAG_NAME, "body")
        poster.human_sim.human_mouse_move(element)
        print("   ✓ 鼠标移动模拟成功")

        # 模拟暂停
        poster.human_sim.human_pause(short=True)
        print("   ✓ 暂停模拟成功")
    except Exception as e:
        print(f"   ✗ 行为模拟失败: {e}")

    print("\n4. 测试输入功能...")
    try:
        # 导航到发布页面
        poster.driver.get("https://creator.xiaohongshu.com/publish/publish?from=menu")
        time.sleep(3)

        # 测试标题输入
        poster._fill_title(test_title)
        print("   ✓ 标题输入测试成功")

        # 测试内容输入
        poster._fill_content(test_content)
        print("   ✓ 内容输入测试成功")

    except Exception as e:
        print(f"   ✗ 输入测试失败: {e}")

    print("\n5. 清理资源...")
    try:
        poster.close()
        print("   ✓ 资源清理成功")
    except Exception as e:
        print(f"   ✗ 资源清理失败: {e}")

    print("\n=== 测试完成 ===")
    print("\n使用说明：")
    print("1. 确保已安装Chrome浏览器和对应版本的chromedriver")
    print("2. 设置环境变量：phone=你的手机号")
    print("3. 运行发布测试：")
    print("   export anti_detection_mode=true")
    print("   python main.py")


def test_scheduler():
    """测试智能调度器"""
    print("\n=== 测试智能调度器 ===\n")

    from finance_note_bot.smart_scheduler import SmartScheduler
    from finance_note_bot.config import load_config
    from finance_note_bot.pipeline import FinanceNotePipeline

    try:
        config = load_config()
        pipeline = FinanceNotePipeline(config)

        # 创建智能调度器
        smart_scheduler = SmartScheduler(pipeline)

        # 获取状态
        status = smart_scheduler.get_status()
        print(f"调度器状态: {status}")

        # 获取下次发布时间
        next_time = smart_scheduler._get_next_publish_time()
        print(f"下次发布时间: {next_time.strftime('%Y-%m-%d %H:%M:%S')}")

        print("\n✓ 智能调度器测试成功")

    except Exception as e:
        print(f"✗ 智能调度器测试失败: {e}")


if __name__ == "__main__":
    # 检查是否需要跳过浏览器测试
    skip_browser = os.getenv("SKIP_BROWSER_TEST", "false").lower() == "true"

    if not skip_browser:
        test_anti_detection_features()

    test_scheduler()