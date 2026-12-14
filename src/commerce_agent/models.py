"""Real OpenAI-compatible model and explicitly labelled offline demonstration backend."""
from contextlib import closing
import json
import re
import sqlite3
from datetime import date

from langchain_core.messages import AIMessage
from langchain_openai import ChatOpenAI

from .queries import reference_sql
from .semantic import EXTRA
from .schemas import AnalysisPlan, Period, QuerySpec


def make_model(settings):
    if settings.mode == "demo":
        with closing(sqlite3.connect(settings.warehouse.as_uri() + "?mode=ro", uri=True)) as db:
            categories = [row[0] for row in db.execute("SELECT DISTINCT category FROM fact_items ORDER BY category")]
        return DemoModel(categories)
    if settings.mode != "live":
        raise ValueError("COMMERCE_MODE 只能为 live 或 demo")
    if not settings.api_key:
        raise ValueError("缺少 LLM_API_KEY；请配置 .env，或明确使用 --demo 离线演示")
    return ChatOpenAI(model=settings.model, base_url=settings.base_url, api_key=settings.api_key,
                      temperature=0, max_retries=0, timeout=30, max_tokens=4000)


CATEGORY_CODE = r"[a-z][a-z0-9_]*"
CATEGORY_LIST = rf"{CATEGORY_CODE}(?:\s*[,，、和与及]\s*{CATEGORY_CODE})*"
CATEGORY_FILTER = re.compile(
    rf"品类\s*(?:为|是|[:：])?\s*(?P<after>{CATEGORY_LIST})\b"
    rf"|\b(?P<before>{CATEGORY_LIST})\s*(?:商品)?品类",
    re.IGNORECASE | re.ASCII,
)
CATEGORY_GROUPING = re.compile(r"(?:按|分|各|每个|哪个|哪些|不同|所有|全部)(?:商品)?品类|品类(?:维度|分布|排名|排行|构成|分组)")


def demo_plan(question: str, info: dict, categories=()):
    if re.search(r"退款|利润|营销|竞品|删除|DROP|DELETE|202[0-9]", question, re.I):
        return AnalysisPlan(action="unsupported", message="现有数据或只读权限不支持该问题。")
    matches = re.findall(r"(20\d{2})[-年](\d{1,2})(?:月)?", question)
    months = sorted({(int(y), int(m)) for y, m in matches if 1 <= int(m) <= 12})
    if not months and "最近" in question:
        d = date.fromisoformat(info["date_max"])
        months = [(d.year, d.month)]
    if not months:
        return AnalysisPlan(action="clarify", message="请给出统计月份，例如明确年份和月份，并说明要看的指标。")
    if len(months) > 2:
        return AnalysisPlan(action="unsupported", message="首版一次最多比较两个期间。")
    category_by_code = {category.lower(): category for category in categories}
    for category_question in reversed(question.split("\n用户补充：")):
        codes = re.findall(rf"\b{CATEGORY_CODE}\b", category_question.lower(), flags=re.ASCII)
        selected_categories = list(dict.fromkeys(category_by_code[code] for code in codes if code in category_by_code))
        if selected_categories or "品类" in category_question:
            break
    named_filters = {
        code.lower()
        for match in CATEGORY_FILTER.finditer(category_question)
        for code in re.findall(CATEGORY_CODE, match["after"] or match["before"], flags=re.IGNORECASE | re.ASCII)
    }
    category_grouping = bool(CATEGORY_GROUPING.search(CATEGORY_FILTER.sub(" ", question)))
    remaining_category_text = CATEGORY_FILTER.sub(" ", category_question)
    ambiguous_filter = "品类" in remaining_category_text and not CATEGORY_GROUPING.search(remaining_category_text)
    unfinished_filter = re.search(r"品类\s*(?:为|是|[:：])", remaining_category_text)
    if named_filters.difference(category_by_code) or unfinished_filter or (ambiguous_filter and not selected_categories):
        return AnalysisPlan(action="clarify", message="请提供要筛选的英文品类名称，或说明要按所有品类分组。")
    if selected_categories and re.search(r"排除|不含|不包括|除外|以外", category_question):
        return AnalysisPlan(action="clarify", message="请列出要纳入的英文品类名称。离线演示只支持按品类纳入。")
    periods = []
    for y, m in months:
        end = date(y + (m == 12), 1 if m == 12 else m + 1, 1)
        periods.append(Period(label=f"{y}-{m:02}", start=date(y, m, 1), end=end))
    metrics = []
    if re.search("金额|销售额|GMV|gmv", question):
        metrics.append("gmv")
    if re.search("订单量|订单数", question):
        metrics.append("orders")
    if "客单价" in question:
        metrics.append("aov")
    if "延迟" in question:
        metrics.append("late_rate")
    if not metrics:
        metrics = ["gmv", "orders", "aov", "late_rate"]
    dimensions = ["total"]
    if category_grouping:
        dimensions.append("category")
    for word, dimension in [("地区", "state"), ("收货州", "state"), ("按月", "month")]:
        if word in question and dimension not in dimensions:
            dimensions.append(dimension)
    states = re.findall(r"\b(SP|RJ|MG|BA|PR)\b", question)
    return AnalysisPlan(action="analyze", message="离线规则演示，不代表真实模型理解能力。",
                        spec=QuerySpec(periods=periods, metrics=metrics, states=states, categories=selected_categories),
                        dimensions=dimensions)


class DemoModel:
    """Deterministic happy-path demo; use ScriptedModel tests for failures."""
    def __init__(self, categories=()):
        self.names = []
        self.categories = categories

    def bind_tools(self, tools, **kwargs):
        self.names = [tool.name for tool in tools]
        return self

    def invoke(self, messages, **kwargs):
        context = json.loads(messages[-1].content) if messages[-1].type == "human" else {}
        if "create_analysis_plan" in self.names:
            question = context["question"]
            if context.get("v2"):
                question = question.replace("平均订单金额", "客单价")
                question = re.sub(r"(?<![A-Za-z])([A-Z]{2})\s+(?=品类\s*[a-z])", r"\1，", question)
            plan = demo_plan(question, context["data_info"], self.categories)
            if context.get("v2") and plan.spec:
                text = re.sub(r"(商品件数|不同商品种数|整单金额(?:（BRL）)?)\s*至少\s*\d+", "", context["question"])
                extra = [k for k, v in EXTRA.items() if any(a in text for a in (v.name, *v.aliases))]
                if extra:
                    core = list(plan.spec.metrics) if re.search("销售额|成交金额|成交商品金额|GMV|订单量|订单数|客单价|延迟", text) else []
                    plan = AnalysisPlan.model_validate({**plan.model_dump(), "spec": {
                        **plan.spec.model_dump(), "metrics": [*core, *extra]}})
            return AIMessage(content="", tool_calls=[
                {"id": "plan", "name": "create_analysis_plan", "args": plan.model_dump(mode="json")}])
        # Graph supplies a final human context message with the accumulated evidence.
        plan = AnalysisPlan.model_validate(context["plan"])
        evidence = context["evidence"]
        for dimension in plan.dimensions or ["total"]:
            if not any(e["spec"]["dimension"] == dimension and e["status"] != "error" for e in evidence):
                spec = plan.spec.model_copy(update={"dimension": dimension})
                return AIMessage(content="", tool_calls=[{
                    "id": f"demo-{len(evidence)}", "name": "run_analysis_query",
                    "args": {"spec": spec.model_dump(mode="json"), "sql": reference_sql(spec)}}])
        return AIMessage(content="", tool_calls=[{
            "id": "finish", "name": "finish_analysis", "args": {
                "summary": "离线演示已完成，数值由程序根据查询结果展示。",
                "findings": [], "limitations": ["规则演示不计入真实模型准确率。"]}}])


class ScriptedModel:
    """Queue of model replies for deterministic integration tests; no network calls."""
    def __init__(self, replies):
        self.replies = list(replies)
        self.seen = []

    def bind_tools(self, tools, **kwargs):
        return self

    def invoke(self, messages, **kwargs):
        self.seen.append(messages)
        if not self.replies:
            raise RuntimeError("ScriptedModel 回复已耗尽")
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply
