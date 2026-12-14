from contextlib import closing
from dataclasses import replace

from commerce_agent.router import consistency, conflict
from commerce_agent.schemas import AnalysisPlan
from commerce_agent.service import AnalysisService


def test_routed(settings):
    with closing(AnalysisService(settings)) as service:
        waiting = service.create("销售额是多少", "v2")
        run = service.resume(waiting["id"], "2018年7月")
        assert run["status"] == "completed"
        assert run["model_calls"] == run["query_calls"] == 1
        assert run["evidence"][0]["rows"][0]["gmv"] == 250
        assert run["evidence"][0]["status"] == "compiled"
        assert "250.00" in run["report"]["summary"]
        assert service.create("2018年7月利润", "v2")["status"] == "unsupported"
        for mode, count in [("baseline", 1), ("verified", 2), ("compiled", 1)]:
            run = service.create("2018年7月销售额", mode)
            assert run["evidence"][0]["sql_executions"] == count


def test_combined(settings):
    q = "2018年7月和2018年8月按品类和地区分析销售额"
    with closing(AnalysisService(settings)) as service:
        run = service.create(q, "v2")
        assert run["status"] == "completed" and run["query_calls"] == 3
        assert len(run["report"]["drivers"]) == 2
        assert run["evidence"][1]["checks"][-1]["name"] == "additive_gmv_reconciliation"
    with closing(AnalysisService(replace(settings, max_queries=1))) as service:
        assert service.create(q, "compiled")["status"] == "partial"


def test_day_and_unavailable(settings):
    with closing(AnalysisService(settings)) as service:
        r = service.create("2018年7月1日的销售额", "v2")
        assert r["evidence"][0]["rows"][0]["gmv"] == 200
        assert service.create("2018年7月32日订单量", "v2")["status"] == "waiting"
        assert service.create("2018年7月广告支出", "v2")["status"] == "unsupported"
        assert service.create("2018年7月转化率", "compiled")["query_calls"] == 0


def test_adjacent_filters(settings):
    with closing(AnalysisService(settings)) as s:
        result = s.create("2018年8月收货州 RJ 品类 electronics 的销售额", "v2")
        assert result["status"] == "completed"
        assert result["evidence"][0]["rows"][0]["gmv"] == 20


def test_average_alias(settings):
    with closing(AnalysisService(settings)) as s:
        result = s.create("2018年7月平均订单金额", "v2")
        assert result["status"] == "completed"
        assert result["plan"]["spec"]["metrics"] == ["aov"]


def test_rules(july):
    plan = AnalysisPlan(action="analyze", message="", spec=july)
    assert conflict("SP 州销售额", plan) == "收货州"
    assert conflict("2018年8月销售额", plan) == "时间"
    assert conflict("按地区分析", plan) == "分组"
    assert conflict("品类 electronics", plan) == "品类"
    assert consistency([{"period": "2018-07", "late_rate": 2}], july, {})
    assert consistency([{"period": "2018-07", "gmv": 8, "orders": 2, "aov": 8}], july, {})
