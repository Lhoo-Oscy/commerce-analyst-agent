from contextlib import closing

import pytest

from commerce_agent.oracle import PandasOracle
from commerce_agent.schemas import Metric, QuerySpec
from commerce_agent.service import AnalysisService
from commerce_agent.sql_guard import compare_rows


@pytest.mark.parametrize(("query", "amount"), [("商品件数至少2", 60), ("不同商品种数至少2", 60),
                                             ("整单金额（BRL）至少70", 80)])
def test_cohort(settings, query, amount):
    with closing(AnalysisService(settings)) as service:
        run = service.create(f"2018年8月{query}的订单量和销售额", "v2")
        assert run["status"] == "completed", run
        result = run["evidence"][0]
        assert result["status"] == "verified"
        assert result["rows"][0]["gmv"] == amount
        spec = QuerySpec.model_validate(result["spec"])
        assert not compare_rows(result["rows"], PandasOracle(settings.warehouse).answer(spec), spec.metrics)


def test_multiple_thresholds(settings):
    with closing(AnalysisService(settings)) as service:
        run = service.create("2018年8月商品件数至少2且不同商品种数至少2的订单量", "v2")
        assert run["status"] == "waiting" and not run["evidence"]


def test_all_metrics(settings):
    with closing(AnalysisService(settings)) as service:
        run = service.create("2018年7月订单数、商品件数、不同商品种数、单均件数、件单价、"
                             "最高商品单价、最低商品单价、迟到单数、有效交付单数、销售额、延迟交付率、客单价", "v2")
        result = run["evidence"][0]
        spec = QuerySpec.model_validate(result["spec"])
        assert len(spec.metrics) == len(Metric) == 12
        assert not compare_rows(result["rows"], PandasOracle(settings.warehouse).answer(spec), spec.metrics)
        assert result["rows"][0]["units_per_order"] == 1.5
        assert result["rows"][0]["sku_count"] == 2
