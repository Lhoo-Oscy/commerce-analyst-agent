import pandas as pd
import pytest
from commerce_agent.ingest import FILES, cents, import_olist, metadata
from commerce_agent.oracle import PandasOracle
from commerce_agent.queries import reference_sql
from commerce_agent.sql_guard import QueryEngine

def test_hand_calculated_fixture(settings, july):
    result = QueryEngine(settings.warehouse).run(reference_sql(july), july)
    assert result["status"] == "verified"
    assert result["rows"] == [{"period": "2018-07", "group_key": "全部",
                               "gmv": 250.0, "orders": 2, "aov": 125.0, "late_rate": 0.5}]
    assert PandasOracle(settings.warehouse).answer(july) == result["rows"]

def test_august_cross_category_and_missing_dates(settings, july):
    from commerce_agent.schemas import Period
    spec = july.model_copy(update={"periods": [Period(label="aug", start="2018-08-01", end="2018-09-01")]})
    result = QueryEngine(settings.warehouse).run(reference_sql(spec), spec)
    assert result["rows"][0] == {"period": "aug", "group_key": "全部",
                                 "gmv": 180.0, "orders": 4, "aov": 45.0, "late_rate": 0.5}
    by_category = spec.model_copy(update={"dimension": "category"})
    rows = QueryEngine(settings.warehouse).run(reference_sql(by_category), by_category)["rows"]
    assert sum(r["gmv"] for r in rows) == 180
    assert sum(r["orders"] for r in rows) == 5
    assert next(r for r in rows if r["group_key"] == "unknown")["late_rate"] is None

def test_empty_denominator(settings, july):
    spec = july.model_copy(update={"states": ["ZZ"]})
    row = QueryEngine(settings.warehouse).run(reference_sql(spec), spec)["rows"][0]
    assert row == {"period": "2018-07", "group_key": "全部", "gmv": 0, "orders": 0,
                   "aov": None, "late_rate": None}

def test_import_quality(settings):
    report = metadata(settings.warehouse)
    assert report["included_orders"] == 6
    assert report["delivered_without_items"] == 1
    assert report["eligible_late_orders"] == 4
    assert len(report["sha256"]) == 5

@pytest.mark.parametrize("value", ["NaN", "-1", "1.234", "inf", "not-money"])
def test_invalid_prices(value):
    with pytest.raises(ValueError):
        cents(value)

def test_duplicate_rejected_atomically(settings):
    path = settings.data_dir / "raw" / FILES["orders"][0]
    frame = pd.read_csv(path)
    pd.concat([frame, frame.iloc[:1]]).to_csv(path, index=False)
    original = settings.warehouse.read_bytes()
    with pytest.raises(ValueError, match="主键"):
        import_olist(path.parent, settings.warehouse)
    assert settings.warehouse.read_bytes() == original

def test_orphan_rejected(settings):
    path = settings.data_dir / "raw" / FILES["items"][0]
    frame = pd.read_csv(path)
    frame.loc[0, "order_id"] = "does-not-exist"
    frame.to_csv(path, index=False)
    with pytest.raises(ValueError, match="关联"):
        import_olist(path.parent, settings.warehouse)

def test_missing_csv(settings):
    (settings.data_dir / "raw" / FILES["products"][0]).unlink()
    with pytest.raises(FileNotFoundError):
        import_olist(settings.data_dir / "raw", settings.warehouse)


def test_same_calendar_day_delivery_is_not_late(settings):
    path = settings.data_dir / "raw" / FILES["orders"][0]
    frame = pd.read_csv(path, keep_default_na=False)
    frame.loc[frame.order_id == "o1", "order_delivered_customer_date"] = "2018-07-09 23:59:59"
    frame.to_csv(path, index=False)
    import_olist(path.parent, settings.warehouse, source_kind="synthetic_fixture")
    from commerce_agent.schemas import QuerySpec
    spec = QuerySpec.model_validate({"periods": [{"label": "jul", "start": "2018-07-01", "end": "2018-08-01"}], "metrics": ["late_rate"]})
    assert QueryEngine(settings.warehouse).run(reference_sql(spec), spec)["rows"][0]["late_rate"] == 0
