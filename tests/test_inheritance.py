from contextlib import closing
from copy import deepcopy

import pytest
from commerce_agent.follow import resolve
from commerce_agent.service import AnalysisService


def test_ba_filter_and_custom_label(settings):
    with closing(AnalysisService(settings)) as service:
        first = service.create("2018年7月 BA 订单数", "v2")
        first["plan"]["spec"]["periods"][0]["label"] = "七月"
        first["plan"]["dimensions"] = ["state"]
        first["plan"]["spec"]["dimension"] = "state"
        service.store.put(first)
        expected = deepcopy(first["plan"]["spec"])
        expected["metrics"] = ["aov"]
        result = service.follow(first["id"], "改看客单价")
        assert result["status"] == "completed" and result["model_calls"] == 0
        assert result["plan"]["spec"] == expected and expected["states"] == ["BA"]
        assert result["evidence"][0]["spec"] == expected
        assert result["edited_fields"] == ["metrics"]
        assert service.store.get(first["id"]) == first


def test_edits(settings):
    with closing(AnalysisService(settings)) as service:
        first = service.create("2018年7月订单量", "v2")
        scoped = service.follow(first["id"], "只看品类electronics")
        scoped = service.follow(scoped["id"], "只看收货州 SP")
        updated = service.follow(scoped["id"], "换成客单价")
        assert updated["plan"]["spec"]["categories"] == ["electronics"]
        assert updated["plan"]["spec"]["states"] == ["SP"]
        assert updated["model_calls"] == 0
        assert service.follow(updated["id"], "时间改成2015年7月")["status"] == "unsupported"
        with pytest.raises(ValueError):
            service.follow(first["id"], "只看收货州 ZZ")
        with pytest.raises(ValueError):
            service.follow(first["id"], "品类 not_real")
        with pytest.raises(ValueError):
            service.follow(first["id"], "改看客单价并换到八月")
        january, _ = resolve(first, "时间改成2018年1月")
        previous, _ = resolve({**first, "plan":january}, "环比")
        assert previous["spec"]["periods"][0]["start"] == "2017-12-01"
