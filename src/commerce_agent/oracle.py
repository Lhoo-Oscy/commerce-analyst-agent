"""Offline evaluation oracle: independent Pandas aggregation, not the SQL reference compiler."""
import sqlite3
from contextlib import closing

import pandas as pd

from .schemas import QuerySpec


class PandasOracle:
    def __init__(self, database):
        with closing(sqlite3.connect(database.as_uri() + "?mode=ro", uri=True)) as db:
            self.orders = pd.read_sql_query("SELECT * FROM v_orders", db)
            self.items = pd.read_sql_query("SELECT * FROM v_items", db)

    def answer(self, spec: QuerySpec):
        use_items = (spec.dimension == "category" or bool(spec.categories) or
                     bool(set(spec.metrics) & {"units", "sku_count", "unit_price", "units_per_order",
                                               "min_price", "max_price"}))
        source = self.items if use_items else self.orders
        if spec.cohort:
            grouped = self.items.groupby("order_id")
            field = spec.cohort.field
            sizes = (grouped.size() if field == "items" else grouped.product_id.nunique() if field == "skus"
                     else grouped.price_cents.sum() / 100)
            source = source[source.order_id.isin(sizes[sizes >= spec.cohort.minimum].index)]
        amount = "price_cents" if use_items else "gmv_cents"
        rows = []
        for period in spec.periods:
            data = source[(source.purchase_date >= str(period.start)) & (source.purchase_date < str(period.end))]
            if spec.states:
                data = data[data.state.isin(spec.states)]
            if spec.categories:
                data = data[data.category.isin(spec.categories)]
            groups = [("全部", data)] if spec.dimension == "total" else data.groupby(spec.dimension, dropna=False)
            for key, group in groups:
                orders = group.drop_duplicates("order_id")
                count = len(orders)
                gmv = int(group[amount].sum()) / 100
                eligible = int(orders.eligible_late.sum())
                values = {"gmv": gmv, "orders": count, "aov": gmv / count if count else None,
                          "late_rate": int(orders.is_late.sum()) / eligible if eligible else None}
                values.update(eligible_orders=eligible, late_orders=int(orders.is_late.sum()))
                if use_items:
                    n = len(group)
                    values.update(units=n, sku_count=int(group.product_id.nunique()),
                                  unit_price=gmv/n if n else None, units_per_order=n/count if count else None,
                                  max_price=int(group.price_cents.max())/100 if n else None,
                                  min_price=int(group.price_cents.min())/100 if n else None)
                rows.append({"period": period.label, "group_key": str(key),
                             **{m: values[m] for m in spec.metrics}})
        return rows
