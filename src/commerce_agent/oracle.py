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
        use_items = spec.dimension == "category" or bool(spec.categories)
        source = self.items if use_items else self.orders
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
                rows.append({"period": period.label, "group_key": str(key),
                             **{m: values[m] for m in spec.metrics}})
        return rows
