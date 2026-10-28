"""Trusted metric reference SQL. Model SQL is generated independently."""
from .schemas import QuerySpec


def quote(value):
    return "'" + str(value).replace("'", "''") + "'"


def reference_sql(spec: QuerySpec) -> str:
    item_level = spec.dimension == "category" or bool(spec.categories)
    view = "v_items" if item_level else "v_orders"
    amount = "price_cents" if item_level else "gmv_cents"
    dimension = {"total": "'全部'", "month": "month", "state": "state", "category": "category"}[spec.dimension]
    expressions = {
        "gmv": f"COALESCE(SUM({amount}),0)/100.0",
        "orders": "COUNT(DISTINCT order_id)",
        "aov": f"COALESCE(SUM({amount}),0)/100.0/NULLIF(COUNT(DISTINCT order_id),0)",
        "late_rate": ("COUNT(DISTINCT CASE WHEN is_late=1 THEN order_id END)*1.0/"
                      "NULLIF(COUNT(DISTINCT CASE WHEN eligible_late=1 THEN order_id END),0)"),
    }
    selects = []
    for period in spec.periods:
        predicates = [f"purchase_date>={quote(period.start)}", f"purchase_date<{quote(period.end)}"]
        if spec.states:
            predicates.append("state IN (" + ",".join(map(quote, spec.states)) + ")")
        if spec.categories:
            predicates.append("category IN (" + ",".join(map(quote, spec.categories)) + ")")
        columns = [f"{quote(period.label)} AS period", f"{dimension} AS group_key"]
        columns.extend(f"{expressions[m]} AS {m}" for m in spec.metrics)
        sql = "SELECT " + ",".join(columns) + f" FROM {view} WHERE " + " AND ".join(predicates)
        if spec.dimension != "total":
            sql += f" GROUP BY {dimension}"
        selects.append(sql)
    return " UNION ALL ".join(selects) + " ORDER BY period,group_key"
