from contextlib import closing, contextmanager
import hashlib
import json
import sqlite3
import threading
import time
from uuid import uuid4

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.types import Command

from .agent import AnalystGraph
from .config import source_hash
from .ingest import metadata
from .follow import resolve
from .models import make_model
from .storage import RunStore, utc_now


class BusyError(RuntimeError):
    pass


class AnalysisService:
    """Single-process, single active analysis. API must run with one worker."""
    def __init__(self, settings, model=None):
        self.settings, self.model = settings, model
        self.code_hash = source_hash()
        settings.data_dir.mkdir(parents=True, exist_ok=True)
        self.store = RunStore(settings.data_dir / "runs.sqlite")
        self.store.mark_interrupted()
        self.connection = sqlite3.connect(settings.data_dir / "checkpoints.sqlite", check_same_thread=False)
        self.checkpointer = SqliteSaver(self.connection)
        self.checkpointer.setup()
        self.lock = threading.Lock()
        self.workflow = None
        self.info = None

    def close(self):
        self.connection.close()

    @contextmanager
    def exclusive(self):
        if not self.lock.acquire(blocking=False):
            raise BusyError("本地版一次执行一个分析任务，请等待当前任务完成")
        try:
            yield
        finally:
            self.lock.release()

    def setup(self):
        info = metadata(self.settings.warehouse)
        if self.info is not None and self.info != info:
            raise ValueError("数据仓库已更换，请重启服务后发起新任务；旧任务不可继续")
        self.info = info
        if self.workflow is None:
            self.workflow = AnalystGraph(self.settings, self.model or make_model(self.settings),
                                         info, self.checkpointer)
        return self.workflow

    @property
    def fingerprint(self):
        return hashlib.sha256(json.dumps(self.info, sort_keys=True).encode()).hexdigest()

    def follow(self, run_id, question):
        return self.create(question, "v2", parent_id=run_id)

    def create(self, question, variant="verified", *, parent_id=None):
        if variant not in ("verified", "baseline", "compiled", "v2"):
            raise ValueError("未知分析模式")
        with self.exclusive():
            self.setup()
            turn = {}
            inherited = None
            if parent_id is not None:
                parent = self.store.get(parent_id)
                if parent["dataset_id"] != self.fingerprint:
                    raise ValueError("数据版本已变化，请重新发起分析")
                if parent["variant"] != "v2" or parent["status"] != "completed" or variant != "v2":
                    raise ValueError("仅支持已完成的 V2 任务追问")
                turn = {"parent_id": parent_id, "follow_up": question}
                inherited, changed = resolve(parent, question)
                turn["edited_fields"] = changed
                if "categories" in changed and inherited["spec"]["categories"]:
                    with closing(sqlite3.connect(self.settings.warehouse.as_uri()+"?mode=ro", uri=True)) as db:
                        if not db.execute("SELECT 1 FROM v_items WHERE category=? LIMIT 1",
                                          (inherited["spec"]["categories"][0],)).fetchone():
                            raise ValueError("当前数据中没有该英文品类")
            run = {**turn, "id": uuid4().hex, "created": utc_now(), "question": question,
                   "status": "running", "variant": variant, "backend": self.settings.mode,
                   "dataset_id": self.fingerprint, "data_info": self.info, "code_sha256": self.code_hash}
            self.store.put(run)
            initial = {"question": question, "variant": variant, "status": "running", "messages": [],
                       "evidence": [], "attempts": {}, "trace": [], "model_calls": 0, "query_calls": 0,
                       "input_tokens": 0, "output_tokens": 0, "elapsed": 0}
            if inherited:
                initial["inherited"] = inherited
                initial["trace"].append({"event":"inherit", "parent":parent_id, "fields":changed})
            return self._invoke(run, initial)

    def resume(self, run_id, answer):
        with self.exclusive():
            run = self.store.get(run_id)
            if run["status"] != "waiting":
                raise ValueError("只有等待澄清的任务可以继续；失败或中断任务请重新发起")
            self.setup()
            if run["dataset_id"] != self.fingerprint:
                raise ValueError("数据版本已变化，请重新发起分析")
            run["status"] = "running"
            self.store.put(run)
            return self._invoke(run, Command(resume=answer))

    def _invoke(self, run, input_value):
        config = {"configurable": {"thread_id": run["id"]}, "recursion_limit": 80}
        wall_start = time.monotonic()
        try:
            result = self.workflow.graph.invoke(input_value, config=config)
            values = self.workflow.graph.get_state(config).values
            for key in ("plan", "evidence", "report", "error", "model_calls", "query_calls",
                        "input_tokens", "output_tokens", "elapsed", "trace", "question"):
                if key in values:
                    run[key] = values[key]
            if result.get("__interrupt__"):
                run["status"] = "waiting"
                run["clarification"] = result["__interrupt__"][0].value
            else:
                run["status"] = values.get("status", "error")
                run.pop("clarification", None)
        except Exception as exc:
            run.update(status="error", error=f"流程执行失败（{type(exc).__name__}）；可查看已保存的执行证据。")
            # Preserve successfully checkpointed evidence even if later execution failed.
            try:
                values = self.workflow.graph.get_state(config).values
                for key in ("evidence", "trace", "model_calls", "query_calls", "input_tokens", "output_tokens"):
                    if key in values:
                        run[key] = values[key]
            except Exception:
                pass
        run["wall_elapsed"] = run.get("wall_elapsed", 0) + time.monotonic() - wall_start
        run["updated"] = utc_now()
        self.store.put(run)
        return run
