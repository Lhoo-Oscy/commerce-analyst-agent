from dataclasses import replace
import time
from langchain_core.messages import AIMessage
from commerce_agent.models import ScriptedModel
from commerce_agent.queries import reference_sql
from commerce_agent.service import AnalysisService
from commerce_agent.storage import utc_now

def plan(spec):
    return AIMessage(content="", tool_calls=[{"id": "p", "name": "create_analysis_plan", "args": {
        "action": "analyze", "message": "ok", "spec": spec.model_dump(mode="json"), "dimensions": ["total"]}}])

def test_sql_budget_with_multiple_calls(settings, july):
    calls = [{"id": str(i), "name": "run_analysis_query", "args": {
        "sql": reference_sql(july), "spec": july.model_dump(mode="json")}} for i in range(2)]
    service = AnalysisService(replace(settings, max_queries=1), ScriptedModel(
        [plan(july), AIMessage(content="", tool_calls=calls)]))
    run = service.create("2018年7月全部指标")
    assert run["status"] == "partial"
    assert run["query_calls"] == 1
    assert len(run["evidence"]) == 1
    assert "SQL" in run["error"]
    service.close()

def test_task_budget_after_model_call(settings, july):
    class SlowModel(ScriptedModel):
        def invoke(self, messages, **kwargs):
            time.sleep(0.02)
            return super().invoke(messages, **kwargs)
    service = AnalysisService(replace(settings, task_seconds=0.001), SlowModel([plan(july)]))
    run = service.create("2018年7月全部指标")
    assert run["status"] == "partial"
    assert run["query_calls"] == 0
    assert "时间上限" in run["error"]
    service.close()

def test_running_becomes_interrupted_on_restart(settings):
    service = AnalysisService(settings, ScriptedModel([]))
    service.store.put({"id": "crashed", "created": utc_now(), "status": "running"})
    service.close()
    service = AnalysisService(settings, ScriptedModel([]))
    assert service.store.get("crashed")["status"] == "interrupted"
    service.close()
