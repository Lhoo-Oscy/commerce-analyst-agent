"""Two pages; backend owns all execution and persistence."""
import json
import os
from pathlib import Path

import httpx
import pandas as pd
import streamlit as st

from commerce_agent.catalog import METRICS
from commerce_agent.report import format_value
from commerce_agent.config import ROOT, Settings

st.set_page_config(page_title="电商经营分析 Agent", page_icon="📊", layout="wide")
Settings.load()
api = os.getenv("API_URL", "http://127.0.0.1:8011").rstrip("/")
st.title("电商经营分析 Agent")
page = st.sidebar.radio("页面", ["分析工作台", "评测结果"])
st.sidebar.caption("单用户本地版 · 金额单位 BRL · 查询与核验过程可追溯")


def request(method, path, **kwargs):
    try:
        response = httpx.request(method, api + path, timeout=200, **kwargs)
        response.raise_for_status()
        return response.json()
    except httpx.HTTPStatusError as exc:
        st.error(f"请求失败：{exc.response.text}")
    except httpx.RequestError:
        st.error("无法连接后端，请先启动 API。")
    return None


if page == "分析工作台":
    health = request("GET", "/health")
    if health:
        if health["mode"] == "demo":
            st.warning("离线规则演示模式：不调用大模型，不能代表真实模型能力。")
        if health.get("data"):
            info = health["data"]
            st.caption(f"订单范围 {info['date_min']} 至 {info['date_max']} · "
                       f"{info['included_orders']:,} 笔符合口径订单 · 数据来源 {info['source_kind']}")
            if info["source_kind"] != "olist":
                st.warning("人工构造数据，仅用于演示与测试。")
        else:
            st.warning("尚未导入数据。请按 README 导入 Olist，或在单独目录生成演示数据。")
    with st.expander("指标口径"):
        st.table(pd.DataFrame([{"指标": v["name"], "单位": v["unit"], "口径": v["definition"]}
                              for v in METRICS.values()]))
    question = st.text_area("分析问题", "比较2018年7月和2018年8月的成交商品金额、订单量和客单价，"
                            "并按品类和地区分析金额变化。")
    labels_by_mode = {"v2": "V2 智能分析", "compiled": "标准指标编译",
                      "verified": "V1 带指标核验", "baseline": "V1 基础 ReAct 基线"}
    variant = st.selectbox("执行模式", list(labels_by_mode), format_func=labels_by_mode.get)
    if st.button("开始分析", type="primary", disabled=not question.strip()):
        with st.spinner("正在规划、查询和核验…"):
            run = request("POST", "/analyses", json={"question": question, "variant": variant})
            if run:
                st.session_state["run_id"] = run["id"]
    history = request("GET", "/analyses") or []
    if history:
        options = [r["id"] for r in history]
        labels = {r["id"]: f"{r['created'][:16]} · {r['status']} · {r['question'][:45]}" for r in history}
        selected = st.sidebar.selectbox("历史分析", [""] + options, format_func=lambda x: labels.get(x, "请选择"))
        if selected and st.sidebar.button("打开分析"):
            st.session_state["run_id"] = selected
    run_id = st.session_state.get("run_id")
    if run_id:
        run = request("GET", f"/analyses/{run_id}")
        if run:
            st.subheader("执行结果")
            st.caption(f"任务 {run_id} · 状态 {run['status']} · {run['backend']} / {run['variant']}")
            for event in run.get("trace", []):
                if event["event"] == "route":
                    st.caption(f"路由 {event['path']} · 实际 SQL 执行 {sum(q.get('sql_executions', 0) for q in run.get('evidence', []))} 次")
            columns = st.columns(4)
            for col, label, value in zip(columns, ["模型调用", "SQL尝试", "输入/输出Token", "耗时"],
                [run.get("model_calls", 0), run.get("query_calls", 0),
                 f"{run.get('input_tokens',0)}/{run.get('output_tokens',0)}",
                 f"{run.get('wall_elapsed',0):.1f}s"]):
                col.metric(label, value)
            if run["variant"] == "v2" and run["status"] == "completed":
                with st.form("follow"):
                    follow_text = st.text_input("基于此任务追问", placeholder="只看收货州 SP / 改看客单价 / 和上个月相比")
                    if st.form_submit_button("新建追问任务") and follow_text.strip():
                        child = request("POST", f"/analyses/{run_id}/follow", json={"answer": follow_text})
                        if child:
                            st.session_state.run_id = child["id"]
                            st.rerun()
            if run["status"] == "waiting":
                st.info(run["clarification"]["question"])
                with st.form("clarify"):
                    answer = st.text_input("补充信息")
                    if st.form_submit_button("继续分析") and answer.strip():
                        with st.spinner("继续分析…"):
                            resumed = request("POST", f"/analyses/{run_id}/resume", json={"answer": answer})
                        if resumed:
                            st.rerun()
            if run.get("error"):
                st.warning(run["error"])
            report = run.get("report")
            if report:
                for evidence in run.get("evidence", []):
                    if evidence["status"] in ("verified", "executed_unverified", "compiled") and evidence["spec"].get("dimension") == "total":
                        for row in evidence["rows"]:
                            st.markdown(f"**统计期间：{row['period']}**")
                            metrics = evidence["spec"]["metrics"]
                            cards = st.columns(len(metrics))
                            for card, metric in zip(cards, metrics):
                                card.metric(METRICS[metric]["name"], format_value(metric, row[metric]))
                st.markdown(report["summary"])
                st.download_button("下载完整报告（含SQL和证据）", report["markdown"],
                                   file_name=f"analysis-{run_id}.md", mime="text/markdown")
                for dimension in ["total", "category", "state", "month"]:
                    rows = [c for c in report["comparisons"] if c["metric"] == "gmv" and c["dimension"] == dimension]
                    if rows:
                        st.markdown(f"**{dict(total='总计',category='商品品类',state='收货州',month='月份')[dimension]}：商品金额变化（BRL）**")
                        frame = pd.DataFrame(rows).sort_values("delta")
                        visible = frame.loc[frame["delta"].abs().nlargest(12).index].sort_values("delta")
                        st.bar_chart(visible.set_index("group_key")[["delta"]], horizontal=True)
                        if len(frame) > 12:
                            st.caption("图中仅展示绝对变化最大的十二组，完整分组见下表；计算与核验使用全部分组。")
                        frame["change_percent"] = frame["change_ratio"] * 100
                        st.dataframe(frame[["group_key", "previous", "current", "delta", "change_percent"]],
                            column_config={"group_key": "分组",
                                "previous": st.column_config.NumberColumn("前期金额（BRL）", format="%.2f"),
                                "current": st.column_config.NumberColumn("本期金额（BRL）", format="%.2f"),
                                "delta": st.column_config.NumberColumn("变化金额（BRL）", format="%.2f"),
                                "change_percent": st.column_config.NumberColumn("环比变化（%）", format="%.2f")},
                            hide_index=True, use_container_width=True)
                with st.expander("阅读完整分析报告"):
                    st.markdown(report["markdown"])
                for finding in report["findings"]:
                    st.write(f"{finding['observation']}：{finding['display_value']} [{finding['query_id']}]")
                with st.expander("限制与未完成部分"):
                    for note in report["limitations"]:
                        st.write("- " + note)
            for evidence in run.get("evidence", []):
                with st.expander(f"{evidence['id']} · {evidence['status']} · {evidence.get('elapsed_ms',0)}ms"):
                    st.code(evidence["sql"], language="sql")
                    if evidence.get("error"):
                        st.error(evidence["error"])
                    st.dataframe(pd.DataFrame(evidence["rows"]), hide_index=True, use_container_width=True)
                    st.json(evidence["checks"])
            with st.expander("分析计划与执行轨迹"):
                st.json({"plan": run.get("plan"), "trace": run.get("trace")})
else:
    st.subheader("评测结果")
    st.caption("在命令行运行评测后查看结果。此页面不会触发付费模型调用。")
    paths = sorted((ROOT / "artifacts" / "evaluations").glob("*.json"), reverse=True)
    if not paths:
        st.info("尚无评测报告。请参考 README 运行开发集评测。")
    else:
        chosen = st.selectbox("选择报告", paths, format_func=lambda p: p.name)
        payload = json.loads(Path(chosen).read_text(encoding="utf-8"))
        st.caption(f"{payload['split']} · 模型 {payload.get('model') or payload['backend']} · 来源 {payload['source_kind']}")
        cards = st.columns(len(payload["summary"]))
        for card, (variant, summary) in zip(cards, payload["summary"].items()):
            label = "核验版" if variant == "verified" else "基础基线"
            card.metric(label + "正确任务", f"{summary['correct']} / {summary['n']}")
        summary_frame = pd.DataFrame(payload["summary"]).T.reset_index(names="variant")
        st.dataframe(summary_frame, hide_index=True, use_container_width=True)
        if payload.get("rescoring"):
            st.info("此报告使用修正后的评分器重算已有记录：接受单一过滤分组的等价结果；没有重新调用模型。原始报告已保留。")
        st.warning("题集待人工审阅，样本量较小；任务分数不等于通用SQL能力或完整报告质量。")
        with st.expander("版本、口径与评分修正说明"):
            st.json({k: v for k, v in payload.items() if k != "cases"})
        st.dataframe(pd.DataFrame(payload["cases"]), hide_index=True, use_container_width=True)
        st.download_button("下载评测报告", Path(chosen).read_bytes(), file_name=chosen.name)
