from contextlib import closing
import json
import sys

from fastapi.testclient import TestClient

from commerce_agent import api, cli
from commerce_agent.service import AnalysisService


def test_v2_endpoints(settings, monkeypatch, capsys):
    with closing(AnalysisService(settings)) as service:
        monkeypatch.setattr(api, "get_service", lambda: service)
        client = TestClient(api.app)
        for mode in ("v2", "compiled", "verified", "baseline"):
            out = client.post("/analyses", json={"question": "2018年7月销售额", "variant": mode}).json()
            assert out["status"] == "completed"
            if mode == "v2":
                child = client.post(f"/analyses/{out['id']}/follow", json={"answer": "只看收货州 SP"}).json()
                assert child["status"] == "completed"
                assert child["parent_id"] == out["id"]
                assert child["evidence"][0]["rows"][0]["gmv"] == 200
            assert "250.00" in client.get(f"/analyses/{out['id']}/report").text
    monkeypatch.setattr(sys, "argv", ["commerce-agent", "--data-dir", str(settings.data_dir),
                                     "--demo", "analyze", "2018年7月销售额", "--variant", "v2"])
    cli.main()
    assert json.loads(capsys.readouterr().out)["variant"] == "v2"
