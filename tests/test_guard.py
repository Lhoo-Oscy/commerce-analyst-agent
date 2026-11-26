import time
import pytest
from commerce_agent.queries import reference_sql
from commerce_agent.sql_guard import QueryEngine, QueryError

@pytest.mark.parametrize("sql", [
    "DELETE FROM v_orders", "DROP TABLE fact_orders", "SELECT 1; DELETE FROM fact_orders",
    "SELECT * FROM fact_orders", "SELECT * FROM raw_orders", "SELECT * FROM sqlite_master",
    "PRAGMA table_info(v_orders)", "ATTACH DATABASE 'x' AS x",
    "SELECT load_extension('x')", "SELECT readfile('x')", "SELECT randomblob(100000000)",
    "WITH RECURSIVE t(x) AS (SELECT 1 UNION ALL SELECT x+1 FROM t) SELECT * FROM t",
    "SELECT * FROM main.v_orders",
])
def test_denies_unsafe_sql(settings, sql):
    with pytest.raises(QueryError):
        QueryEngine(settings.warehouse).execute(sql)

def test_cte_authorizer(settings):
    result = QueryEngine(settings.warehouse).execute(
        "WITH orders AS (SELECT order_id FROM v_orders) SELECT COUNT(*) AS n FROM orders")
    assert result["rows"] == [{"n": 6}]

def test_column_error(settings):
    with pytest.raises(QueryError, match="no such column"):
        QueryEngine(settings.warehouse).execute("SELECT absent FROM v_orders")

def test_duplicate_count_detected(settings, july):
    sql = reference_sql(july).replace("COUNT(DISTINCT order_id)", "COUNT(order_id)").replace(
        "FROM v_orders", "FROM v_items").replace("gmv_cents", "price_cents")
    result = QueryEngine(settings.warehouse).run(sql, july)
    assert result["status"] == "error"
    assert "核验" in result["error"]

def test_sum_distinct_detected(settings, july):
    sql = reference_sql(july).replace("FROM v_orders", "FROM v_items").replace(
        "SUM(gmv_cents)", "SUM(DISTINCT price_cents)")
    assert QueryEngine(settings.warehouse).run(sql, july)["status"] == "error"

def test_truncation(settings, july):
    spec = july.model_copy(update={"dimension": "state"})
    result = QueryEngine(settings.warehouse, max_rows=1).run(reference_sql(spec), spec)
    assert result["truncated"]
    assert result["status"] == "error"
    assert not result["rows"]


@pytest.mark.parametrize("verify", [True, False])
@pytest.mark.parametrize("column_change, replacement, message", [
    (" AS period", " AS period, 'diagnostic value' AS extra", "输出列只能包含"),
    (" AS late_rate", " AS wrong_rate", "缺少输出列"),
    ("'全部' AS group_key", "1 AS group_key", "必须为非空文本"),
    ("COALESCE(SUM(gmv_cents),0)/100.0 AS gmv", "'200' AS gmv", "指标列必须是有限数值"),
])
def test_rejects_results_outside_the_output_schema(settings, july, verify, column_change, replacement, message):
    sql = reference_sql(july).replace(column_change, replacement)
    result = QueryEngine(settings.warehouse).run(sql, july, verify=verify)
    assert result["status"] == "error"
    assert message in result["error"]
    assert not result["rows"]
    assert not result["columns"]

def test_deadline(settings):
    with pytest.raises(QueryError, match="超时"):
        QueryEngine(settings.warehouse).execute("SELECT COUNT(*) FROM v_orders",
                                                deadline=time.monotonic() - 1)

def test_expensive_query_interrupts(settings):
    sql = "SELECT COUNT(*) FROM " + ",".join(f"v_items t{i}" for i in range(9))
    with pytest.raises(QueryError, match="超时"):
        QueryEngine(settings.warehouse, seconds=0.002).execute(sql)

def test_baseline_skips_semantic_check(settings, july):
    sql = reference_sql(july).replace("AS gmv", "+100 AS gmv")
    result = QueryEngine(settings.warehouse).run(sql, july, verify=False)
    assert result["status"] == "executed_unverified"
    assert not any(c["name"] == "metric_reference" for c in result["checks"])
