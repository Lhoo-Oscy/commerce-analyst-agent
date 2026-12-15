"""Prospective scoring. Only cases declaring allowed_auxiliary opt in."""
from .schemas import Metric, QuerySpec
from .sql_guard import compare_rows


def allowed_metrics(case, target):
    required = set(target.metrics)
    optional = {Metric(name) for name in case["allowed_auxiliary"]}
    if required & optional:
        raise ValueError("必需指标与辅助指标不能重叠")
    return required | optional


def equivalent_dimension(target, dimensions):
    if target.dimension in dimensions:
        return True
    return target.dimension == "total" and (
        ("state" in dimensions and len(target.states) == 1) or
        ("category" in dimensions and len(target.categories) == 1))


def leading_category(oracle, target):
    periods = target.periods
    if len(periods) != 2 or "gmv" not in target.metrics:
        raise ValueError("下钻需要两期金额")
    totals = {}
    spec = target.model_copy(update={"dimension": "category", "metrics": [Metric.GMV]})
    for row in oracle.answer(spec):
        sign = -1 if row["period"] == periods[0].label else 1
        key = row["group_key"]
        totals[key] = totals.get(key, 0) + sign * round(row["gmv"] * 100)
    direction = 1 if sum(totals.values()) > 0 else -1
    key = min(totals, key=lambda k: (-direction * totals[k], k))
    return key, totals[key]


def all_evidence_valid(run, case, oracle, target):
    """Verify every displayed table, even when a different table satisfies the target."""
    allowed = allowed_metrics(case, target)
    diagnosis = case["capability"] == "diagnosis"
    if diagnosis:
        key, delta = leading_category(oracle, target)
        drill = run["report"]["drilldown"]
        if drill.get("category") != key or drill.get("delta") != delta / 100:
            return False
    child_found = False
    for item in run.get("evidence", []):
        if item["status"] not in ("compiled", "verified", "executed_unverified"):
            continue
        spec = QuerySpec.model_validate(item["spec"])
        if not set(spec.metrics) <= allowed or spec.cohort != target.cohort:
            return False
        if [(p.start, p.end) for p in spec.periods] != [(p.start, p.end) for p in target.periods]:
            return False
        if set(spec.states) != set(target.states):
            return False
        if diagnosis and item.get("drill"):
            if spec.categories != [key] or spec.dimension != "state" or "gmv" not in spec.metrics:
                return False
            child_found = True
        elif set(spec.categories) != set(target.categories):
            return False
        rows = item["rows"]
        if any(set(r) != {"period", "group_key", *spec.metrics} for r in rows):
            return False
        if len({(r["period"], r["group_key"]) for r in rows}) != len(rows):
            return False
        if compare_rows(rows, oracle.answer(spec), spec.metrics):
            return False
    return child_found if diagnosis else True
