"""Re-score immutable original model runs; never invoke a model."""
import argparse
from copy import deepcopy
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path

from commerce_agent.config import ROOT
from commerce_agent.evaluate import grade
from commerce_agent.oracle import PandasOracle
from commerce_agent.storage import RunStore


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("report", type=Path)
    parser.add_argument("--state-dir", type=Path, default=ROOT / "artifacts/eval-state")
    args = parser.parse_args()
    original = json.loads(args.report.read_text(encoding="utf-8"))
    cases_bytes = (ROOT / "evaluation/cases.json").read_bytes()
    assert hashlib.sha256(cases_bytes).hexdigest() == original["cases_sha256"], "题集已变化，不能重算"
    tasks = {c["id"]: c for c in json.loads(cases_bytes)["cases"]}
    oracle = PandasOracle(args.state_dir.resolve() / "warehouse.sqlite")
    store = RunStore(args.state_dir / "runs.sqlite")
    result = deepcopy(original)
    for row in result["cases"]:
        run = store.get(row["run_id"])
        assert run["dataset_id"] == original["dataset_id"], "数据版本不一致"
        row["original_passed"] = row["passed"]
        row["original_reason"] = row["reason"]
        row["passed"], row["reason"] = grade(run, tasks[row["case_id"]], oracle)
    for variant, summary in result["summary"].items():
        rows = [r for r in result["cases"] if r["variant"] == variant]
        summary["correct"] = sum(r["passed"] for r in rows)
        summary["task_correct_rate"] = summary["correct"] / len(rows)
    result["rescoring"] = {
        "version": "1.1", "source_report": args.report.name,
        "original_agent_code_sha256": original["code_sha256"],
        "scorer_sha256": hashlib.sha256((ROOT / "src/commerce_agent/evaluate.py").read_bytes()).hexdigest(),
        "model_rerun": False,
        "reason": "单一过滤品类/州的分组结果与过滤后的总计可等价；逐值核对保持不变，重复分组仍拒绝。",
    }
    result["created"] = datetime.now(timezone.utc).isoformat()
    output = ROOT / "artifacts/evaluations" / (
        datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%f") + "-live-" + result["split"] + "-rescored-v1.1.json")
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"report": str(output), "summary": result["summary"], "rescoring": result["rescoring"]},
                     ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
