"""Trusted metric reference SQL. Model SQL is generated independently."""
from .schemas import QuerySpec
from .semantic import source_for, expression


def quote(value):
    return "'" + str(value).replace("'", "''") + "'"


def reference_sql(spec: QuerySpec) -> str:
    view, amount = source_for(spec)
    dimension = {"total": "'全部'", "month": "month", "state": "state", "category": "category"}[spec.dimension]
    expressions = {m: expression(m, amount) for m in spec.metrics}
    selects = []
    for period in spec.periods:
        predicates = [f"purchase_date>={quote(period.start)}", f"purchase_date<{quote(period.end)}"]
        if spec.cohort:
            limit = spec.cohort.minimum
            condition = {"items": f"COUNT(*) >= {limit}", "skus": f"COUNT(DISTINCT product_id) >= {limit}",
                         "amount": f"SUM(price_cents) >= {limit * 100}"}[spec.cohort.field]
            # Purchase date is order-wide. Push it down without changing the basket before counting.
            window = " AND ".join(predicates)
            predicates.append(f"order_id IN (SELECT order_id FROM v_items WHERE {window} "
                              f"GROUP BY order_id HAVING {condition})")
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
