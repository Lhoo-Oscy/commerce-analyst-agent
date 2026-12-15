"""V2 paired benchmark. No network by default, never reuse application history."""
import argparse
from contextlib import closing
from dataclasses import replace
from functools import lru_cache
import hashlib
import json
import math
from pathlib import Path
import shutil
from statistics import mean, median
from tempfile import TemporaryDirectory
from uuid import uuid4

from .assessment import allowed_metrics, all_evidence_valid, equivalent_dimension
from .config import ROOT, Settings
from .evaluate import grade
from .oracle import PandasOracle
from .schemas import QuerySpec
from .service import AnalysisService

MODES = ("baseline", "verified", "compiled", "v2")


def score(run, case, oracle):
    status = run["status"]
    target = case["action"]
    observed = run.get("plan", {}).get("action")
    values = {"intent": observed == target, "plan": None, "numeric": None, "citations": None}
    if status == "error":
        return values, "model" if any(t["event"] == "model_error" for t in run.get("trace", [])) else "runtime"
    if observed != target:
        return values, "intent"
    if target != "analyze":
        return values, None if status == {"clarify": "waiting", "unsupported": "unsupported"}[target] else "action"
    plan = run["plan"]
    got = QuerySpec.model_validate(plan["spec"])
    expected = QuerySpec.model_validate(case["spec"])
    values["plan"] = False
    if [(p.start, p.end) for p in got.periods] != [(p.start, p.end) for p in expected.periods]:
        return values, "time"
    revised = "allowed_auxiliary" in case
    if revised:
        if not set(expected.metrics) <= set(got.metrics) <= allowed_metrics(case, expected):
            return values, "metrics"
        if (got.cohort.model_dump() if got.cohort else None) != case.get("cohort", case["spec"].get("cohort")):
            return values, "cohort"
    elif set(expected.metrics) != set(got.metrics):
        return values, "metrics"
    if set(expected.states) != set(got.states) or set(expected.categories) != set(got.categories):
        return values, "filter"
    dimensions = plan.get("dimensions") or [got.dimension]
    if expected.dimension not in dimensions and not (revised and equivalent_dimension(expected, dimensions)):
        return values, "dimension"
    values["plan"] = True
    if status != "completed":
        reason = str(run.get("error", ""))
        if "预算" in reason or "上限" in reason or "超时" in reason:
            return values, "budget"
        return values, "execution"
    if case["capability"] == "explore":
        if not got.cohort or got.cohort.model_dump() != case["cohort"]:
            return {**values, "plan": False}, "cohort"
        case = {**case, "spec": {**case["spec"], "cohort": case["cohort"]}}
    if case["capability"] == "diagnosis" and not run.get("report", {}).get("drilldown"):
        return values, "missing_drilldown"
    values["numeric"] = grade({**run, "report": {}}, case, oracle)[0]
    if not values["numeric"]:
        return values, "numeric"
    if revised and not all_evidence_valid(run, case, oracle, QuerySpec.model_validate(case["spec"])):
        return {**values, "numeric": False}, "evidence"
    report = run.get("report", {})
    if report.get("findings") or report.get("rejected_citations"):
        values["citations"] = not bool(report.get("rejected_citations"))
    if not report.get("markdown") or report.get("rejected_citations"):
        return values, "report"
    return values, None


def measure(run, case, oracle, prior=None):
    flags, error = score(run, case, oracle)
    runs = [prior, run] if prior else [run]
    evidence = [e for r in runs for e in r.get("evidence", [])]
    events = [e for r in runs for e in r.get("trace", [])]
    calls = sum(r.get("model_calls", 0) for r in runs)
    known = calls and sum(bool(e.get("usage")) for e in events if e["event"] == "model") == calls
    attempts = {}
    for e in evidence:
        key = json.dumps(e.get("spec"), sort_keys=True)
        attempts.setdefault(key, []).append(e["status"])
    retries = [seq for seq in attempts.values() if seq[0] == "error"]
    flags["repair"] = all(seq[-1] != "error" for seq in retries) if retries else None
    return dict(id=case["id"], variant=run["variant"], capability=case["capability"], status=run["status"],
                passed=error is None, failure=error, **flags, model_calls=calls,
                sql_executions=sum(e.get("sql_executions", 0) for e in evidence),
                query_attempts=sum(r.get("query_calls", 0) for r in runs),
                seconds=round(sum(r["wall_elapsed"] for r in runs), 4),
                tokens=sum(r["input_tokens"]+r["output_tokens"] for r in runs) if known else None)


def summarize(items):
    from collections import Counter
    durations = sorted(row["seconds"] for row in items)
    result = {"n": len(items), "failures": dict(Counter(i["failure"] for i in items if not i["passed"])),
              "p50": median(durations), "p95": durations[math.ceil(len(items)*0.95)-1]}
    for field in ("passed", "intent", "plan", "numeric", "citations", "repair", "tokens",
                  "model_calls", "sql_executions", "query_attempts"):
        values = [r[field] for r in items if r[field] is not None]
        result[field] = {"n": len(values), "mean": mean(values) if values else None}
    return result


def benchmark(settings, split="dev", modes=MODES, limit=None, extension=False, legacy=False):
    if legacy and (split != "dev" or extension):
        raise ValueError("旧版回归只支持开发集，历史留出集另存")
    raw = (ROOT / "evaluation" / ("cases.json" if legacy else "v2.jsonl")).read_bytes()
    cases = json.loads(raw)["cases"] if legacy else [json.loads(line) for line in raw.splitlines()]
    cases = [dict(c, capability=c.get("capability", "common")) for c in cases if c["split"] == split
             and (c.get("capability", "common") != "common") == extension][:limit]
    if extension:
        modes = ("v2",)
    if not cases or not modes:
        raise ValueError("评测任务不能为空")
    results = []
    with TemporaryDirectory() as folder:
        isolated = replace(settings, data_dir=Path(folder).resolve())
        shutil.copyfile(settings.warehouse, isolated.warehouse)
        oracle = PandasOracle(isolated.warehouse)
        cached = lru_cache(maxsize=512)(lambda s: PandasOracle.answer(oracle, QuerySpec.model_validate_json(s)))
        oracle.answer = lambda spec: cached(spec.model_dump_json())
        with closing(AnalysisService(isolated)) as service:
            service.setup()
            for i, case in enumerate(cases):
                offset = i % len(modes)
                for variant in modes[offset:] + modes[:offset]:
                    prior = None
                    try:
                        run = service.create(case["question"], variant)
                        if "follow" in case and run["status"] == "completed":
                            prior = run
                            run = service.follow(prior["id"], case["follow"])
                        result = measure(run, case, oracle, prior)
                    except Exception as exc:
                        raise RuntimeError(f"{case['id']} / {variant} 无法完成评分") from exc
                    results.append(result)
                print(f"{i+1}/{len(cases)} {case['id']}", flush=True)
            return {"split": split, "legacy": legacy, "extension": extension, "backend": settings.mode,
                    "model": settings.model if settings.mode == "live" else None,
                    "dataset_id": service.fingerprint, "code_sha256": service.code_hash,
                    "cases_sha256": hashlib.sha256(raw).hexdigest(),
                    "summary": {v: summarize([r for r in results if r["variant"] == v]) for v in modes},
                    "results": results}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--split", choices=["dev", "validation", "test"], default="dev")
    parser.add_argument("--live", action="store_true", help="调用已配置的真实模型，可能产生费用")
    parser.add_argument("--extension", action="store_true")
    parser.add_argument("--legacy", action="store_true")
    parser.add_argument("--limit", type=int)
    args = parser.parse_args()
    if args.live and not args.legacy:
        print("注意：题集为待审核草案，结果仅用于实验。")
    settings = replace(Settings.load(), mode="live" if args.live else "demo")
    payload = benchmark(settings, split=args.split, limit=args.limit, extension=args.extension, legacy=args.legacy)
    out = ROOT / "artifacts" / "v2" / f"{args.split}-{uuid4().hex}.json"
    out.parent.mkdir(exist_ok=True, parents=True)
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf8")
    print(out)


if __name__ == "__main__":
    main()
