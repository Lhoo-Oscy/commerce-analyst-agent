"""AST allowlist + SQLite authorization + read-only file + bounded execution."""
import math
from pathlib import Path
import sqlite3
import time

import sqlglot
from sqlglot import exp

from .queries import reference_sql
from .schemas import QuerySpec

VIEWS = {"v_orders", "v_items"}
FUNCTIONS = {
    "count", "sum", "avg", "min", "max", "coalesce", "nullif", "ifnull", "round",
    "abs", "cast", "strftime", "date", "datetime", "substr", "substring",
    "lower", "upper", "length", "trim", "replace", "like", "glob", "iif",
    "total", "typeof", "instr", "ceil", "floor",
}


class QueryError(ValueError):
    pass


def validate_sql(sql: str):
    try:
        statements = sqlglot.parse(sql, read="sqlite")
    except Exception as exc:
        raise QueryError(f"SQL 解析失败: {str(exc)[:240]}") from exc
    if len(statements) != 1 or not isinstance(statements[0], (exp.Select, exp.Union)):
        raise QueryError("只允许一条 SELECT 或 SELECT UNION 查询")
    tree = statements[0]
    forbidden = ("Insert", "Update", "Delete", "Create", "Drop", "Alter", "Command",
                 "Pragma", "Attach", "Detach", "Transaction", "Into")
    for name in forbidden:
        cls = getattr(exp, name, None)
        if cls and tree.find(cls):
            raise QueryError(f"禁止 SQL 操作: {name}")
    for node in tree.find_all(exp.With):
        if node.args.get("recursive"):
            raise QueryError("不支持递归 CTE")
    ctes = {cte.alias_or_name.lower() for cte in tree.find_all(exp.CTE)}
    for table in tree.find_all(exp.Table):
        if table.db or table.catalog or table.name.lower() not in VIEWS | ctes:
            raise QueryError("仅可访问 v_orders、v_items，禁止底表、系统表和外部数据库")
    return tree


def authorizer(action, arg1, arg2, database, source):
    if action == sqlite3.SQLITE_SELECT:
        return sqlite3.SQLITE_OK
    if action == sqlite3.SQLITE_READ:
        if (arg1 or "").lower() in VIEWS or (source or "").lower() in VIEWS:
            return sqlite3.SQLITE_OK
        return sqlite3.SQLITE_DENY
    if action == sqlite3.SQLITE_FUNCTION:
        return sqlite3.SQLITE_OK if (arg2 or arg1 or "").lower() in FUNCTIONS else sqlite3.SQLITE_DENY
    return sqlite3.SQLITE_DENY


class QueryEngine:
    def __init__(self, database: Path, *, seconds=3.0, max_rows=200):
        self.database = database
        self.seconds = seconds
        self.max_rows = max_rows
        self.executions = 0

    def execute(self, sql: str, *, deadline=None):
        validate_sql(sql)
        deadline = deadline or (time.monotonic() + self.seconds)
        if time.monotonic() >= deadline:
            raise QueryError("查询超时")
        db = sqlite3.connect(self.database.resolve().as_uri() + "?mode=ro", uri=True, timeout=1)
        try:
            db.enable_load_extension(False)
            db.execute("PRAGMA query_only=ON")
            db.setlimit(sqlite3.SQLITE_LIMIT_SQL_LENGTH, 20000)
            db.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 2_000_000)
            db.set_authorizer(authorizer)
            db.set_progress_handler(lambda: int(time.monotonic() >= deadline), 1000)
            self.executions += 1
            cursor = db.execute(sql)
            columns = [column[0] for column in cursor.description or []]
            if len(set(columns)) != len(columns):
                raise QueryError("输出列名重复，请使用明确别名")
            values = cursor.fetchmany(self.max_rows + 1)
            if time.monotonic() >= deadline:
                raise QueryError("查询超时")
            truncated = len(values) > self.max_rows
            return {"columns": columns, "rows": [dict(zip(columns, row)) for row in values[:self.max_rows]],
                    "truncated": truncated}
        except sqlite3.Error as exc:
            message = "查询超时" if time.monotonic() >= deadline else str(exc)
            raise QueryError(message[:500]) from exc
        finally:
            db.close()

    def run(self, sql: str, spec: QuerySpec, *, verify=True, seconds=None):
        started = time.monotonic()
        before = self.executions
        deadline = started + min(self.seconds, seconds if seconds is not None else self.seconds)
        result = {"sql": sql, "spec": spec.model_dump(mode="json"), "checks": [], "status": "error",
                  "columns": [], "rows": [], "truncated": False}
        try:
            output = self.execute(sql, deadline=deadline)
            result["truncated"] = output["truncated"]
            required = {"period", "group_key", *spec.metrics}
            columns = set(output["columns"])
            if missing := required - columns:
                raise QueryError("缺少输出列: " + ", ".join(sorted(missing)))
            if columns - required:
                raise QueryError("输出列只能包含 period、group_key 和声明的指标")
            if result["truncated"]:
                raise QueryError("结果超过行数上限，截断结果不可用于完整核验和报告")
            rows = output["rows"]
            if any(not isinstance(row[key], str) or not row[key].strip()
                   for row in rows for key in ("period", "group_key")):
                raise QueryError("period 和 group_key 必须为非空文本")
            if any(not isinstance(value, (int, float)) or not math.isfinite(value)
                   for row in rows for metric in spec.metrics if (value := row[metric]) is not None):
                raise QueryError("指标列必须是有限数值或 NULL")
            keys = [(row["period"], row["group_key"]) for row in rows]
            if len(set(keys)) != len(keys):
                raise QueryError("存在重复期间/分组")
            result["checks"].append({"name": "shape_and_completeness", "passed": True})
            if verify:
                expected = self.execute(reference_sql(spec), deadline=deadline)
                if expected["truncated"]:
                    raise QueryError("参考结果超过行数上限，需缩小范围")
                errors = compare_rows(rows, expected["rows"], spec.metrics)
                if errors:
                    result["checks"].append({"name": "metric_reference", "passed": False, "details": errors[:8]})
                    raise QueryError("指标核验失败: " + "; ".join(errors[:3]))
                result["checks"].append({"name": "metric_reference", "passed": True})
                if spec.dimension in ("category", "state", "month") and "gmv" in spec.metrics:
                    total = spec.model_copy(update={"dimension": "total"})
                    totals = self.execute(reference_sql(total), deadline=deadline)
                    for row in totals["rows"]:
                        observed = sum(float(r["gmv"] or 0) for r in rows if r["period"] == row["period"])
                        if abs(observed - float(row["gmv"])) > 0.005:
                            raise QueryError("分组金额之和与总金额不一致")
                    result["checks"].append({"name": "additive_gmv_reconciliation", "passed": True})
            result.update(output, status="verified" if verify else "executed_unverified")
            if not rows or all(r.get("orders") == 0 for r in rows):
                result["warning"] = "该范围无符合口径的订单；NULL 比率不代表零。"
        except (QueryError, ValueError, TypeError) as exc:
            result["error"] = str(exc)
        result["sql_executions"] = self.executions - before
        result["elapsed_ms"] = round((time.monotonic() - started) * 1000, 2)
        return result


def compare_rows(actual, expected, metrics):
    def index(rows):
        return {(str(r["period"]), str(r["group_key"])): r for r in rows}
    a, b = index(actual), index(expected)
    if a.keys() != b.keys():
        return ["分组或期间不完整/不匹配"]
    errors = []
    for key in b:
        for metric in metrics:
            av, bv = a[key].get(metric), b[key].get(metric)
            if av is None or bv is None:
                if av is not None or bv is not None:
                    errors.append(f"{key}/{metric}: NULL 口径不一致")
                continue
            if isinstance(av, (str, bool)) or not isinstance(av, (int, float)) or not math.isfinite(av):
                errors.append(f"{key}/{metric}: 不是有限数值")
                continue
            tolerance = 0 if metric in ("orders", "units", "sku_count", "late_orders", "eligible_orders") else 1e-6 if metric in ("late_rate", "units_per_order") else 0.005
            if abs(av - bv) > tolerance:
                errors.append(f"{key}/{metric}: 得到 {av}, 应为 {bv}")
    return errors
