"""Render Xiaohongshu note text from digest."""

from __future__ import annotations

from pathlib import Path
from typing import Optional, List, Dict, Any

from jinja2 import Environment, FileSystemLoader, Template

from .summarizer import NewsDigest, NewsItemDigest
from .stylist import LLMNoteStylist


DEFAULT_TEMPLATE = """
{{ digest.note_title }}｜{{ digest.publish_date.split(' ')[0] if digest.publish_date else '' }}

{% for section in sections %}
{{ section.title }}：
{% for line in section.entries %}{{ line }}

{% endfor %}
{% endfor %}
行情速记：
{% if digest.market_table %}
{% for row in digest.market_table %}{{ row["name"] }} {{ row["change"] }}｜{{ row["note"] }}
{% endfor %}
{% else %}
暂无主流指数更新。
{% endif %}

来源：网络公开信息
免责声明：仅供记录市场脉搏，不构成投资建议
""".strip()


Section = Dict[str, Any]


class NoteRenderer:
    def __init__(self, template_path: Optional[str] = None, stylist: LLMNoteStylist | None = None):
        self.template_path = template_path
        self.stylist = stylist
        if template_path:
            loader = FileSystemLoader(Path(template_path).parent)
            env = Environment(loader=loader, autoescape=False, trim_blocks=True, lstrip_blocks=True)
            self.template: Template = env.get_template(Path(template_path).name)
        else:
            env = Environment(autoescape=False, trim_blocks=True, lstrip_blocks=True)
            self.template = env.from_string(DEFAULT_TEMPLATE)

    def render(self, digest: NewsDigest) -> str:
        sections = self._build_sections(digest.news_items)
        base_text = self.template.render(digest=digest, sections=sections)
        if self.stylist:
            polished = self.stylist.polish(base_text)
            if polished:
                return polished
        return base_text

    @staticmethod
    def _build_sections(items: List[NewsItemDigest]) -> List[Section]:
        categories = [
            ("中东局势升级", ["伊朗", "以色列", "德黑兰", "美军", "霍尔木兹", "爆炸", "航班", "海湾", "沙特", "卡塔尔", "阿曼", "哈梅内伊", "导弹", "战争"]),
            ("智能出海", ["萝卜快跑", "无人驾驶", "Robotaxi", "智驾", "自动驾驶", "出海"]),
            ("A股策略", ["策略", "研报", "中信证券", "配置", "涨价", "供给", "AI", "行情", "主线"]),
            ("新能源车", ["新能源", "交付", "极氪", "蔚来", "小鹏", "长城", "上汽", "北汽", "理想", "特斯拉", "比亚迪", "销量"]),
            ("医药创新", ["医疗", "药", "临床", "FDA", "诊断", "支架", "siRNA", "药物", "试剂"]),
            ("公司动态", ["递表", "项目", "甲醇", "订单", "重整", "投资", "建设", "招募", "签", "发布"]),
            ("风险提示", ["风险", "停牌", "退市", "警示", "溢价", "核查", "净资产", "波动"]),
        ]
        bucket: Dict[str, List[str]] = {name: [] for name, _ in categories}
        others: List[str] = []
        max_per_section = 4
        for item in items:
            content = f"{item.title}：{item.summary}"
            text = (item.title or "") + (item.summary or "")
            matched = False
            for name, keywords in categories:
                if any(keyword in text for keyword in keywords):
                    if len(bucket[name]) < max_per_section:
                        bucket[name].append(content)
                    matched = True
                    break
            if not matched and len(others) < max_per_section:
                others.append(content)
        sections: List[Section] = []
        for name, _ in categories:
            if bucket[name]:
                sections.append({"title": name, "entries": bucket[name]})
        if others:
            sections.append({"title": "其他", "entries": others})
        return sections
