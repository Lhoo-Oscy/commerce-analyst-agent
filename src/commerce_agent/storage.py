from contextlib import closing
import json
from pathlib import Path
import sqlite3
from datetime import datetime, timezone


class RunStore:
    def __init__(self, path: Path):
        self.path = path
        with closing(sqlite3.connect(path)) as db:
            db.execute("CREATE TABLE IF NOT EXISTS runs(id TEXT PRIMARY KEY, created TEXT, payload TEXT)")
            db.commit()

    def put(self, run):
        with closing(sqlite3.connect(self.path)) as db:
            db.execute("INSERT INTO runs VALUES(?,?,?) ON CONFLICT(id) DO UPDATE SET payload=excluded.payload",
                       (run["id"], run["created"], json.dumps(run, ensure_ascii=False)))
            db.commit()

    def get(self, run_id):
        with closing(sqlite3.connect(self.path)) as db:
            row = db.execute("SELECT payload FROM runs WHERE id=?", (run_id,)).fetchone()
        if not row:
            raise KeyError(run_id)
        return json.loads(row[0])

    def list(self, limit=50):
        with closing(sqlite3.connect(self.path)) as db:
            rows = db.execute("SELECT payload FROM runs ORDER BY created DESC LIMIT ?", (limit,)).fetchall()
        return [json.loads(row[0]) for row in rows]

    def mark_interrupted(self):
        for run in self.list(10000):
            if run["status"] == "running":
                run.update(status="interrupted", error="进程退出时任务未完成，请重新发起分析。")
                self.put(run)


def utc_now():
    return datetime.now(timezone.utc).isoformat()
