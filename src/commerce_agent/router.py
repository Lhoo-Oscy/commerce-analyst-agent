"""Route approved plans without asking the model to regenerate known SQL."""
from datetime import date, timedelta
import re
import time
from math import isclose

from .queries import reference_sql
from .schemas import AnalysisPlan, Cohort, Period
from .semantic import REGISTRY, source_for

V2 = ("compiled", "v2")


def conflict(question, plan):
    """Conservative checks for explicit constraints, not a second intent model."""
    spec = plan.spec
    for key, metric in REGISTRY.items():
        if any(word.lower() in question.lower() for word in (metric.name, *metric.aliases)):
            if key not in spec.metrics:
                return "指标"
    states = set(re.findall(r"(?<![A-Za-z])[A-Z]{2}(?![A-Za-z])", question))
    if states - {"BR", "AI"} - set(spec.states):
        return "收货州"
    for year, month in re.findall(r"(20\d{2})[-年](\d{1,2})", question):
        if not any((p.start.year, p.start.month) <= (int(year), int(month)) <= (p.end.year, p.end.month)
                   and p.end.isoformat() > f"{year}-{int(month):02}-01" for p in spec.periods):
            return "时间"
    for word, dim in (("按品类", "category"), ("按地区", "state"), ("按月", "month")):
        if word in question and dim not in [spec.dimension, *plan.dimensions]:
            return "分组"
    codes = re.findall(r"品类\s*([a-z][a-z_]+)", question)
    if set(codes) - set(spec.categories):
        return "品类"
    return None


def route(state):
    plan = AnalysisPlan.model_validate(state["plan"])
    # The original follow-up is an edit, not a standalone natural-language question.
    question = "" if state.get("inherited") else state["question"]
    days = re.findall(r"(20\d{2})[年-](\d{1,2})[月-](\d{1,2})(?:日|号)?", question)
    if len(days) == 1 and len(plan.spec.periods) == 1 and not re.search(
            r"以来|截至|至|之后|之前|起|以前|最近|到|过去|连续|前后|往前|往后|~|—", question):
        try:
            start = date(*map(int, days[0]))
        except ValueError:
            return {"status": "waiting", "plan": {"action": "clarify", "message": "请确认有效的年月日。"}}
        plan.spec.periods = [Period(label=str(start), start=start, end=start + timedelta(days=1))]
    match = re.search(r"(商品件数|不同商品种数|整单金额(?:（BRL）)?)\s*至少\s*(\d+)(?![\d.])", question)
    if match and question.count("至少") > 1:
        return {"status": "waiting", "plan": {"action": "clarify", "message": "一次只支持一个整单门槛，请选择一项。"}}
    if match and state["variant"] == "v2":
        code = {"商品件数": "items", "不同商品种数": "skus"}.get(match[1], "amount")
        if not 1 <= int(match[2]) <= 10000000:
            return {"status": "waiting", "plan": {"action": "clarify", "message": "请确认门槛正整数范围。"}}
        plan.spec.cohort = Cohort(field=code, minimum=int(match[2]))
        question = question.replace(match[0], "")
    elif plan.spec.cohort or re.search(r"(商品件数|不同商品种数|整单金额).*?(至少|超过|不足|大于|小于)", question):
        return {"status": "waiting", "plan": {"action": "clarify", "message": "请使用 V2 并注明单个整单门槛，例如商品件数至少2。"}}
    field = conflict(question, plan)
    if field:
        message = f"问题与计划中的{field}不一致，请补充确认。"
        return {"status": "waiting", "plan": {"action": "clarify", "message": message},
                "trace": [*state["trace"], {"event": "route", "path": "clarify", "field": field}]}
    dimensions = list(dict.fromkeys(plan.dimensions or [plan.spec.dimension]))
    if plan.spec.dimension != "total" and plan.spec.dimension not in dimensions:
        dimensions.append(plan.spec.dimension)
    path = "standard" if len(dimensions) == 1 and len(plan.spec.periods) == 1 else "combined"
    if plan.spec.cohort:
        path = "explore"
    elif (state["variant"] == "v2" and len(plan.spec.periods) == 2 and "gmv" in plan.spec.metrics
            and re.search("下钻|诊断|分析.*原因", question)):
        dimensions = list(dict.fromkeys(["total", "category", *dimensions]))
        path = "diagnosis"
    return {"plan": {**plan.model_dump(mode="json"), "dimensions": dimensions},
            "trace": [*state["trace"], {"event": "route", "path": path}]}


def consistency(rows, spec, totals):
    for row in rows:
        if row["period"] not in {p.label for p in spec.periods}:
            return "期间不匹配"
        if row.get("late_rate") is not None and not 0 <= row["late_rate"] <= 1:
            return "延迟率越界"
        if {"gmv", "orders", "aov"} <= row.keys():
            n, value = row["orders"], row["aov"]
            if ((not n and value is not None) or
                    (n and (value is None or not isclose(value * n, row["gmv"], abs_tol=0.005)))):
                return "客单价与金额、订单量不一致"
    if spec.dimension == "total" and len(rows) != len(spec.periods):
        return "总计期间缺失"
    if totals and spec.dimension != "total" and "gmv" in spec.metrics:
        for period, expected in totals.items():
            actual = sum(row["gmv"] for row in rows if row["period"] == period)
            if not isclose(actual, expected, abs_tol=0.005):
                return "分组金额与总计不一致"
    return None


def execute_plan(state, settings, engine):
    start = time.monotonic()
    plan = AnalysisPlan.model_validate(state["plan"])
    evidence, trace, totals = list(state["evidence"]), list(state["trace"]), {}
    calls = state["query_calls"]
    def elapsed():
        return state["elapsed"] + time.monotonic() - start

    error = ""
    dimensions = sorted(plan.dimensions, key=lambda d: d != "total")
    for dim in dimensions:
        remaining = settings.task_seconds - elapsed()
        if remaining <= 0 or calls >= settings.max_queries:
            error = "查询或时间预算不足"
            break
        spec = plan.spec.model_copy(update={"dimension": dim})
        calls += 1
        result = engine.run(reference_sql(spec), spec, verify=False, seconds=remaining)
        result.update(id=f"q{calls}", source=source_for(spec)[0], verification="compiled_rules")
        if result["status"] != "error":
            error = consistency(result["rows"], spec, totals) or ""
            result["checks"].append({"name": "business_rules", "passed": not error})
            if totals and dim != "total":
                result["checks"].append({"name": "additive_gmv_reconciliation", "passed": not error})
            if error:
                result.update(status="error", rows=[], error=error)
            else:
                result["status"] = "compiled"
                if dim == "total" and "gmv" in spec.metrics:
                    totals = {r["period"]: r["gmv"] for r in result["rows"]}
        evidence.append(result)
        trace.append({"event": "query", "id": result["id"], "status": result["status"],
                      "elapsed_ms": result["elapsed_ms"]})
        if result["status"] == "error":
            error = result["error"]
            break
    return {"status": "partial" if error else "completed", "error": error, "query_calls": calls,
            "elapsed": elapsed(), "evidence": evidence, "trace": trace}
