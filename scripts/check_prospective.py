"""Replay recorded scores and verify unchanged fields from local traces, with no model."""
import json
from contextlib import closing
from pathlib import Path
import sqlite3

import prospective as protocol
from commerce_agent.config import ROOT, source_hash
from commerce_agent.oracle import PandasOracle


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def main():
    directory = ROOT / "artifacts" / "prospective"
    warehouse = directory / "warehouse.sqlite"
    data = protocol.records(protocol.DATA / "prospective-results.jsonl")
    cases = protocol.records(protocol.FILE)
    require(len(cases) == len(data) == 16, "incomplete results")
    manifest = dict(model=protocol.MODEL, thinking=False, cases=protocol.digest(protocol.FILE),
                    source=source_hash(), runner=protocol.digest(Path(protocol.__file__)),
                    warehouse=protocol.digest(warehouse))
    oracle = PandasOracle(warehouse)
    seen = set()
    with closing(sqlite3.connect((directory / "runs.sqlite").as_uri() + "?mode=ro", uri=True)) as db:
        for case, result in zip(cases, data):
            label = case["id"]
            require(result["id"] == label and result["manifest"] == manifest, label)
            targets = [case, case["after"]] if "after" in case else [case]
            require(len(result["turns"]) == len(targets), label)
            runs = []
            for target, turn in zip(targets, result["turns"]):
                require(turn["run"] not in seen, label)
                seen.add(turn["run"])
                row = db.execute("SELECT payload FROM runs WHERE id=?", (turn["run"],)).fetchone()
                require(row is not None, label)
                run = json.loads(row[0])
                require(protocol.assess(run, target, oracle) == turn, label)
                runs.append(run)
            for rule in ("strict", "revised"):
                require(result[rule] == all(t[rule + "_error"] is None for t in result["turns"]), label)
            if len(runs) == 2:
                first, second = runs
                require(second["parent_id"] == first["id"] and second["model_calls"] == 0, label)
                before, after = first["plan"], second["plan"]
                fields = {k for k, v in case["spec"].items() if v != case["after"]["spec"][k]}
                require(set(second["edited_fields"]) == fields, label)
                for key, value in before["spec"].items():
                    if key not in fields:
                        require(after["spec"][key] == value, f"{label}: {key}")
                if "dimension" not in fields:
                    require(before["dimensions"] == after["dimensions"], label)
    print("Verified", len(seen), "turns. Tasks passing strict / revised:",
          sum(r["strict"] for r in data), sum(r["revised"] for r in data))


if __name__ == "__main__":
    main()
