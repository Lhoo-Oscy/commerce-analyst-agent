from fastapi.testclient import TestClient
import pytest
from commerce_agent import api
from commerce_agent.evaluate import grade
from commerce_agent.models import DemoModel
from commerce_agent.oracle import PandasOracle
from commerce_agent.report import build_report
from commerce_agent.service import AnalysisService

def test_api(settings):
    service = AnalysisService(settings, DemoModel())
    original = api.get_service
    api.get_service = lambda: service
    try:
        client = TestClient(api.app)
        assert client.get("/analyses/missing").status_code == 404
        assert client.post("/analyses", json={"question": ""}).status_code == 422
        run = client.post("/analyses", json={"question": "订单量是多少？"}).json()
        assert run["status"] == "waiting"
        resumed = client.post(f"/analyses/{run['id']}/resume", json={"answer": "2018年7月"}).json()
        assert resumed["status"] == "completed"
        assert client.get(f"/analyses/{run['id']}").json()["id"] == run["id"]
        assert "查询证据" in client.get(f"/analyses/{run['id']}/report").text
        assert client.post(f"/analyses/{run['id']}/resume", json={"answer": "再来"}).status_code == 409
    finally:
        api.get_service = original
        service.close()

def test_invalid_citation():
    report = build_report("q", None, [], {
        "summary": "金额999999。", "findings": [{"query_id": "invented", "period": "x",
        "group_key": "全部", "metric": "gmv", "observation": "invented"}], "limitations": []})
    assert report["rejected_citations"]
    assert "999999" not in report["markdown"]

def test_eval(settings, july):
    service = AnalysisService(settings, DemoModel())
    run = service.create("2018年7月成交商品金额、成交订单量、客单价和延迟交付率")
    case = {"action": "analyze", "spec": july.model_dump(mode="json")}
    assert grade(run, case, PandasOracle(settings.warehouse))[0]
    assert not grade({**run, "status": "partial"}, case, PandasOracle(settings.warehouse))[0]
    service.close()

def test_busy(settings):
    from commerce_agent.service import BusyError
    service = AnalysisService(settings, DemoModel())
    with service.exclusive():
        with pytest.raises(BusyError):
            service.create("2018年7月成交商品金额")
    service.close()

def test_case_set():
    import json
    from collections import Counter
    from commerce_agent.config import ROOT
    payload = json.loads((ROOT / "evaluation" / "cases.json").read_text(encoding="utf-8"))
    assert len(payload["cases"]) == 40
    assert Counter(c["split"] for c in payload["cases"]) == {"dev": 20, "holdout": 20}
    assert Counter(c["category"] for c in payload["cases"]) == {
        "metric": 12, "join": 8, "comparison": 8, "clarification": 6, "boundary": 6}
