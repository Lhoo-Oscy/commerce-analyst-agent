"""Execute a frozen protocol. Each worker owns a local run store and a copy of the public warehouse."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from dataclasses import replace
from datetime import date, datetime, timezone
from functools import lru_cache
from hashlib import sha256
import json
from pathlib import Path
import shutil
import sys
from threading import Lock

from commerce_agent.benchmark import MODES, measure, score
from commerce_agent.config import ROOT, Settings, source_hash
from commerce_agent.evaluate import grade
from commerce_agent.models import make_model
from commerce_agent.oracle import PandasOracle
from commerce_agent.schemas import QuerySpec
from commerce_agent.service import AnalysisService

DATA = ROOT / "evaluation"
FILE = DATA / "reviewed.jsonl"
FREEZE = DATA / "live-lock.json"
MODEL = "deepseek-flash"
WORKERS = 10
LOCK = Lock()


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def config(settings):
    return dict(model=MODEL, thinking=False, temperature=0, workers=WORKERS, cases=digest(FILE),
                source=source_hash(), runner=digest(Path(__file__)), warehouse=digest(settings.warehouse),
                budgets=[settings.max_model_calls, settings.max_queries, settings.task_seconds, settings.query_seconds])


def parent_target(case):
    spec = QuerySpec.model_validate(case["spec"]).model_dump(mode="json")
    if case["family"] == "follow_filter":
        spec["states"] = []
    elif case["family"] == "follow_metric":
        spec["metrics"] = ["orders"]
    elif case["family"] == "follow_time":
        period = spec["periods"][0]
        start = date.fromisoformat(period["start"])
        spec["periods"] = [dict(label="previous", start=str(start.replace(month=start.month-1)), end=str(start))]
    return dict(action="analyze", spec=spec, capability="common")


def valid_drill(run, case, oracle):
    spec = QuerySpec.model_validate(case["spec"])
    changes = {}
    for row in oracle.answer(spec):
        sign = 1 if row["period"] == spec.periods[-1].label else -1
        key = row["group_key"]
        changes[key] = changes.get(key, 0) + sign * round(row["gmv"] * 100)
    direction = 1 if sum(changes.values()) > 0 else -1
    key = min(changes, key=lambda k: (-direction*changes[k], k))
    drill = run["report"]["drilldown"]
    target = spec.model_copy(update={"categories": [key], "dimension": "state"})
    return (drill["category"] == key and round(drill["delta"]*100) == changes[key]
            and grade(run, {"spec": target.model_dump(mode="json")}, oracle)[0])


def collect(service, case, mode, oracle):
    parent = None
    run = service.create(case["question"], mode)
    if "follow" in case and run["status"] == "completed":
        parent = run
        try:
            run = service.follow(parent["id"], case["follow"])
        except ValueError:
            run = dict(status="error", variant=mode, wall_elapsed=0, trace=[], model_calls=0)
    result = measure(run, case, oracle, parent)
    if "follow" in case and (not parent or score(parent, parent_target(case), oracle)[1]):
        result.update(passed=False, failure="first_turn")
    if result["passed"] and case["capability"] == "diagnosis" and not valid_drill(run, case, oracle):
        result.update(passed=False, failure="drill_evidence")
    turns = [parent, run] if parent else [run]
    events = [e for t in turns for e in t.get("trace", [])]
    usage = [e["usage"] for e in events if e.get("usage")]
    result.update(split=case["split"], errors=[e["type"] for e in events if e["event"] == "model_error"],
                  input=sum(u["input_tokens"] for u in usage), output=sum(u["output_tokens"] for u in usage),
                  hits=sum(u.get("input_token_details",{}).get("cache_read",0) for u in usage),
                  receipts=len(usage), routes=[e["path"] for e in events if e["event"]=="route"],
                  runs=[t["id"] for t in turns if "id" in t])
    if not result["model_calls"]:
        result["tokens"] = 0
    return result


def tasks(stage):
    if stage == "pilot":
        return [(dict(id="probe", question="2018年2月的销售额", split="pilot", capability="common",
                      action="analyze", spec={"metrics":["gmv"], "periods":[dict(label="Feb", start="2018-02-01",
                      end="2018-03-01")]}), m) for m in MODES]
    jobs = []
    for i, line in enumerate(FILE.read_text("utf8").splitlines()):
        c = json.loads(line)
        if (stage == "test") != (c["split"] == "test"):
            continue
        order = MODES[i % 4:] + MODES[:i % 4] if c["capability"] == "common" else ("v2",)
        jobs.extend((c, m) for m in order)
    return jobs


def main(stage):
    if stage not in ("freeze", "pilot", "paired", "test"):
        raise ValueError("unknown stage")
    settings = replace(Settings.load(), mode="live", model=MODEL)
    if settings.base_url.rstrip("/") not in ("https://api.deepseek.com", "https://api.deepseek.com/v1"):
        raise ValueError("Unexpected provider")
    manifest = config(settings)
    if stage == "freeze":
        with FREEZE.open("x", encoding="utf8") as f:
            print(json.dumps(manifest,indent=2),file=f)
        return
    if stage != "pilot" and manifest != json.loads(FREEZE.read_bytes()):
        raise ValueError("Frozen inputs changed")
    work = ROOT / "artifacts" / "live" / stage
    work.mkdir(parents=True, exist_ok=True)
    journal = work / "journal.jsonl"
    done = {(r["id"],r["variant"]) for r in map(json.loads,journal.read_bytes().splitlines())} if journal.exists() else set()
    jobs = tasks(stage)
    pending = [(c, v) for c,v in jobs if (c["id"],v) not in done]
    oracle = PandasOracle(settings.warehouse)

    @lru_cache(maxsize=512)
    def answer(spec_json):
        with LOCK:
            return PandasOracle.answer(oracle, QuerySpec.model_validate_json(spec_json))

    oracle.answer = lambda spec: answer(spec.model_dump_json())
    print("start", stage, len(pending), flush=True)

    def worker(index):
        directory = work / str(index)
        directory.mkdir(exist_ok=True)
        cfg = replace(settings, data_dir=directory)
        if not cfg.warehouse.exists():
            shutil.copyfile(settings.warehouse, cfg.warehouse)
        if digest(cfg.warehouse) != manifest["warehouse"]:
            raise ValueError("snapshot mismatch")
        model = make_model(cfg).model_copy(update={"extra_body":{"thinking":{"type":"disabled"}}})
        with closing(AnalysisService(cfg, model)) as service:
            while True:
                with LOCK:
                    if not pending:
                        return
                    case, variant = pending.pop(0)
                started = datetime.now(timezone.utc).isoformat()
                result = collect(service, case, variant, oracle)
                result.update(worker=index, started=started)
                with LOCK:
                    with journal.open("a",encoding="utf8") as f:
                        print(json.dumps(result,ensure_ascii=False),file=f)
                    done.add((case["id"],variant))
                    if len(done)%20 == 0 or stage=="pilot" or len(done)==len(jobs):
                        print(len(done),len(jobs),result["status"],result["failure"],result["errors"],flush=True)
                    if result["errors"] and result["errors"][0] in ("AuthenticationError","PermissionDeniedError"):
                        pending.clear()
                        raise RuntimeError("Model access failed")

    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        list(pool.map(worker, range(min(WORKERS,len(pending)))))
    assert len(done) == len(jobs)
    records = [json.loads(row) for row in journal.read_bytes().splitlines()]
    records.sort(key=lambda r:(r["id"],r["variant"]))
    out = DATA / f"live-{stage}.jsonl"
    out.write_bytes("".join(json.dumps(r,ensure_ascii=False)+"\n" for r in records).encode())


if __name__ == "__main__":
    main(sys.argv[1])
