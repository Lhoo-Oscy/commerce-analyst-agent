"""Bounded LangGraph workflow: plan -> clarify/model -> tools/verify -> report."""
from datetime import date
import json
import re
import time
from typing import Annotated, TypedDict

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_core.tools import tool
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages
from langgraph.types import interrupt

from .catalog import CATALOG
from .report import build_report
from .drill import drill
from .router import V2, route, execute_plan
from .schemas import AnalysisPlan, QueryRequest, ReportDraft
from .sql_guard import QueryEngine
from .semantic import EXTRA

V2_GUIDE = "\n".join(f"{k} {v.name} {v.definition}" for k, v in EXTRA.items()) + """
新增商品指标使用 v_items。整单门槛 cohort 在品类过滤前按 order_id 分组，
items 为明细条数，skus 为商品 ID 去重数，amount 是商品总金额 BRL，minimum 表示至少。
只为明确给出以上门槛的提问设置 cohort，门槛字段本身无需作为输出指标。
"""


@tool("create_analysis_plan", args_schema=AnalysisPlan)
def create_analysis_plan(**kwargs):
    """解释用户需求；不明确时澄清，不支持时说明；明确时返回指标、期间和分析维度。"""
    return kwargs


@tool("run_analysis_query", args_schema=QueryRequest)
def run_analysis_query(**kwargs):
    """执行一条只读SQLite分析查询。SQL须与spec一致，只输出period、group_key和声明的指标列。"""
    return kwargs


@tool("finish_analysis", args_schema=ReportDraft)
def finish_analysis(**kwargs):
    """引用成功查询的单元格完成报告。不要自行编写数值；使用query_id/period/group_key/metric引用。"""
    return kwargs


class State(TypedDict, total=False):
    question: str
    inherited: dict
    plan: dict
    messages: Annotated[list, add_messages]
    evidence: list
    draft: dict
    status: str
    error: str
    model_calls: int
    query_calls: int
    input_tokens: int
    output_tokens: int
    elapsed: float
    trace: list
    attempts: dict
    report: dict
    variant: str


class AnalystGraph:
    def __init__(self, settings, model, data_info, checkpointer):
        self.settings, self.model, self.info = settings, model, data_info
        self.engine = QueryEngine(settings.warehouse, seconds=settings.query_seconds, max_rows=settings.max_rows)
        builder = StateGraph(State)  #将上面的Sew
        for name, node in [("plan", self.plan), ("clarify", self.clarify), ("model", self.reason),
                           ("tools", self.tools), ("report", self.report)]:
            builder.add_node(name, node)
        builder.add_node("route", route)
        builder.add_node("compiled_query", lambda s: execute_plan(s, self.settings, self.engine))
        builder.add_conditional_edges("route", lambda s: "clarify" if s["status"] == "waiting" else
                                      "model" if s["trace"][-1]["path"] == "explore" else "compiled_query")
        builder.add_node("drill", lambda s: drill(s, self.settings, self.engine))
        builder.add_conditional_edges("compiled_query", lambda s: "drill" if s["status"] == "completed"
                                      and any(e.get("path") == "diagnosis" for e in s["trace"]) else "report")
        builder.add_edge("drill", "report")
        builder.add_edge(START, "plan")
        builder.add_conditional_edges("plan", lambda s: (
            "clarify" if s.get("status") == "waiting" else
            ("route" if s["variant"] in V2 else "model") if s.get("status") == "running" else "report"))
        builder.add_edge("clarify", "plan")
        builder.add_conditional_edges("model", lambda s: "tools" if s.get("status") == "tool_pending" else "model" if s.get("status") == "running" else "report")
        builder.add_conditional_edges("tools", lambda s: "model" if s.get("status") == "running" else "report")
        builder.add_edge("report", END)
        self.graph = builder.compile(checkpointer=checkpointer)

    def exhausted(self, state):
        return (state.get("model_calls", 0) >= self.settings.max_model_calls
                or state.get("elapsed", 0) >= self.settings.task_seconds)

    def call(self, state, messages, tools, *, force=None): #最后补读调用预算
        if self.exhausted(state):
            return None, {"status": "partial", "error": "达到模型调用或任务时间上限"}
        start = time.monotonic()
        update = {"model_calls": state.get("model_calls", 0) + 1}
        trace = list(state.get("trace", []))
        try:
            remaining = max(0.1, min(30.0, self.settings.task_seconds - state.get("elapsed", 0)))
            kwargs = {"tool_choice": force} if force else {}
            reply = self.model.bind_tools(tools, **kwargs).invoke(messages, timeout=remaining)
            if not isinstance(reply, AIMessage):
                raise ValueError("模型未返回 AIMessage")
            usage = reply.usage_metadata or {}
            for key in ("input_tokens", "output_tokens"):
                update[key] = state.get(key, 0) + int(usage.get(key, 0))
            trace.append({"event": "model", "call": update["model_calls"], "usage": usage,
                          "elapsed_ms": round((time.monotonic() - start) * 1000, 2)})
            update["elapsed"] = state.get("elapsed", 0) + time.monotonic() - start
            if update["elapsed"] >= self.settings.task_seconds:
                update.update(status="partial", error="达到任务时间上限")
                reply = None
            return reply, {**update, "trace": trace}
        except Exception as exc:
            # Do not persist exception text that could contain request headers or credentials.
            trace.append({"event": "model_error", "type": type(exc).__name__})
            update.update(elapsed=state.get("elapsed", 0) + time.monotonic() - start,
                          status="error", error=f"模型调用失败（{type(exc).__name__}），请检查服务配置或稍后重试。",
                          trace=trace)
            return None, update

    def plan(self, state): #理解问题
        question = state["question"]
        if state.get("inherited"):
            inherited = AnalysisPlan.model_validate(state["inherited"])
            lo, hi = date.fromisoformat(self.info["date_min"]), date.fromisoformat(self.info["date_max"])
            if any(p.end <= lo or p.start > hi for p in inherited.spec.periods):
                return {"status":"unsupported", "plan":{"action":"unsupported", "message":"追问超出当前数据范围。"}}
            return {"status":"running", "plan":inherited.model_dump(mode="json")}
        if state["variant"] in V2 and re.search("广告支出|广告费|获客成本|转化率|广告投入|投放费用", question):
            return {"status": "unsupported", "plan": {"action": "unsupported",
                    "message": "数据源缺少曝光、访问与广告投放记录，无法计算该指标。"}}
        years = [int(y) for y in re.findall(r"20\d{2}", question)]
        lo, hi = date.fromisoformat(self.info["date_min"]), date.fromisoformat(self.info["date_max"])
        months = [(int(y), int(m)) for y, m in re.findall(r"(20\d{2})[-年](\d{1,2})", question)]
        months = [(y, m) for y, m in months if 1 <= m <= 12]
        outside = years and all(y < lo.year or y > hi.year for y in years)
        outside_months = months and all((y, m) < (lo.year, lo.month) or (y, m) > (hi.year, hi.month)
                                        for y, m in months if 1 <= m <= 12)
        if outside or outside_months:
            plan = AnalysisPlan(action="unsupported", message="请求期间与数据范围不重叠。")
            return {"plan": plan.model_dump(mode="json"), "status": "unsupported"}
        if not years and not re.search("最近|最新|最后|全时段|整个数据集|全部期间", question):
            plan = AnalysisPlan(action="clarify", message="请明确统计时间，例如包含年份的月份，或说明按数据中的最近一个月统计。")
            return {"plan": plan.model_dump(mode="json"), "status": "waiting"}
        context = {"question": state["question"], "data_info": self.info}
        if state["variant"] in V2:
            context["v2"] = True
        messages = [
            SystemMessage(content=CATALOG + (V2_GUIDE if state["variant"] in V2 else "") + """
你是电商分析师。先返回create_analysis_plan。
缺少时间或指标含糊则澄清；用户已指明时不可重复问。最近一个月按data_info.date_max所在月，并说明不完整性。
用户问题里所有明确的指标、过滤条件、比较期间和分组必须保留；期间按时间先后排列，最多两个。
对总变化与构成分析，dimensions应包含total以及用户明确要求的category/state。
范围在数据之外、退款/利润/营销因果、写入操作不支持。用户明确要求降幅但数据未下降时如实说明。
"""),
            HumanMessage(content=json.dumps(context, ensure_ascii=False)),
        ]
        reply, update = self.call(state, messages, [create_analysis_plan], force="create_analysis_plan")
        if reply is None:
            return update
        try:
            calls = reply.tool_calls
            if len(calls) != 1 or calls[0]["name"] != "create_analysis_plan":
                raise ValueError("需要一份结构化计划")
            plan = AnalysisPlan.model_validate(calls[0]["args"])
            if plan.action == "analyze":
                lo, hi = date.fromisoformat(self.info["date_min"]), date.fromisoformat(self.info["date_max"])
                for p in plan.spec.periods:
                    if p.end <= lo or p.start > hi:
                        plan = AnalysisPlan(action="unsupported", message="请求期间与数据范围不重叠。")
                        break
            status = {"clarify": "waiting", "unsupported": "unsupported", "analyze": "running"}[plan.action]
            return {**update, "plan": plan.model_dump(mode="json"), "status": status}
        except Exception:
            return {**update, "status": "error", "error": "模型分析计划未通过结构校验"} #理解问题

    def clarify(self, state): #补读暂停与继续
        # No model calls or external side effects before interrupt; node replay is safe.
        answer = interrupt({"question": state["plan"]["message"]})
        return {"question": state["question"] + "\n用户补充：" + str(answer), "status": "running"}

    def reason(self, state):   #请求模型决定下一步
        if self.exhausted(state):
            return {"status": "partial", "error": "达到模型调用或任务时间上限"}
        context = {
            "question": state["question"], "plan": state["plan"],
            "evidence": [{k: v for k, v in e.items() if k not in ("columns",)} for e in state.get("evidence", [])],
            "remaining_model_calls": self.settings.max_model_calls - state.get("model_calls", 0),
            "remaining_queries": self.settings.max_queries - state.get("query_calls", 0),
        }
        system = CATALOG + (V2_GUIDE if state["variant"] in V2 else "") + """
根据分析计划选择下一项查询工具；可在一次回复中调用多个查询。
先完成total，再完成计划要求的其他维度；不要重复成功查询，不得改变期间、指标或过滤条件。
SQL只输出period、group_key和已声明的指标列，前两列为非空文本，指标为数值或NULL。
SQL出错或核验失败时读反馈修正，单个规格最多两次修正。
不使用工具查询之外的知识编造数据。全部完成后调用finish_analysis。
报告摘要与observation用定性语言，数值由程序从引用单元格填入；不要输出任何自行计算的数值。
报告引用query_id来自工具返回。必须说明未完成分析或数据缺失，不把零分母NULL当零。
"""
        messages = [SystemMessage(content=system)] + state.get("messages", []) + [
            HumanMessage(content=json.dumps(context, ensure_ascii=False))]
        successful = {e["spec"]["dimension"] for e in state.get("evidence", [])
                      if e["status"] in ("verified", "executed_unverified", "compiled")}
        required = set(state["plan"].get("dimensions") or ["total"])
        ready = bool(successful) and required.issubset(successful)
        tools = [finish_analysis] if ready else [run_analysis_query, finish_analysis]

        #下面这几句话是调用模型之后的模板吧
        reply, update = self.call(state, messages, tools, force="finish_analysis" if ready else None)
        if reply is None:
            return update
        if reply.invalid_tool_calls or not reply.tool_calls:
            return {**update, "messages": [reply, HumanMessage(content="请使用已提供的工具，查询完成后调用finish_analysis；不要直接输出无结构的结论。")],
                    "status": "running"}
        return {**update, "messages": [reply], "status": "tool_pending"}

    def tools(self, state): #真正执行工具
        started = time.monotonic()
        evidence, messages = list(state.get("evidence", [])), []
        attempts, trace = dict(state.get("attempts", {})), list(state.get("trace", []))
        query_calls = state.get("query_calls", 0)
        draft, status, error = None, "running", None
        calls = state["messages"][-1].tool_calls
        for call in calls:
            remaining = self.settings.task_seconds - state.get("elapsed", 0) - (time.monotonic() - started)
            if remaining <= 0:
                status, error = "partial", "达到任务时间上限"
                break
            if call["name"] == "finish_analysis":
                try:
                    candidate = ReportDraft.model_validate(call["args"]).model_dump(mode="json")
                    preview = build_report(state["question"], state.get("plan"), evidence, candidate)
                    if preview["rejected_citations"]:
                        raise ValueError("报告引用不存在或失败的查询单元格")
                    done = {e["spec"]["dimension"] for e in evidence
                            if e["status"] in ("verified", "executed_unverified", "compiled")}
                    if not set(state["plan"].get("dimensions") or ["total"]).issubset(done):
                        raise ValueError("计划要求的查询尚未完成")
                    draft = candidate
                    status = "completed"
                except Exception:
                    messages.append(ToolMessage(content="报告或引用未通过校验。先完成所需查询，再使用成功结果中完全一致的query_id、period、group_key和metric；可不提供findings。", tool_call_id=call["id"]))
                # Finish can only follow query results in an earlier model turn.
                if draft:
                    break
                continue
            if call["name"] != "run_analysis_query":
                messages.append(ToolMessage(content="未知工具，仅允许查询或完成报告。", tool_call_id=call["id"]))
                continue
            if query_calls >= self.settings.max_queries:
                status, error = "partial", "达到SQL执行次数上限"
                break
            query_calls += 1  # Failed validation attempts consume the same budget.
            query_id = f"q{query_calls}"
            try:
                request = QueryRequest.model_validate(call["args"])
                planned = state["plan"]["spec"]
                submitted = request.spec.model_dump(mode="json")
                for key in ("periods", "metrics", "states", "categories", "cohort"):
                    if submitted.get(key) != planned.get(key):
                        raise ValueError(f"查询 {key} 与已确认计划不一致")
                signature = json.dumps(submitted, sort_keys=True, ensure_ascii=False)
                attempts[signature] = attempts.get(signature, 0) + 1
                if attempts[signature] > self.settings.max_repairs + 1:
                    status, error = "partial", "同一查询规格已超过两次修正"
                    raise ValueError(error)
                result = self.engine.run(request.sql, request.spec, verify=state["variant"] != "baseline",
                                         seconds=remaining)
            except Exception as exc:
                result = {"sql": str(call["args"].get("sql", "")), "spec": call["args"].get("spec", {}),
                          "status": "error", "error": str(exc)[:500], "rows": [], "columns": [],
                          "checks": [], "truncated": False, "elapsed_ms": 0}
            result["id"] = query_id
            evidence.append(result)
            trace.append({"event": "query", "id": query_id, "status": result["status"],
                          "elapsed_ms": result["elapsed_ms"]})
            messages.append(ToolMessage(content=json.dumps(result, ensure_ascii=False), tool_call_id=call["id"]))
            if error:
                break
        update = {"evidence": evidence, "messages": messages, "attempts": attempts, "trace": trace,
                  "query_calls": query_calls, "status": status,
                  "elapsed": state.get("elapsed", 0) + time.monotonic() - started}
        if draft:
            update["draft"] = draft
        if error:
            update["error"] = error
        return update

    def report(self, state):  #生成结果
        evidence = state.get("evidence", [])
        good = [e for e in evidence if e["status"] in ("verified", "executed_unverified", "compiled")]
        status, reason = state.get("status", "error"), state.get("error")
        if status == "completed":
            dimensions = {e["spec"]["dimension"] for e in good}
            required = set(state.get("plan", {}).get("dimensions") or ["total"])
            if not good or not required.issubset(dimensions):
                status, reason = "partial", "缺少成功查询或计划要求的分析维度"
        if status == "unsupported":
            reason = state["plan"]["message"]
        report = build_report(state["question"], state.get("plan"), evidence, state.get("draft"),
                              verified=state["variant"] != "baseline", reason=reason, data_info=self.info)
        if report["rejected_citations"] and status == "completed":
            status = "partial"
        return {"report": report, "status": status, "error": reason or ""}
