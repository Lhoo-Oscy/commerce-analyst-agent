from langchain_core.messages import AIMessage
from commerce_agent.models import ScriptedModel, DemoModel
from commerce_agent.service import AnalysisService
from commerce_agent.queries import reference_sql
from commerce_agent.report import build_report


def call(name, args, ident):
    return AIMessage(content="", tool_calls=[{"id": ident, "name": name, "args": args}])


def test_missing_time_does_not_let_model_guess(settings):
    service = AnalysisService(settings, ScriptedModel([]))
    run = service.create("哪些收货州的配送延迟比较严重？")
    assert run["status"] == "waiting"
    assert run["model_calls"] == 0
    service.close()


def test_outside_data_range_is_not_clarification(settings):
    service = AnalysisService(settings, ScriptedModel([]))
    run = service.create("2026年8月的成交商品金额是多少？")
    assert run["status"] == "unsupported"
    assert run["model_calls"] == 0
    service.close()


def test_invalid_report_reference_gets_repair_feedback(settings, july):
    plan = call("create_analysis_plan", {"action": "analyze", "message": "ok",
        "spec": july.model_dump(mode="json"), "dimensions": ["total"]}, "p")
    query = call("run_analysis_query", {"spec": july.model_dump(mode="json"), "sql": reference_sql(july)}, "q")
    bad = call("finish_analysis", {"summary": "", "findings": [{
        "query_id": "q99", "period": "2018-07", "group_key": "全部", "metric": "gmv",
        "observation": "不存在的引用"}], "limitations": []}, "bad")
    good = call("finish_analysis", {"summary": "", "findings": [], "limitations": []}, "good")
    service = AnalysisService(settings, ScriptedModel([plan, query, bad, good]))
    run = service.create("2018年7月全部指标")
    assert run["status"] == "completed"
    assert run["model_calls"] == 4
    assert not run["report"]["rejected_citations"]
    service.close()


def test_plain_model_reply_is_reprompted_within_budget(settings, july):
    replies = [
        call("create_analysis_plan", {"action": "analyze", "message": "ok",
             "spec": july.model_dump(mode="json"), "dimensions": ["total"]}, "p"),
        AIMessage(content="我直接给出答案。"),
        call("run_analysis_query", {"spec": july.model_dump(mode="json"), "sql": reference_sql(july)}, "q"),
        call("finish_analysis", {"summary": "", "findings": [], "limitations": []}, "f"),
    ]
    service = AnalysisService(settings, ScriptedModel(replies))
    assert service.create("2018年7月全部指标")["status"] == "completed"
    service.close()


def test_summary_direction_comes_from_values_not_model(settings):
    service = AnalysisService(settings, DemoModel())
    run = service.create("比较2018年7月和2018年8月的成交商品金额、订单量和客单价")
    report = build_report(run["question"], run["plan"], run["evidence"],
                          {"summary": "订单量下降99999。", "findings": [], "limitations": []})
    assert "成交商品金额下降" in report["summary"]
    assert "成交订单量上升" in report["summary"]
    assert "客单价下降" in report["summary"]
    assert "99999" not in report["markdown"]
    service.close()
