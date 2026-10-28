"""Real OpenAI-compatible model and explicitly labelled offline demonstration backend."""
import json
import re
from datetime import date

from langchain_core.messages import AIMessage
from langchain_openai import ChatOpenAI

from .queries import reference_sql
from .schemas import AnalysisPlan, Period, QuerySpec


def make_model(settings):
    if settings.mode == "demo":
        return DemoModel()
    if settings.mode != "live":
        raise ValueError("COMMERCE_MODE 只能为 live 或 demo")
    if not settings.api_key:
        raise ValueError("缺少 LLM_API_KEY；请配置 .env，或明确使用 --demo 离线演示")
    return ChatOpenAI(model=settings.model, base_url=settings.base_url, api_key=settings.api_key,
                      temperature=0, max_retries=0, timeout=30, max_tokens=4000)


def demo_plan(question: str, info: dict):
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
    for word, dimension in [("品类", "category"), ("地区", "state"), ("收货州", "state")]:
        if word in question and dimension not in dimensions:
            dimensions.append(dimension)
    states = re.findall(r"\b(SP|RJ|MG|BA|PR)\b", question)
    return AnalysisPlan(action="analyze", message="离线规则演示，不代表真实模型理解能力。",
                        spec=QuerySpec(periods=periods, metrics=metrics, states=states),
                        dimensions=dimensions)


class DemoModel:
    """Deterministic happy-path demo; use ScriptedModel tests for failures."""
    def __init__(self):
        self.names = []
        self.context = {}

    def bind_tools(self, tools, **kwargs):
        self.names = [tool.name for tool in tools]
        return self

    def invoke(self, messages, **kwargs):
        context = json.loads(messages[-1].content) if messages[-1].type == "human" else {}
        if "create_analysis_plan" in self.names:
            plan = demo_plan(context["question"], context["data_info"])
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
