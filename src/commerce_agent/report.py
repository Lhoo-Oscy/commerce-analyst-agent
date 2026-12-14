"""Render numeric claims from evidence, never from model-authored prose."""
import re

from .catalog import METRICS


def text_only(text):
    # Numeric claims must use cell references so values are program-rendered.
    return re.sub(r"[0-9０-９]+(?:[.,][0-9０-９]+)*", "〔数字请见证据表〕", text or "")


def format_value(metric, value):
    if value is None:
        return "无法计算（分母为零或日期缺失）"
    if metric == "late_rate":
        return f"{value:.2%}"
    if metric in ("units", "sku_count", "eligible_orders", "late_orders"):
        return f"{int(value):,} {METRICS[metric]['unit']}"
    if metric in ("unit_price", "units_per_order"):
        return f"{value:,.2f} {METRICS[metric]['unit']}"
    if metric == "orders":
        return f"{int(value)} 笔"
    return f"{value:,.2f} {METRICS[metric]['unit']}"


def build_report(question, plan, evidence, draft, *, verified=True, reason=None, data_info=None):
    usable = [e for e in evidence if e["status"] in ("verified", "executed_unverified", "compiled")]
    by_id = {e["id"]: e for e in usable}
    findings, rejected = [], []
    for finding in (draft or {}).get("findings", []):
        query = by_id.get(finding.get("query_id"))
        if not query:
            rejected.append("报告引用了不存在或未通过的查询")
            continue
        row = next((r for r in query["rows"]
                    if str(r["period"]) == finding.get("period")
                    and str(r["group_key"]) == finding.get("group_key")), None)
        metric = finding.get("metric")
        if not row or metric not in query["spec"]["metrics"]:
            rejected.append("报告引用了不存在的结果单元格")
            continue
        findings.append({**finding, "observation": f"{finding['period']} · {finding['group_key']} · {METRICS[metric]['name']}",
                         "model_observation": text_only(finding["observation"]),
                         "value": row[metric], "display_value": format_value(metric, row[metric])})
    comparisons = []
    for query in usable:
        periods = query["spec"]["periods"]
        if len(periods) != 2:
            continue
        first, second = [p["label"] for p in periods]
        indexed = {(r["period"], r["group_key"]): r for r in query["rows"]}
        groups = sorted({r["group_key"] for r in query["rows"]})
        for metric in query["spec"]["metrics"]:
            for group in groups:
                prev = indexed.get((first, group), {}).get(metric)
                current = indexed.get((second, group), {}).get(metric)
                # Missing groups can be zero-filled only for additive amount/count.
                if metric in ("gmv", "orders", "units", "sku_count", "late_orders", "eligible_orders"):
                    prev, current = prev or 0, current or 0
                if prev is None or current is None:
                    continue
                comparisons.append({
                    "query_id": query["id"], "dimension": query["spec"]["dimension"],
                    "group_key": group, "metric": metric, "previous_period": first,
                    "current_period": second, "previous": prev, "current": current,
                    "delta": current - prev,
                    "change_ratio": (current - prev) / prev if prev else None,
                })
    drivers = []
    for query in usable:
        rows = [c for c in comparisons if c["query_id"] == query["id"] and c["metric"] == "gmv"]
        if not rows or query["spec"]["dimension"] not in ("category", "state", "month"):
            continue
        total_delta = sum(row["delta"] for row in rows)
        ranked = sorted(rows, key=lambda row: row["delta"], reverse=total_delta > 0)
        drivers.append({"query_id": query["id"], "dimension": query["spec"]["dimension"],
                        "total_delta": total_delta,
                        "groups": [{**r, "contribution_share": r["delta"] / total_delta if total_delta else None}
                                   for r in ranked[:5]]})
    limitations = [
        "解释可观察的构成变化，不证明营销、竞争等因果关系。",
        "已交付订单口径基于数据快照；原始数据末月可能不完整。",
        "指标核验只检查声明的查询规格，不能保证模型正确理解了用户意图。",
        "品类订单数可重叠；客单价与延迟率不能按分组直接相加。",
        "金额变化贡献率可能为负或超过百分之百，表示其他分组存在抵消；总变化为零时不计算贡献率。",
    ]
    if any(q["status"] == "compiled" for q in usable):
        limitations.append("标准指标经程序编译和业务规则检查，未重复执行参考 SQL。")
    if not verified:
        limitations.append("基础 ReAct 基线：已执行 SQL，但未做指标参考核验。")
    if data_info and data_info.get("source_kind") != "olist":
        limitations.insert(0, "当前使用人工构造演示数据，不是真实 Olist 数据。")
    if reason:
        limitations.append(reason)
    limitations += [text_only(x) for x in (draft or {}).get("limitations", [])]
    limitations += rejected
    statements = []
    for query in usable:
        if query["spec"]["dimension"] != "total":
            continue
        changes = [c for c in comparisons if c["query_id"] == query["id"]]
        if changes:
            labels = query["spec"]["periods"]
            parts = []
            for c in changes:
                direction = "上升" if c["delta"] > 0 else "下降" if c["delta"] < 0 else "持平"
                change = (f"{abs(c['delta'])*100:.2f} 个百分点" if c["metric"] == "late_rate"
                          else format_value(c["metric"], abs(c["delta"])))
                parts.append(f"{METRICS[c['metric']]['name']}{direction} {change}")
            statements.append(f"{labels[1]['label']} 相对 {labels[0]['label']}：" + "；".join(parts) + "。")
        else:
            for row in query["rows"]:
                statements.append(str(row["period"]) + "：" + "；".join(
                    METRICS[m]["name"] + "为 " + format_value(m, row[m]) for m in query["spec"]["metrics"]) + "。")
    summary = "\n\n".join(statements) or "请结合下列分组查询、期间比较和核验记录阅读分析。"
    drilldown = next((e["drill"] for e in usable if "drill" in e), None)
    if drilldown:
        summary += (f"\n\n按总变化方向选择贡献最大的品类 {drilldown['category']}，"
                    f"金额变化 {drilldown['delta']:+,.2f} BRL，已按收货州下钻并核对金额。")
    model_notes = text_only((draft or {}).get("summary", ""))
    lines = ["# 电商经营分析报告", "", f"问题：{question}", "", summary, ""]
    if plan:
        lines += ["## 分析口径", "", "时间按下单日期，结束日期不包含在区间；金额单位 BRL，不含运费。", "",
                  "```json", __import__("json").dumps(plan, ensure_ascii=False, indent=2), "```", ""]
    for finding in findings:
        lines.append(f"- {finding['observation']}：**{finding['display_value']}** "
                     f"[{finding['query_id']} / {finding['period']} / {finding['group_key']}]")
    if comparisons:
        lines += ["", "## 期间变化", "", "|查询|分组|指标|前期|本期|变化|", "|---|---|---|---|---|---|"]
        for c in comparisons:
            metric = c["metric"]
            delta = f"{c['delta']*100:.2f} 个百分点" if metric == "late_rate" else format_value(metric, c["delta"])
            lines.append(f"|{c['query_id']}|{c['group_key']}|{METRICS[metric]['name']}|"
                         f"{format_value(metric,c['previous'])}|{format_value(metric,c['current'])}|{delta}|")
    if drivers:
        lines += ["", "## 金额变化的主要构成", ""]
        for driver in drivers:
            label = next((q["drill"]["category"] for q in usable if q["id"] == driver["query_id"] and "drill" in q), "")
            lines.append(f"{label} {driver['dimension']} 分解 [{driver['query_id']}]，总差额 {driver['total_delta']:,.2f} BRL：")
            for row in driver["groups"]:
                share = "不计算" if row["contribution_share"] is None else f"{row['contribution_share']:.2%}"
                lines.append(f"- {row['group_key']}：差额 {row['delta']:,.2f} BRL，变化贡献率 {share}。")
    for query in usable:
        lines += ["", f"## 查询证据 {query['id']} · {query['status']}", "",
                  "```sql", query["sql"], "```", ""]
        columns = query["columns"]
        lines += ["|" + "|".join(columns) + "|", "|" + "|".join(["---"] * len(columns)) + "|"]
        for row in query["rows"]:
            lines.append("|" + "|".join("NULL" if row[c] is None else str(row[c]) for c in columns) + "|")
        lines.append("")
        lines += [f"- {check['name']}: {'通过' if check['passed'] else '失败'}" for check in query["checks"]]
    if not usable:
        lines += ["", "没有可用于支持数值结论的查询证据。"]
    lines += ["", "## 限制与未完成部分", ""] + ["- " + x for x in limitations]
    return {"drilldown": drilldown, "summary": summary, "model_notes_unreviewed": model_notes, "findings": findings, "comparisons": comparisons,
            "drivers": drivers, "limitations": limitations, "rejected_citations": rejected, "markdown": "\n".join(lines)}
