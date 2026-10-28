"""Validate five source CSVs and atomically publish an immutable analytical warehouse."""
from decimal import Decimal, InvalidOperation
import hashlib
import json
from pathlib import Path
import sqlite3
from contextlib import closing


FILES = {
    "orders": ("olist_orders_dataset.csv", ["order_id", "customer_id", "order_status",
               "order_purchase_timestamp", "order_delivered_customer_date", "order_estimated_delivery_date"]),
    "items": ("olist_order_items_dataset.csv", ["order_id", "order_item_id", "product_id", "price"]),
    "products": ("olist_products_dataset.csv", ["product_id", "product_category_name"]),
    "customers": ("olist_customers_dataset.csv", ["customer_id", "customer_state"]),
    "translation": ("product_category_name_translation.csv",
                    ["product_category_name", "product_category_name_english"]),
}


def cents(value):
    try:
        amount = Decimal(str(value))
        if not amount.is_finite() or amount < 0 or amount != amount.quantize(Decimal("0.01")):
            raise ValueError("price 必须是非负且最多两位小数")
        return int(amount * 100)
    except (InvalidOperation, ValueError) as exc:
        raise ValueError(f"无效商品价格: {value!r}") from exc


def import_olist(raw: Path, database: Path, *, source_kind="olist"):
    import pandas as pd
    frames = {}
    checks = {}
    hashes = {}
    for name, (filename, columns) in FILES.items():
        path = raw / filename
        if not path.is_file():
            raise FileNotFoundError(f"缺少 {path}")
        frame = pd.read_csv(path, dtype=str, keep_default_na=False)
        missing = set(columns) - set(frame.columns)
        if missing:
            raise ValueError(f"{filename} 缺少字段 {sorted(missing)}")
        frames[name] = frame[columns].copy()
        hashes[filename] = hashlib.sha256(path.read_bytes()).hexdigest()
        keys = ["order_id", "order_item_id"] if name == "items" else [columns[0]]
        if frame[keys].eq("").any().any() or frame.duplicated(keys).any():
            raise ValueError(f"{filename} 主键为空或重复: {keys}")
        checks[name] = {"rows": len(frame), "primary_key": keys, "duplicates": 0}
    orders, items, products, customers, translation = (frames[k] for k in FILES)
    for child, key, parent, parent_key in [
        (items, "order_id", orders, "order_id"),
        (items, "product_id", products, "product_id"),
        (orders, "customer_id", customers, "customer_id"),
    ]:
        n = int((~child[key].isin(parent[parent_key])).sum())
        if n:
            raise ValueError(f"关联不完整: {key} 孤立记录 {n}")
    try:
        item_ids = pd.to_numeric(items["order_item_id"], errors="raise")
        if (item_ids % 1 != 0).any():
            raise ValueError("order_item_id 必须是整数")
        items["order_item_id"] = item_ids.astype("int64")
    except ValueError as exc:
        raise ValueError("order_item_id 必须是整数") from exc
    if (items["order_item_id"] <= 0).any():
        raise ValueError("order_item_id 必须为正数")
    items["price_cents"] = items["price"].map(cents)
    for col in ["order_purchase_timestamp", "order_delivered_customer_date", "order_estimated_delivery_date"]:
        parsed = pd.to_datetime(orders[col], errors="coerce", format="mixed")
        checks[col] = {"missing_or_invalid": int(parsed.isna().sum())}
        if col == "order_purchase_timestamp" and parsed.isna().any():
            raise ValueError("下单时间无效，无法可靠划分统计期间")
        orders[col] = parsed
    sums = items.groupby("order_id").agg(gmv_cents=("price_cents", "sum"), item_count=("price_cents", "size"))
    fact = orders.merge(customers, on="customer_id", validate="many_to_one").merge(
        sums, on="order_id", how="left", validate="one_to_one")
    fact["item_count"] = fact["item_count"].fillna(0).astype("int64")
    fact["gmv_cents"] = fact["gmv_cents"].fillna(0).astype("int64")
    fact["purchase_date"] = fact["order_purchase_timestamp"].dt.strftime("%Y-%m-%d")
    fact["month"] = fact["purchase_date"].str[:7]
    fact["state"] = fact["customer_state"].replace("", "unknown")
    fact["eligible_late"] = (
        fact["order_delivered_customer_date"].notna() & fact["order_estimated_delivery_date"].notna()
    ).astype("int64")
    fact["is_late"] = (
        (fact["order_delivered_customer_date"].dt.normalize() > fact["order_estimated_delivery_date"].dt.normalize())
        & fact["eligible_late"].eq(1)
    ).astype("int64")
    included = fact["order_status"].eq("delivered") & fact["item_count"].gt(0)
    if not included.any():
        raise ValueError("没有符合口径的已交付商品订单")
    item_fact = items.merge(products, on="product_id", validate="many_to_one").merge(
        translation, on="product_category_name", how="left", validate="many_to_one")
    item_fact["category"] = item_fact["product_category_name_english"].fillna("").replace("", "unknown")
    report = {
        "source_kind": source_kind, "source_url": "https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce",
        "sha256": hashes, "checks": checks,
        "raw_date_min": str(fact.purchase_date.min()), "raw_date_max": str(fact.purchase_date.max()),
        "date_min": str(fact.loc[included, "purchase_date"].min()),
        "date_max": str(fact.loc[included, "purchase_date"].max()),
        "included_orders": int(included.sum()),
        "delivered_without_items": int((fact.order_status.eq("delivered") & fact.item_count.eq(0)).sum()),
        "unknown_category_items": int(item_fact.category.eq("unknown").sum()),
        "eligible_late_orders": int(fact.loc[included, "eligible_late"].sum()),
        "currency": "BRL", "late_policy": "calendar_date_strictly_after_estimated_date",
        "notes": ["区间按下单时间；已交付状态是数据快照状态。",
                  "最近一个月按符合口径订单的最大下单日期所在自然月，不保证该月完整。"],
    }
    database.parent.mkdir(parents=True, exist_ok=True)
    temporary = database.with_suffix(".tmp.sqlite")
    if temporary.exists():
        temporary.unlink()
    with closing(sqlite3.connect(temporary)) as db:
        for name, frame in frames.items():
            # Raw tables remain private; model queries cannot access these.
            frame.to_sql("raw_" + name, db, index=False, if_exists="replace")
        fact[["order_id", "purchase_date", "month", "state", "gmv_cents", "item_count",
              "order_status", "eligible_late", "is_late"]].to_sql("fact_orders", db, index=False)
        item_fact[["order_id", "order_item_id", "product_id", "price_cents", "category"]].to_sql(
            "fact_items", db, index=False)
        db.executescript("""
        CREATE UNIQUE INDEX ix_order ON fact_orders(order_id);
        CREATE INDEX ix_purchase ON fact_orders(purchase_date);
        CREATE UNIQUE INDEX ix_item ON fact_items(order_id,order_item_id);
        CREATE VIEW v_orders AS
          SELECT order_id,purchase_date,month,state,gmv_cents,gmv_cents/100.0 AS gmv,eligible_late,is_late
          FROM fact_orders WHERE order_status='delivered' AND item_count>0;
        CREATE VIEW v_items AS
          SELECT i.order_id,i.order_item_id AS item_id,i.product_id,i.price_cents,
                 i.price_cents/100.0 AS price,i.category,o.purchase_date,o.month,o.state,
                 o.eligible_late,o.is_late
          FROM fact_items i JOIN fact_orders o USING(order_id)
          WHERE o.order_status='delivered' AND o.item_count>0;
        CREATE TABLE metadata(key TEXT PRIMARY KEY, value TEXT NOT NULL);
        """)
        db.execute("INSERT INTO metadata VALUES(?,?)", ("import_report", json.dumps(report, ensure_ascii=False)))
        db.commit()
    temporary.replace(database)
    (database.parent / "data-quality.json").write_text(json.dumps(report, ensure_ascii=False, indent=2),
                                                     encoding="utf-8")
    return report


def metadata(database: Path):
    if not database.exists():
        raise FileNotFoundError("尚未导入数据，请先运行 commerce-agent import 或 demo-data")
    with closing(sqlite3.connect(database.as_uri() + "?mode=ro", uri=True)) as db:
        return json.loads(db.execute("SELECT value FROM metadata WHERE key='import_report'").fetchone()[0])


def demo_csvs(directory: Path):
    """Tiny authored fixture, never presented as Olist real data."""
    import pandas as pd
    directory.mkdir(parents=True, exist_ok=True)
    rows = [
        ("o1", "c1", "delivered", "2018-07-01", "2018-07-10", "2018-07-09"),
        ("o2", "c2", "delivered", "2018-07-02", "2018-07-12", "2018-07-15"),
        ("o3", "c1", "delivered", "2018-08-01", "2018-08-03", "2018-08-10"),
        ("o4", "c2", "delivered", "2018-08-02", "2018-08-12", "2018-08-10"),
        ("o5", "c3", "delivered", "2018-08-03", "2018-08-10", ""),
        ("o6", "c1", "delivered", "2018-08-04", "2018-08-10", "2018-08-15"),
        ("o7", "c1", "canceled", "2018-08-05", "", "2018-08-20"),
        ("o8", "c1", "delivered", "2018-08-06", "", "2018-08-20"),
    ]
    data = {
        "orders": pd.DataFrame(rows, columns=FILES["orders"][1]),
        "items": pd.DataFrame([
            ("o1", 1, "p1", "100.00"), ("o1", 2, "p1", "100.00"),
            ("o2", 1, "p2", "50.00"), ("o3", 1, "p1", "80.00"),
            ("o4", 1, "p2", "40.00"), ("o4", 2, "p1", "20.00"),
            ("o5", 1, "p3", "30.00"), ("o7", 1, "p1", "1000.00"),
            ("o8", 1, "p2", "10.00"),
        ], columns=FILES["items"][1]),
        "products": pd.DataFrame([("p1", "eletronicos"), ("p2", "livros"), ("p3", "")],
                                  columns=FILES["products"][1]),
        "customers": pd.DataFrame([("c1", "SP"), ("c2", "RJ"), ("c3", "MG")],
                                   columns=FILES["customers"][1]),
        "translation": pd.DataFrame([("eletronicos", "electronics"), ("livros", "books")],
                                     columns=FILES["translation"][1]),
    }
    for name, frame in data.items():
        frame.to_csv(directory / FILES[name][0], index=False)
    return directory
