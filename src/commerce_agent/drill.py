"""One deterministic, evidence-dependent descent from category to state."""
from math import isclose

from .router import execute_plan
from .schemas import Metric, QuerySpec


def drill(state, settings, engine):
    total, categories = [next(e for e in state["evidence"] if e["spec"]["dimension"] == d)
                         for d in ("total", "category")]
    spec = QuerySpec.model_validate(categories["spec"])
    a, b = [p.label for p in spec.periods]
    amounts = {r["period"]: r["gmv"] for r in total["rows"]}
    delta = amounts[b] - amounts[a]
    if abs(delta) < 0.005:
        return {"trace": [*state["trace"], {"event": "stop", "reason": "总额持平，结束下钻"}]}
    by_key = {(r["period"], r["group_key"]): r["gmv"] for r in categories["rows"]}
    def change(key):
        return by_key.get((b, key), 0) - by_key.get((a, key), 0)

    key = min({k for _, k in by_key}, key=lambda k: (-change(k) if delta > 0 else change(k), k))
    child = spec.model_copy(update={"dimension": "state", "categories": [key], "metrics": [Metric.GMV]})
    event = dict(event="drill", category=key, parent=categories["id"], delta=round(change(key), 2))
    updated = execute_plan({**state, "trace": [*state["trace"], event],
                            "plan": dict(action="analyze", spec=child, dimensions=["state"], message="")},
                           settings, engine)
    if updated["status"] == "completed":
        q = updated["evidence"][-1]
        passed = all(isclose(sum(r["gmv"] for r in q["rows"] if r["period"] == period),
                             by_key.get((period, key), 0), abs_tol=0.005) for period in (a, b))
        q["checks"].append({"name": "drill_reconciliation", "passed": passed})
        if not passed:
            q.update(status="error", rows=[], error="下钻金额与品类总额不一致")
            updated["trace"][-1]["status"] = "error"
            updated.update(status="partial", error=q["error"])
        else:
            q["drill"] = event
    return updated
