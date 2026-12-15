"""Preflight by default. With --live, grade each new output twice without resampling."""
import argparse
from contextlib import closing
from dataclasses import replace
import json
from pathlib import Path
import shutil

from live_eval import DATA, MODEL, digest, valid_drill
from commerce_agent.assessment import allowed_metrics
from commerce_agent.benchmark import score
from commerce_agent.config import ROOT, Settings, source_hash
from commerce_agent.models import make_model
from commerce_agent.oracle import PandasOracle
from commerce_agent.schemas import QuerySpec
from commerce_agent.service import AnalysisService

FILE = DATA / "prospective.jsonl"


def records(path):
    return [json.loads(line) for line in path.read_bytes().splitlines()]


def preflight(oracle):
    old = json.loads((DATA / "cases.json").read_bytes())["cases"]
    old += records(DATA / "v2.jsonl") + records(DATA / "reviewed.jsonl")
    seen = {(c["question"], c.get("follow")) for c in old}
    cases = records(FILE)
    if len(cases) != 16 or len({c["id"] for c in cases}) != len(cases):
        raise ValueError("case count or duplicate id")
    for c in cases:
        key = c["question"], c.get("follow")
        if key in seen:
            raise ValueError(f"duplicate prompt {c['id']}")
        seen.add(key)
        for turn in [c, c["after"]] if "follow" in c else [c]:
            spec = QuerySpec.model_validate(turn["spec"])
            allowed_metrics(turn, spec)
            if not oracle.answer(spec):
                raise ValueError(f"no reference rows for {c['id']}")
    return cases


def assess(run, target, oracle):
    strict = {k: v for k, v in target.items() if k != "allowed_auxiliary"}
    before = score(run, strict, oracle)[1]
    if not before and target["capability"] == "diagnosis" and not valid_drill(run, target, oracle):
        before = "drill_evidence"
    after = score(run, target, oracle)[1]
    plan = run.get("plan", {})
    return dict(run=run.get("id"), status=run["status"], strict_error=before, revised_error=after,
                spec=plan.get("spec"), dimensions=plan.get("dimensions"), calls=run.get("model_calls", 0),
                tokens=sum(e["usage"]["input_tokens"] + e["usage"]["output_tokens"] for e in run.get("trace", []) if e.get("usage")),
                sql_executions=sum(e.get("sql_executions", 0) for e in run.get("evidence", [])))


def evaluate(service, case, oracle):
    first = service.create(case["question"], "v2")
    turns = [assess(first, case, oracle)]
    if "follow" in case:
        child = {"status": "blocked"}
        if first["status"] == "completed":
            try:
                child = service.follow(first["id"], case["follow"])
            except ValueError:
                child = {"status": "unsupported_edit"}
        turns.append(assess(child, case["after"], oracle))
    return dict(id=case["id"], turns=turns,
                strict=all(not t["strict_error"] for t in turns),
                revised=all(not t["revised_error"] for t in turns))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--live", action="store_true")
    args = parser.parse_args()
    cfg = Settings.load()
    oracle = PandasOracle(cfg.warehouse)
    cases = preflight(oracle)
    print("checked", len(cases), digest(FILE))
    if not args.live:
        return
    if cfg.base_url.rstrip("/") not in ("https://api.deepseek.com", "https://api.deepseek.com/v1"):
        raise ValueError("Unexpected provider")
    work = ROOT / "artifacts" / "prospective"
    work.mkdir(parents=True, exist_ok=True)
    settings = replace(cfg, mode="live", model=MODEL, data_dir=work)
    if not settings.warehouse.exists():
        shutil.copyfile(cfg.warehouse, settings.warehouse)
    if digest(settings.warehouse) != digest(cfg.warehouse):
        raise ValueError("snapshot mismatch")
    manifest = dict(model=MODEL, thinking=False, cases=digest(FILE), source=source_hash(),
                    runner=digest(Path(__file__)), warehouse=digest(cfg.warehouse))
    output = DATA / "prospective-results.jsonl"
    previous = records(output) if output.exists() else []
    if any(r["manifest"] != manifest for r in previous):
        raise ValueError("inputs changed")
    done = {r["id"] for r in previous}
    model = make_model(settings).model_copy(update={"extra_body": {"thinking": {"type": "disabled"}}})
    with closing(AnalysisService(settings, model)) as service, output.open("a", encoding="utf8") as out:
        for case in cases:
            if case["id"] in done:
                continue
            result = evaluate(service, case, oracle)
            print(json.dumps(dict(**result, manifest=manifest), ensure_ascii=False), file=out, flush=True)
            print(case["id"], result["strict"], result["revised"], flush=True)
            if result["turns"][0]["revised_error"] == "model":
                raise RuntimeError("Model failure recorded, stopping here")


if __name__ == "__main__":
    main()
