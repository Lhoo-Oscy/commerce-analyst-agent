from contextlib import closing

from commerce_agent.benchmark import benchmark, measure, summarize
from commerce_agent.oracle import PandasOracle
from commerce_agent.service import AnalysisService


def test_paired(settings):
    out = benchmark(settings, limit=1, legacy=True)
    assert len(out["results"]) == 4
    assert all(r["passed"] for r in out["results"])
    assert out["summary"]["verified"]["sql_executions"]["mean"] == 2
    assert out["summary"]["v2"]["tokens"]["mean"] is None
    assert not (settings.data_dir / "runs.sqlite").exists()


def test_grading(settings):
    with closing(AnalysisService(settings)) as service:
        oracle = PandasOracle(settings.warehouse)
        run = service.create("2018年7月销售额", "compiled")
        case = {"capability": "common", "id": "sample", "action": "analyze",
                "spec": run["plan"]["spec"].copy()}
        ok = measure(run, case, oracle)
        run["evidence"][0]["rows"][0]["gmv"] += 1
        bad = measure(run, case, oracle)
        assert ok["passed"] and bad["failure"] == "numeric"
        case["spec"]["states"] = ["SP"]
        assert measure(run, case, oracle)["failure"] == "filter"
        assert summarize([ok, bad])["passed"]["mean"] == 0.5
