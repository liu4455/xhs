"""反检测配置文件"""

# 反检测模式开关
ANTI_DETECTION_MODE = True

# 随机化配置
RANDOMIZATION_CONFIG = {
    # 发布时间随机化（分钟）
    "publish_time_variance": 15,

    # 操作间隔随机化（秒）
    "operation_delay": {
        "short": (0.5, 1.5),      # 短暂停顿
        "medium": (1.0, 3.0),      # 中等停顿
        "long": (3.0, 8.0),        # 长停顿
        "typing": (0.05, 0.3),    # 打字速度
    },

    # 鼠标移动配置
    "mouse_movement": {
        "steps_range": (3, 8),      # 鼠标移动步数
        "offset_range": (-20, 20),   # 随机偏移范围
        "scroll_amount": (2, 5),     # 滚动次数
        "scroll_delay": (0.3, 0.8)  # 滚动延迟
    },

    # 模拟人类行为概率
    "human_behavior_probabilities": {
        "scroll_page": 0.7,          # 70%概率滚动页面
        "typing_error": 0.1,        # 10%概率打字错误
        "double_click": 0.2,        # 20%概率双击
        "pause_before_click": 0.8,  # 80%概率点击前停顿
        "review_before_publish": 0.9,  # 90%概率发布前检查
    }
}

# 发布时间策略
PUBLISH_STRATEGY = {
    # 工作日发布时间窗口
    "weekday_hours": [(9, 11), (14, 16), (19, 21)],
    # 周末发布时间窗口
    "weekend_hours": [(10, 12), (15, 17), (20, 22)],
    # 最大每日发布次数
    "max_daily_posts": 3,
    # 发布间隔（小时）
    "min_interval": 4,
}

# 浏览器指纹配置
BROWSER_FINGERPRINT = {
    # User-Agent池
    "user_agents": [
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36",
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:122.0) Gecko/20100101 Firefox/122.0"
    ],
    # 屏幕分辨率池
    "screen_resolutions": [
        (1920, 1080),
        (1366, 768),
        (1440, 900),
        (1536, 864),
        (1280, 720)
    ],
    # 时区设置
    "timezones": ["Asia/Shanghai", "Asia/Chongqing", "Asia/Hong_Kong"]
}

# 内容发布策略
CONTENT_STRATEGY = {
    # 模板选择随机化
    "template_selection": {
        "random_template": 0.3,     # 30%概率随机选择模板
        "keyword_match": 0.7,      # 70%概率根据关键词匹配
    },
    # 内容输入方式
    "input_method": {
        "human_typing": 0.6,        # 60%概率模拟人类打字
        "paste_direct": 0.4,        # 40%概率直接粘贴
    },
    # 发布前检查
    "pre_publish_checks": {
        "review_content": 0.8,       # 80%概率检查内容
        "preview_post": 0.3,        # 30%概率预览
        "edit_mistakes": 0.2,       # 20%概率编辑错误
    }
}

# 安全设置
SAFETY_SETTINGS = {
    # 最大并发发布数
    "max_concurrent_posts": 1,
    # 发布失败重试次数
    "max_retries": 2,
    # 失败后冷却时间（分钟）
    "cool_down_time": 30,
    # 异常检测阈值
    "exception_threshold": 5,  # 连续异常次数
}