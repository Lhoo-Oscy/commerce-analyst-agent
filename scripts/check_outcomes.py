"""Post hoc sensitivity only. Do not overwrite the frozen strict scores or rerun models."""
from collections import Counter
from contextlib import closing
from functools import lru_cache
from hashlib import sha256
import json
import sqlite3
import sys

from commerce_agent.config import ROOT, Settings
from commerce_agent.evaluate import grade
from commerce_agent.oracle import PandasOracle
from commerce_agent.schemas import QuerySpec
from live_eval import DATA, FILE, FREEZE, parent_target, valid_drill


def correct(run, case, oracle):
    if case["action"] != "analyze":
        return grade(run,case,oracle)[0]
    spec = {**case["spec"],"cohort":case.get("cohort")}
    if not run.get("report",{}).get("markdown") or not grade(run, {"spec":spec}, oracle)[0]:
        return False
    if case["capability"] == "diagnosis":
        return bool(run["report"].get("drilldown")) and valid_drill(run, case, oracle)
    return True


def main(stage):
    database = Settings.load().warehouse
    freeze = json.loads(FREEZE.read_bytes())
    assert sha256(database.read_bytes()).hexdigest() == freeze["warehouse"]
    assert sha256(FILE.read_bytes()).hexdigest() == freeze["cases"]
    oracle = PandasOracle(database)
    cached = lru_cache(maxsize=512)(lambda raw: PandasOracle.answer(oracle,QuerySpec.model_validate_json(raw)))
    oracle.answer = lambda spec: cached(spec.model_dump_json())
    cases = {c["id"]:c for c in map(json.loads,FILE.read_bytes().splitlines())}
    totals, good, recovered, records = Counter(),Counter(),Counter(),[]
    for row in map(json.loads,(DATA/f"live-{stage}.jsonl").read_bytes().splitlines()):
        c = cases[row["id"]]
        path = ROOT / "artifacts" / "live" / stage / str(row["worker"]) / "runs.sqlite"
        with closing(sqlite3.connect(path.as_uri()+"?mode=ro",uri=True)) as db:
            turns = [json.loads(db.execute("SELECT payload FROM runs WHERE id=?",[i]).fetchone()[0])
                     for i in row["runs"]]
        assert turns[0]["question"] == c["question"] and turns[0]["variant"] == row["variant"]
        ok = correct(turns[-1],c,oracle)
        if "follow" in c:
            ok = ok and len(turns)==2 and correct(turns[0],parent_target(c),oracle)
        key = (row["split"],row["capability"],row["variant"])
        totals[key] += 1
        good[key] += ok
        if ok and not row["passed"]:
            recovered[row["failure"]] += 1
        records.append({"id":row["id"],"variant":row["variant"],"strict":row["passed"],"target_present":ok})
    for k in sorted(totals):
        print(k,good[k],totals[k])
    print(stage,"new passes",recovered)
    (DATA/f"live-{stage}-outcomes.jsonl").write_bytes("".join(json.dumps(r)+"\n" for r in records).encode())


if __name__=="__main__":
    main(sys.argv[1])
