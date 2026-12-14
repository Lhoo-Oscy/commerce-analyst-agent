"""Small hand-checkable negative controls, independent of actual LLM error rates."""
from commerce_agent.schemas import Metric
from commerce_agent.queries import reference_sql
from commerce_agent.sql_guard import QueryEngine


def test_injected_queries(settings, july):
    engine = QueryEngine(settings.warehouse)
    spec = july.model_copy(update={"dimension": "category", "metrics": [Metric.GMV, Metric.ORDERS, Metric.AOV]})
    correct = reference_sql(spec)
    candidates = {
        "equal_price_dedup": correct.replace("SUM(price_cents)", "SUM(DISTINCT price_cents)"),
        "items_as_orders": correct.replace("COUNT(DISTINCT order_id)", "COUNT(*)"),
        "wrong_aov": correct.replace("NULLIF(COUNT(DISTINCT order_id),0)", "NULLIF(COUNT(*),0)"),
        "missing_group": correct + " LIMIT 1",
        "wrong_period": correct.replace("2018-08-01", "2018-07-02"),
    }
    for name, sql in candidates.items():
        assert engine.run(sql, spec, verify=False)["status"] == "executed_unverified", name
        rejected = engine.run(sql, spec)
        assert rejected["status"] == "error" and not rejected["rows"], name
        assert rejected["checks"][-1]["name"] == "metric_reference"
    for sql in (correct, correct.replace("COUNT(DISTINCT order_id)", "count(distinct order_id)")):
        assert engine.run(sql, spec)["status"] == "verified"
