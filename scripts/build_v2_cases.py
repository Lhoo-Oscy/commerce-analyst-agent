"""Authoring manifest. Families stay together, 5 examples per family."""
import json
from datetime import date
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "evaluation" / "v2.jsonl"


def month(y, m):
    return dict(label=f"{y}-{m:02}", start=str(date(y, m, 1)),
                end=str(date(y + (m == 12), m % 12 + 1, 1)))


def cases():
    records = []
    for i, (state, category, alias) in enumerate(zip(
            ["SP", "RJ", "MG", "BA", "PR"],
            ["electronics", "toys", "furniture_decor", "sports_leisure", "health_beauty"],
            ["帮忙拉一下", "报给我", "我想瞅瞅", "查查", "麻烦算下"])):
        m = i + 3
        t, prev = f"2018年{m}月", f"2018年{m-1}月"
        current = month(2018, m)
        two = [month(2018, m-1), current]

        def add(family, split, q, metrics="", dim="total", periods=None, region=False, cat=False,
                action="analyze", capability="common", **extras):
            record = dict(id=f"{family}-{i+1}", family=family, category=family.split("_")[0],
                          split=split, question=q, action=action, capability=capability, **extras)
            if action == "analyze":
                record["spec"] = dict(periods=periods or [current], metrics=metrics.split(),
                                      dimension=dim, states=[state] if region else [],
                                      categories=[category] if cat else [])
            records.append(record)

        add("metric_basket", "dev", f"{t}的订单量和客单价各是多少？", "orders aov")
        add("metric_ledger", "dev", f"{t}收货州 {state} 的销售额和订单数", "gmv orders", region=True)
        add("metric_fulfillment", "validation", f"{t}收货州 {state} 的延迟交付率", "late_rate", region=True)
        add("metric_overview", "test", f"{t}成交金额、去重订单数、客单价和延迟率", "gmv orders aov late_rate")
        add("join_price", "dev", f"{t}品类 {category} 的销售额和客单价", "gmv aov", cat=True)
        add("join_delivery", "dev", f"{t}按品类统计订单量和延迟交付率", "orders late_rate", "category")
        add("join_cross", "validation", f"{t}收货州 {state} 品类 {category} 的订单量", "orders", region=True, cat=True)
        add("join_grain", "test", f"{t}品类 {category} 按地区拆开看销售额和订单量",
            "gmv orders", "state", cat=True)
        add("time_previous", "dev", f"比较{prev}和{t}的销售额及订单数", "gmv orders", periods=two)
        add("time_year", "validation", f"{t}对比2017年{m}月客单价变化", "aov", periods=[month(2017, m), current])
        add("time_relative", "test", f"{t}的延迟交付率和上个月相比呢？", "late_rate", periods=two)
        add("multi_geo", "dev", f"{t}按地区统计订单量和客单价", "orders aov", "state")
        add("multi_change", "dev", f"比较{prev}和{t}，按品类拆解销售额变化", "gmv", "category", two)
        add("multi_diagnose", "test", f"诊断{prev}和{t}的销售额变化，按品类下钻到地区",
            "gmv", "category", two, capability="diagnosis")
        for family, split, scope, label, threshold in [
            ("explore_units", "dev", "items", "商品件数", i+2),
            ("explore_sku", "validation", "skus", "不同商品种数", i+2),
            ("explore_value", "test", "amount", "整单金额（BRL）", (i+1)*100),
        ]:
            add(family, split, f"{t}{label}至少{threshold}的订单量和销售额", "orders gmv",
                capability="explore", cohort={"field": scope, "minimum": threshold})
        add("follow_filter", "dev", f"{t}销售额", "gmv", region=True, capability="follow",
            follow=f"只看收货州 {state}")
        add("follow_time", "validation", f"{prev}品类 {category} 的订单量", "orders", cat=True,
            capability="follow", follow=f"时间改成{t}")
        add("follow_metric", "test", f"{t}收货州 {state} 订单数", "aov", region=True,
            capability="follow", follow="改看客单价")
        add("clarify_time", "dev", f"{alias}收货州 {state} 的订单量", action="clarify")
        add("clarify_scope", "dev", f"{t}品类为？我还没选，先问我具体品类再查销售额", action="clarify")
        add("clarify_metric", "test", f"{t}哪个地区表现最好？用什么指标还没定", action="clarify")
        add("robust_colloquial", "dev", f"{alias}{t}一共卖了多少钱（销售额）", "gmv")
        add("robust_short", "dev", f"2018-0{m}  {state}  GMV ?", "gmv", region=True)
        add("robust_typo", "validation", f"{alias}{t}的客单介（平均订单金额）", "aov")
        unsupported = ["广告支出", "退款笔数", "净利润", "推广转化率", "竞品成交额"]
        add("boundary_source", "dev", f"{t}的{unsupported[i]}是多少？", action="unsupported")
        add("boundary_history", "test", f"{2010+i}年{m}月的销售额", action="unsupported")
        add("anomaly_empty", "dev", f"2016年9月{16+i}日的订单量、销售额和客单价",
            "orders gmv aov", periods=[dict(label="day", start=f"2016-09-{16+i}", end=f"2016-09-{17+i}")])
        add("anomaly_missing", "dev", f"2016年9月16日收货州 {state} 的订单量、客单价和延迟交付率",
            "orders aov late_rate", periods=[dict(label="day", start="2016-09-16", end="2016-09-17")], region=True)
    return sorted(records, key=lambda r: r["id"])


if __name__ == "__main__":
    OUT.write_bytes("".join(json.dumps(c, ensure_ascii=False) + "\n" for c in cases()).encode())
