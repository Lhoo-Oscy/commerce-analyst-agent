from dataclasses import replace
from langchain_core.messages import AIMessage
import pytest
from commerce_agent.models import DemoModel, ScriptedModel
from commerce_agent.queries import reference_sql
from commerce_agent.service import AnalysisService

def reply(name, args, ident="call"):
    return AIMessage(content="", tool_calls=[{"id": ident, "name": name, "args": args}])

def plan_reply(spec):
    return reply("create_analysis_plan", {"action": "analyze", "message": "ok",
                     "spec": spec.model_dump(mode="json"), "dimensions": ["total"]})

def query_reply(spec, sql=None, ident="query"):
    return reply("run_analysis_query", {"sql": sql or reference_sql(spec),
                                       "spec": spec.model_dump(mode="json")}, ident)

def finish_reply():
    return reply("finish_analysis", {"summary": "结果以查询证据为准。", "findings": [], "limitations": []}, "finish")

def test_full_graph(settings):
    service = AnalysisService(settings, DemoModel())
    run = service.create("比较2018年7月和2018年8月的成交商品金额，并按品类和地区分析变化")
    assert run["status"] == "completed", run.get("error")
    assert len(run["evidence"]) == 3
    assert run["model_calls"] <= 6
    total = next(c for c in run["report"]["comparisons"] if c["dimension"] == "total")
    assert total["delta"] == -70
    service.close()


@pytest.mark.parametrize("question, categories, gmv", [
    ("统计2018年7月 electronics 品类的成交商品金额", ["electronics"], 200),
    ("统计2018年7月品类为 ELECTRONICS 的成交商品金额", ["electronics"], 200),
    ("统计2018年7月品类 electronics、books 的成交商品金额", ["electronics", "books"], 250),
])
def test_demo_preserves_requested_category_filters(settings, question, categories, gmv):
    service = AnalysisService(settings)
    try:
        run = service.create(question)
        assert run["status"] == "completed"
        assert run["plan"]["spec"]["categories"] == categories
        assert run["plan"]["dimensions"] == ["total"]
        assert run["evidence"][0]["status"] == "verified"
        assert run["evidence"][0]["rows"][0]["gmv"] == gmv
    finally:
        service.close()


def test_demo_clarifies_unknown_category_and_accepts_the_correction(settings):
    service = AnalysisService(settings)
    try:
        run = service.create("统计2018年7月品类 electronics、unlisted 的成交商品金额")
        assert run["status"] == "waiting"
        assert not run["evidence"]
        resumed = service.resume(run["id"], "只看 books")
        assert resumed["status"] == "completed"
        assert resumed["plan"]["spec"]["categories"] == ["books"]
        assert resumed["evidence"][0]["rows"][0]["gmv"] == 50
    finally:
        service.close()


def test_demo_honors_month_grouping(settings):
    service = AnalysisService(settings)
    try:
        run = service.create("比较2018年7月和2018年8月成交商品金额，按月份分组")
        assert run["status"] == "completed"
        assert [item["spec"]["dimension"] for item in run["evidence"]] == ["total", "month"]
    finally:
        service.close()

def test_resume_after_restart(settings):
    service = AnalysisService(settings, DemoModel())
    run = service.create("成交订单量是多少？")
    assert run["status"] == "waiting"
    service.close()
    service = AnalysisService(settings, DemoModel())
    resumed = service.resume(run["id"], "2018年7月")
    assert resumed["status"] == "completed", resumed
    assert resumed["evidence"][0]["rows"][0]["orders"] == 2
    service.close()

def test_sql_error_repair(settings, july):
    service = AnalysisService(settings, ScriptedModel([
        plan_reply(july), query_reply(july, "SELECT absent FROM v_orders"),
        query_reply(july, ident="repair"), finish_reply()]))
    run = service.create("2018年7月全部指标")
    assert run["status"] == "completed"
    assert [e["status"] for e in run["evidence"]] == ["error", "verified"]
    service.close()

def test_metric_error_repair(settings, july):
    wrong = reference_sql(july).replace("AS gmv", "+1 AS gmv")
    service = AnalysisService(settings, ScriptedModel([
        plan_reply(july), query_reply(july, wrong), query_reply(july, ident="repair"), finish_reply()]))
    run = service.create("2018年7月全部指标")
    assert run["status"] == "completed"
    assert "核验" in run["evidence"][0]["error"]
    assert not run["evidence"][0]["rows"]
    service.close()

def test_retry_limit(settings, july):
    service = AnalysisService(settings, ScriptedModel([plan_reply(july)] +
        [query_reply(july, "SELECT absent FROM v_orders", str(i)) for i in range(4)]))
    run = service.create("2018年7月全部指标")
    assert run["status"] == "partial"
    assert "两次修正" in run["error"]
    service.close()

def test_model_budget_preserves_evidence(settings, july):
    service = AnalysisService(replace(settings, max_model_calls=2),
                              ScriptedModel([plan_reply(july), query_reply(july)]))
    run = service.create("2018年7月全部指标")
    assert run["status"] == "partial"
    assert run["model_calls"] == 2
    assert run["evidence"][0]["status"] == "verified"
    service.close()

def test_scope_drift(settings, july):
    other = july.model_copy(update={"states": ["SP"]})
    service = AnalysisService(settings, ScriptedModel([plan_reply(july), query_reply(other), finish_reply()]))
    run = service.create("2018年7月全部指标")
    assert run["status"] in ("partial", "error")
    assert "计划不一致" in run["evidence"][0]["error"]
    service.close()

def test_model_error_sanitized(settings):
    service = AnalysisService(settings, ScriptedModel([RuntimeError("secret credential")]))
    run = service.create("2018年7月成交金额")
    assert run["status"] == "error"
    assert "secret" not in str(run)
    service.close()

def test_unsupported(settings):
    service = AnalysisService(settings, DemoModel())
    assert service.create("2010年7月成交商品金额")["status"] == "unsupported"
    assert service.create("2018年8月退款金额")["status"] == "unsupported"
    service.close()
