import pytest

from commerce_agent.queries import reference_sql
from commerce_agent.schemas import Metric
from commerce_agent.semantic import REGISTRY, source_for, expression


def test_registry(july):
    assert set(Metric) <= REGISTRY.keys()
    assert REGISTRY["aov"].dependencies == ("gmv", "orders")
    assert source_for(july) == ("v_orders", "gmv_cents")
    sql = reference_sql(july.model_copy(update={"categories": ["electronics"]}))
    assert "SUM(price_cents)" in sql and "COUNT(DISTINCT order_id)" in sql
    with pytest.raises(ValueError, match="成环"):
        expression("aov", "price_cents", ("aov",))
