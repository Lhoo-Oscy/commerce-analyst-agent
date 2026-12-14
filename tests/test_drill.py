from contextlib import closing
from dataclasses import replace

from commerce_agent.service import AnalysisService

Q = "诊断2018年7月和2018年8月的销售额变化，按品类下钻到地区"


def test_drill(settings):
    with closing(AnalysisService(settings)) as service:
        run = service.create(Q, "v2")
        assert run["status"] == "completed"
        child = run["evidence"][-1]
        assert child["drill"]["category"] == "electronics"
        assert child["drill"]["delta"] == -100
        assert child["spec"]["states"] == []
        assert child["checks"][-1] == {"name": "drill_reconciliation", "passed": True}
        assert run["report"]["drilldown"]["parent"] == "q2"
        assert "electronics" in run["report"]["summary"]
        assert run["model_calls"] == 1 and run["query_calls"] <= 4
        assert not service.create(Q, "compiled")["report"].get("drilldown")
    with closing(AnalysisService(replace(settings, max_queries=3))) as service:
        assert service.create(Q, "v2")["status"] == "partial"
