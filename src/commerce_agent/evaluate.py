"""Frozen task sets, result-based grading, and paired same-model baseline runs."""
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import statistics
import time

from .oracle import PandasOracle
from .schemas import QuerySpec
from .sql_guard import compare_rows


def _has_correct_query(target, queries, oracle, *, allow_equivalent_total):
    expected = oracle.answer(target)
    for actual_spec, rows in queries:
        equivalent_single_filter = (
            allow_equivalent_total and target.dimension == "total" and
            ((actual_spec.dimension == "category" and len(target.categories) == 1)
             or (actual_spec.dimension == "state" and len(target.states) == 1))
        )
        if actual_spec.dimension != target.dimension and not equivalent_single_filter:
            continue
        if target.cohort != actual_spec.cohort:
            continue
        if not set(target.metrics).issubset(actual_spec.metrics):
            continue
        if set(actual_spec.states) != set(target.states) or set(actual_spec.categories) != set(target.categories):
            continue
        gold_dates = [(str(p.start), str(p.end)) for p in target.periods]
        actual_dates = [(str(p.start), str(p.end)) for p in actual_spec.periods]
        if actual_dates != gold_dates:
            continue
        labels = {p.label: target.periods[i].label for i, p in enumerate(actual_spec.periods)}
        actual = [{**r, "period": labels.get(r["period"], r["period"])} for r in rows]
        if equivalent_single_filter:
            member = target.categories[0] if actual_spec.dimension == "category" else target.states[0]
            if any(row["group_key"] != member for row in actual):
                continue
            actual = [{**row, "group_key": "全部"} for row in actual]
        keys = [(r["period"], r["group_key"]) for r in actual]
        if len(set(keys)) != len(keys):
            continue
        if not compare_rows(actual, expected, target.metrics):
            return True
    return False


def grade(run, case, oracle):
    expected_action = case.get("action", "analyze")
    if expected_action == "clarify":
        return run["status"] == "waiting", "应先澄清"
    if expected_action == "unsupported":
        return run["status"] == "unsupported", "应说明不支持"
    if run["status"] != "completed":
        return False, "任务未完整完成: " + run["status"]
    specifications = case["specs"] if "specs" in case else [case["spec"]]
    if not specifications:
        raise ValueError("分析题至少需要一个参考查询规格")
    targets = [QuerySpec.model_validate(spec) for spec in specifications]
    queries = [(QuerySpec.model_validate(evidence["spec"]), evidence["rows"])
               for evidence in run.get("evidence", []) if evidence["status"] in ("verified", "executed_unverified", "compiled")]
    missing = [target.dimension for target in targets if not _has_correct_query(
        target, queries, oracle, allow_equivalent_total=len(targets) == 1)]
    if missing:
        return False, "未找到与题目口径一致的完整正确查询: " + ", ".join(missing)
    if run.get("report", {}).get("rejected_citations"):
        return False, "报告含无效引用"
    return True, "数值、分组、期间与独立 Pandas 参考结果一致"


def evaluate(service, cases_path: Path, output_dir: Path, *, split="dev", variants=None, limit=None):
    raw = cases_path.read_bytes()
    dataset = json.loads(raw)
    cases = [c for c in dataset["cases"] if c["split"] == split]
    if limit:
        cases = cases[:limit]
    oracle = PandasOracle(service.settings.warehouse)
    results = []
    variants = variants or ["verified", "baseline"]
    started = time.monotonic()
    # Alternate order to reduce systematic first/second network latency bias.
    for i, case in enumerate(cases):
        order = variants if i % 2 == 0 else list(reversed(variants))
        for variant in order:
            run = service.create(case["question"], variant)
            passed, explanation = grade(run, case, oracle)
            results.append({
                "case_id": case["id"], "category": case["category"], "variant": variant,
                "passed": passed, "reason": explanation, "status": run["status"], "run_id": run["id"],
                "model_calls": run.get("model_calls", 0), "query_calls": run.get("query_calls", 0),
                "input_tokens": run.get("input_tokens", 0), "output_tokens": run.get("output_tokens", 0),
                "seconds": round(run.get("wall_elapsed", 0), 3),
            })
            print(f"{case['id']} {variant} {run['status']} passed={passed}", flush=True)
    summary = {}
    for variant in variants:
        items = [r for r in results if r["variant"] == variant]
        durations = sorted(r["seconds"] for r in items)
        summary[variant] = {
            "n": len(items), "correct": sum(r["passed"] for r in items),
            "task_correct_rate": sum(r["passed"] for r in items) / len(items) if items else None,
            "p50_seconds": statistics.median(durations) if durations else None,
            "p95_seconds": durations[max(0, math.ceil(len(durations) * 0.95) - 1)] if durations else None,
            "model_calls": sum(r["model_calls"] for r in items),
            "input_tokens": sum(r["input_tokens"] for r in items),
            "output_tokens": sum(r["output_tokens"] for r in items),
        }
    payload = {
        "created": datetime.now(timezone.utc).isoformat(), "split": split,
        "backend": service.settings.mode, "model": service.settings.model if service.settings.mode == "live" else None,
        "dataset_id": service.fingerprint, "source_kind": service.info["source_kind"],
        "cases_sha256": hashlib.sha256(raw).hexdigest(), "code_sha256": service.code_hash, "summary": summary,
        "wall_seconds": round(time.monotonic() - started, 3),
        "review_status": dataset["review_status"],
        "notes": ["仅评价固定业务域，不能解释为通用Text-to-SQL准确率。",
                  "基线与核验版共享模型、计划、数据口径、只读权限及调用预算；差异为执行后指标核验反馈。",
                  "定性因果、报告文字与用户意图一致性仍需人工抽查；此分数不是完整报告质量分。",
                  "demo结果不是大模型评测；Token缺失时为服务未提供，不能推断费用为零。"],
        "cases": results,
    }
    output_dir.mkdir(parents=True, exist_ok=True)
    tag = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%f")
    path = output_dir / f"{tag}-{service.settings.mode}-{split}.json"
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return path, payload
