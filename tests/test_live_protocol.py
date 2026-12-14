from contextlib import closing
from importlib.util import module_from_spec, spec_from_file_location

from commerce_agent.config import ROOT
from commerce_agent.oracle import PandasOracle
from commerce_agent.service import AnalysisService

spec = spec_from_file_location("live_eval", ROOT / "scripts/live_eval.py")
live = module_from_spec(spec)
spec.loader.exec_module(live)


def test_partitions():
    first, test = live.tasks("paired"), live.tasks("test")
    assert (len(first), len(test)) == (380, 115)
    def ids(group):
        return {c["id"] for c, _ in group}
    assert not ids(first) & ids(test)
    assert len(ids(first) | ids(test)) == 150
    assert all(m == "v2" for c, m in first+test if c["capability"] != "common")


def test_drill_gate(settings):
    with closing(AnalysisService(settings)) as s:
        r = s.create("诊断2018年7月和2018年8月的销售额变化，按品类下钻到地区", "v2")
        target = {"spec": r["evidence"][1]["spec"]}
        oracle = PandasOracle(settings.warehouse)
        assert live.valid_drill(r, target, oracle)
        r["evidence"][-1]["rows"][0]["gmv"] += 1
        assert not live.valid_drill(r, target, oracle)
