"""Summarize immutable runs with explicit denominators and paired outcomes."""
from collections import Counter
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
from math import ceil
from pathlib import Path
from statistics import median
import sys

ROOT = Path(__file__).resolve().parents[1] / "evaluation"
MODES = ["baseline", "verified", "compiled", "v2"]


def cost(row):
    t = datetime.fromisoformat(row["started"]).astimezone(timezone(timedelta(hours=8)))
    peak = t.weekday() < 5 and (9 <= t.hour < 12 or 14 <= t.hour < 18)
    return (row["hits"]*0.02 + row["input"]-row["hits"] + 4*row["output"]) * (2 if peak else 1)/1e6


def stats(rows):
    times = sorted(r["seconds"] for r in rows)
    totals = {k:sum(r[k] for r in rows) for k in ("input","output","hits","model_calls","receipts",
                                                "sql_executions","query_attempts")}
    return {**totals, "n":len(rows), "ok":sum(r["passed"] for r in rows),
            "requested":sum(r["model_calls"]>0 for r in rows),
            "requested_ok":sum(r["model_calls"]>0 and r["passed"] for r in rows),
            "tokens":totals["input"]+totals["output"],
            "p50":median(times), "p95":times[ceil(.95*len(times))-1],
            "cost_cny":round(sum(cost(r) for r in rows),6),
            "errors":dict(Counter(r["failure"] for r in rows if not r["passed"]))}


def summarize(stage):
    lock = json.loads((ROOT / "live-lock.json").read_bytes())
    raw = (ROOT / "reviewed.jsonl").read_bytes()
    assert sha256(raw).hexdigest() == lock["cases"]
    cases = [c for c in map(json.loads,raw.splitlines()) if (stage=="test")== (c["split"]=="test")]
    expected = {(c["id"],m) for c in cases for m in (MODES if c["capability"]=="common" else ["v2"])}
    file = (ROOT / f"live-{stage}.jsonl").read_bytes()
    rows = list(map(json.loads,file.splitlines()))
    assert expected == {(r["id"],r["variant"]) for r in rows} and len(rows) == len(expected)
    assert all(0 <= r["hits"] <= r["input"] and r["receipts"] <= r["model_calls"] for r in rows)
    results = {"sha256":sha256(file).hexdigest(), "total":stats(rows), "splits":{}}
    for split in sorted({r["split"] for r in rows}):
        part = [r for r in rows if r["split"] == split]
        common = {v:{r["id"]:r for r in part if r["variant"]==v and r["capability"]=="common"} for v in MODES}
        aggregate = {v:stats(list(items.values())) for v,items in common.items()}
        for cap in sorted({r["capability"] for r in part} - {"common"}):
            aggregate["v2_"+cap] = stats([r for r in part if r["capability"]==cap])
        aggregate["v2_overall"] = stats([r for r in part if r["variant"]=="v2"])
        pairs = {}
        for a,b in zip(MODES, MODES[1:]):
            counts = Counter((common[a][key]["passed"],common[b][key]["passed"]) for key in common[a])
            pairs[a+"->"+b] = dict(gain=counts[False,True],loss=counts[True,False],
                                   both=counts[True,True],neither=counts[False,False])
        results["splits"][split] = dict(scores=aggregate,pairs=pairs)
    print(stage, results["total"])
    for name, split in results["splits"].items():
        print(name,split["pairs"])
        for key, v in split["scores"].items():
            print(key,*(v[k] for k in ("ok","n","requested","requested_ok","tokens","p50","p95","errors")))
    path = ROOT / f"live-{stage}-summary.json"
    path.write_bytes((json.dumps(results,indent=2)+"\n").encode())


if __name__ == "__main__":
    summarize(sys.argv[1])
