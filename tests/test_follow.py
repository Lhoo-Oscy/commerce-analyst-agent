from contextlib import closing
import pytest
from commerce_agent.service import AnalysisService


def test_follow(settings):
    with closing(AnalysisService(settings)) as s:
        parent = s.create("2018年7月销售额", "v2")
        child = s.follow(parent["id"], "只看收货州 SP")
        assert child["parent_id"] == parent["id"]
        assert child["evidence"][0]["rows"][0]["gmv"] == 200
        changed = s.follow(child["id"], "时间改成2018年8月")
        final = s.follow(changed["id"], "改看客单价")
        assert final["plan"]["spec"]["states"] == ["SP"]
        assert final["evidence"][0]["rows"][0]["aov"] == (80 + 10) / 2
        both = s.follow(final["id"], "和上个月相比呢？")
        assert len(both["report"]["comparisons"]) == 1
        assert s.store.get(parent["id"]) == parent
        with pytest.raises(ValueError):
            s.follow(parent["id"], "再分析一下")
        parent["dataset_id"] = "other"
        s.store.put(parent)
        with pytest.raises(ValueError, match="版本"):
            s.follow(parent["id"], "改看客单价")
