"""Resolve explicit follow-up edits against a completed, immutable monthly plan."""
from datetime import date
import re

from .schemas import AnalysisPlan
from .semantic import REGISTRY


def resolve(parent, text):
    plan = AnalysisPlan.model_validate(parent["plan"])
    spec = plan.spec
    if any(e.get("path") in ("diagnosis", "explore") for e in parent["trace"]):
        raise ValueError("下钻或探索结果含多个范围，请重新指定完整问题")
    periods = []
    for p in spec.periods:
        if p.start.day != 1 or p.end != date(p.start.year + (p.start.month == 12), p.start.month % 12 + 1, 1):
            raise ValueError("追问暂支持自然月查询")
        periods.append((p.start.year, p.start.month))
    fields = list(spec.metrics)
    regions, cats = spec.states, spec.categories
    dims = list(plan.dimensions or [spec.dimension])
    question = text.strip().rstrip("呢？?。").strip()
    if m := re.fullmatch(r"(?:时间改成|改成|换到)?(20\d\d)[年-](\d{1,2})月?", question):
        month = int(m[2])
        if not 1 <= month <= 12:
            raise ValueError("月份无效")
        periods = [(int(m[1]), month)]
    elif question in ("和上个月相比", "与上月相比", "环比", "上个月"):
        y, m = periods[-1]
        periods = [(y - (m == 1), m - 1 if m > 1 else 12)] + ([] if question == "上个月" else [(y, m)])
    elif m := re.fullmatch(r"(?:只看|改看|换成)?\s*(?:收货州)?\s*([A-Z]{2})州?", question):
        regions = [m[1]]
    elif m := re.fullmatch(r"(?:只看|改看|换成)?品类\s*([a-z_]+)", question):
        cats = [m[1]]
    elif question in ("按地区", "按品类", "按月"):
        dims = ["total", {"按地区": "state", "按品类": "category", "按月": "month"}[question]]
    elif question in ("全部地区", "全部品类"):
        if question == "全部地区":
            regions = []
        else:
            cats = []
    else:
        phrase = re.sub("^(改看|换成|只看|再看看)", "", question).strip()
        fields = [key for key, metric in REGISTRY.items() if phrase in (metric.name, *metric.aliases)]
        if not fields:
            raise ValueError("请指定一项调整，例如时间改成2018年8月、只看收货州 SP、改看客单价或按品类")
    parts = ["和".join(f"{y}年{m}月" for y, m in periods)]
    parts.extend(regions)
    parts.extend("品类 " + c for c in cats)
    parts.extend({"category": "按品类", "state": "按地区", "month": "按月"}[d] for d in dims if d != "total")
    parts.append("、".join(REGISTRY[k].name for k in fields))
    return " ".join(parts)
