import pytest
from commerce_agent.config import Settings
from commerce_agent.ingest import demo_csvs, import_olist

@pytest.fixture
def settings(tmp_path):
    raw = demo_csvs(tmp_path / "raw")
    config = Settings(data_dir=tmp_path, mode="demo")
    import_olist(raw, config.warehouse, source_kind="synthetic_fixture")
    return config

@pytest.fixture
def july():
    from commerce_agent.schemas import QuerySpec
    return QuerySpec.model_validate({
        "periods": [{"label": "2018-07", "start": "2018-07-01", "end": "2018-08-01"}],
        "metrics": ["gmv", "orders", "aov", "late_rate"],
    })
