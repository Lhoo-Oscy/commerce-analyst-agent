"""Audit every task against the frozen authoring manifest and local Olist snapshot."""
from collections import Counter
from datetime import date, timedelta
from hashlib import sha256
import json
import sqlite3

from build_v2_cases import cases
from commerce_agent.config import ROOT
from commerce_agent.oracle import PandasOracle
from commerce_agent.queries import reference_sql
from commerce_agent.schemas import QuerySpec
from commerce_agent.sql_guard import QueryEngine, compare_rows

BASE = ROOT / "evaluation"
MISSING = [("2017-05-25", "RS"), ("2017-11-28", "SP"), ("2018-06-08", "SP"),
           ("2018-06-20", "SP"), ("2018-07-01", "SP")]


def revise(case):
    family = case["family"]
    if family == "anomaly_missing":
        day, state = MISSING[int(case["id"].split("-")[-1])-1]
        case["question"] = f"{day} 收货州 {state} 的订单量、客单价和延迟交付率"
        case["spec"].update(states=[state], periods=[dict(label="day", start=day,
                                     end=str(date.fromisoformat(day)+timedelta(days=1)))])
    if family in ("robust_typo", "robust_colloquial"):
        case["question"] = case["question"].split("（")[0]
    if family == "clarify_scope":
        case["question"] = case["question"].split("品类")[0]+"只统计某一个指定品类的销售额，具体品类待补充。"
    if family == "multi_change":
        case["question"] += "，列全每个品类的两期金额。"
    return case


def main():
    raw = (BASE/"v2.jsonl").read_bytes()
    old = [json.loads(line) for line in raw.splitlines()]
    assert old == cases()
    rows = [revise(c) for c in cases()]
    assert [r for r in old if r["split"]=="test"] == [r for r in rows if r["split"]=="test"]
    assert len({r["question"] for r in rows}) == len(rows) == 150
    assert not set(c["question"] for c in json.loads((BASE/"cases.json").read_bytes())["cases"]) & {
        r["question"] for r in rows}
    warehouse = ROOT / "data/warehouse.sqlite"
    engine, oracle = QueryEngine(warehouse), PandasOracle(warehouse)
    db = sqlite3.connect(warehouse.as_uri()+"?mode=ro", uri=True)
    checks = []
    families = {}
    for r, prior in zip(rows, old):
        assert families.setdefault(r["family"],r["split"]) == r["split"]
        rec = dict(id=r["id"], changed=r!=prior, action=r["action"], split=r["split"])
        if r["action"] == "analyze":
            spec = QuerySpec.model_validate({**r["spec"], "cohort":r.get("cohort")})
            sql = engine.execute(reference_sql(spec))
            expected = oracle.answer(spec)
            assert not sql["truncated"] and not compare_rows(sql["rows"],expected,spec.metrics),r["id"]
            rec.update(groups=len(expected), reference="SQL=Pandas")
            if r["family"] == "anomaly_empty":
                assert expected[0]["orders"] == 0 and expected[0]["aov"] is None
            if r["family"] == "anomaly_missing":
                n = db.execute("SELECT COUNT(*) FROM v_orders WHERE purchase_date=? AND state=? AND eligible_late=0",
                               (str(spec.periods[0].start),spec.states[0])).fetchone()[0]
                assert n > 0 and expected[0]["orders"] > n
                rec["missing_dates"] = n
        else:
            assert r["action"] == ("clarify" if r["category"]=="clarify" else "unsupported")
        checks.append(rec)
    db.close()
    data = "".join(json.dumps(r,ensure_ascii=False)+"\n" for r in rows).encode()
    (BASE/"reviewed.jsonl").write_bytes(data)
    audit = dict(original=sha256(raw).hexdigest(), reviewed=sha256(data).hexdigest(), rows=checks)
    (BASE/"reviewed-audit.json").write_bytes((json.dumps(audit,ensure_ascii=False,indent=2)+"\n").encode())
    print(Counter((r["split"], r["capability"]) for r in rows),Counter(r["action"] for r in rows))
    print("updated",sum(c["changed"] for c in checks),"empty", [c["id"] for c in checks if c.get("groups")==0])


if __name__ == "__main__":
    main()
