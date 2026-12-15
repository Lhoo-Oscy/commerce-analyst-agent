from contextlib import closing
from copy import deepcopy

import pytest

from commerce_agent.benchmark import score
from commerce_agent.oracle import PandasOracle
from commerce_agent.service import AnalysisService


def test_requirements_and_auxiliary(settings):
    with closing(AnalysisService(settings)) as service:
        run = service.create("2018年7月销售额、订单数和客单价", "v2")
    oracle = PandasOracle(settings.warehouse)
    case = dict(action="analyze", capability="common", spec={**run["plan"]["spec"], "metrics":["aov"]})
    assert score(run, case, oracle)[1] == "metrics"
    expanded = dict(case, allowed_auxiliary=["gmv","orders"])
    assert score(run, expanded, oracle)[1] is None
    assert score(run, dict(case, allowed_auxiliary=["gmv"]), oracle)[1] == "metrics"
    with pytest.raises(ValueError):
        score(run, dict(case, allowed_auxiliary=["aov"]), oracle)
    missing = deepcopy(run)
    missing["plan"]["spec"]["metrics"].remove("aov")
    assert score(missing, expanded, oracle)[1] == "metrics"
    run["evidence"][0]["rows"][0]["gmv"] += 1
    assert score(run, expanded, oracle)[1] == "evidence"


def test_single_group(settings):
    with closing(AnalysisService(settings)) as service:
        run = service.create("2018年7月 SP 按地区销售额", "v2")
    oracle = PandasOracle(settings.warehouse)
    run["plan"]["dimensions"] = ["state"]
    run["evidence"] = [e for e in run["evidence"] if e["spec"]["dimension"]=="state"]
    case = dict(action="analyze", capability="common", spec=run["plan"]["spec"].copy())
    assert score(run, case, oracle)[1] == "dimension"
    case["allowed_auxiliary"] = []
    assert score(run, case, oracle)[1] is None
    case["spec"]["states"] = ["RJ"]
    assert score(run, case, oracle)[1] == "filter"
    case["spec"]["states"] = ["SP"]
    run["evidence"][0]["rows"][0]["group_key"] = "RJ"
    assert score(run, case, oracle)[1] == "numeric"


def test_drill_auxiliaries(settings):
    with closing(AnalysisService(settings)) as s:
        r = s.create("诊断2018年7月和2018年8月的销售额与订单量，按品类下钻到地区", "v2")
    case = dict(action="analyze", capability="diagnosis", allowed_auxiliary=["orders"],
                spec={**r["plan"]["spec"], "metrics":["gmv"], "dimension":"category"})
    oracle = PandasOracle(settings.warehouse)
    assert score(r, case, oracle)[1] is None
    r["evidence"][-1]["rows"][0]["gmv"] += 1
    assert score(r, case, oracle)[1] == "evidence"
