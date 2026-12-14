from collections import Counter
import json
from pathlib import Path

from commerce_agent.schemas import QuerySpec


def test_manifest():
    path = Path(__file__).resolve().parents[1] / "evaluation" / "v2.jsonl"
    records = [json.loads(line) for line in path.read_text("utf8").splitlines()]
    assert len({r["id"] for r in records}) == len({r["question"] for r in records}) == len(records) == 150
    assert Counter(r["split"] for r in records) == {"dev": 80, "validation": 30, "test": 40}
    assert Counter(r["category"] for r in records) == {
        "metric": 20, "join": 20, "time": 15, "multi": 15, "follow": 15, "explore": 15,
        "clarify": 15, "robust": 15, "boundary": 10, "anomaly": 10}
    families = {}
    for record in records:
        assert families.setdefault(record["family"], record["split"]) == record["split"]
        if record["action"] == "analyze":
            QuerySpec.model_validate(record["spec"])
        else:
            assert record["action"] in {"clarify", "unsupported"} and "spec" not in record
    assert len(families) == 30
