"""Business definitions shared by the planner, compiler and presentation layer."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Definition:
    name: str
    unit: str
    definition: str
    expression: str
    aliases: tuple[str, ...] = ()
    dependencies: tuple[str, ...] = ()
    additive: bool = False
    needs_items: bool = False


EXTRA = {
    "units": Definition("商品件数", "件", "每条明细计一件", "COUNT(*)", ("销量",), additive=True, needs_items=True),
    "sku_count": Definition("不同商品种数", "种", "按商品 ID 去重", "COUNT(DISTINCT product_id)", needs_items=True),
    "unit_price": Definition("件单价", "BRL/件", "商品金额除以商品件数", "{gmv}/NULLIF({units},0)",
                             dependencies=("gmv", "units"), needs_items=True),
    "units_per_order": Definition("单均件数", "件/笔", "商品件数除以去重订单数", "{units}*1.0/NULLIF({orders},0)",
                                  dependencies=("units", "orders"), needs_items=True),
    "max_price": Definition("最高商品单价", "BRL", "商品明细价格最大值", "MAX(price_cents)/100.0", needs_items=True),
    "min_price": Definition("最低商品单价", "BRL", "商品明细价格最小值", "MIN(price_cents)/100.0", needs_items=True),
    "late_orders": Definition("迟到单数", "笔", "超过预计日期的去重订单数",
                              "COUNT(DISTINCT CASE WHEN is_late=1 THEN order_id END)"),
    "eligible_orders": Definition("有效交付单数", "笔", "两个日期有效的去重订单数",
                                  "COUNT(DISTINCT CASE WHEN eligible_late=1 THEN order_id END)"),
}

REGISTRY = {
    **EXTRA,
    "gmv": Definition("成交商品金额", "BRL", "已交付订单商品金额，不含运费",
                      "COALESCE(SUM({amount}),0)/100.0", ("GMV", "销售额", "成交金额"), additive=True),
    "orders": Definition("成交订单量", "笔", "同范围去重订单数", "COUNT(DISTINCT order_id)",
                         ("订单量", "订单数")),
    "aov": Definition("客单价", "BRL/笔", "成交金额除以订单量，零分母为空",
                      "{gmv}/NULLIF({orders},0)", ("平均订单金额",), ("gmv", "orders")),
    "late_rate": Definition("延迟交付率", "ratio", "两个日期有效的订单中按自然日延迟的比例",
                            "COUNT(DISTINCT CASE WHEN is_late=1 THEN order_id END)*1.0/"
                            "NULLIF(COUNT(DISTINCT CASE WHEN eligible_late=1 THEN order_id END),0)",
                            ("延迟率",)),
}


def source_for(spec):
    items = spec.dimension == "category" or spec.categories or any(
        REGISTRY[m].needs_items for m in spec.metrics)
    return ("v_items", "price_cents") if items else ("v_orders", "gmv_cents")


def expression(metric, amount, stack=()):
    if metric in stack:
        raise ValueError("指标依赖成环")
    definition = REGISTRY[metric]
    values = {dep: expression(dep, amount, (*stack, metric)) for dep in definition.dependencies}
    return definition.expression.format(amount=amount, **values)
