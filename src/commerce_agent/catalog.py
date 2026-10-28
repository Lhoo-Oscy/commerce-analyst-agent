METRICS = {
    "gmv": {"name": "成交商品金额", "unit": "BRL", "definition": "已交付且有明细的订单商品金额，不含运费"},
    "orders": {"name": "成交订单量", "unit": "笔", "definition": "同范围内已交付且有明细的去重订单数"},
    "aov": {"name": "客单价", "unit": "BRL/笔", "definition": "成交商品金额 / 成交订单量，零分母返回 NULL"},
    "late_rate": {"name": "延迟交付率", "unit": "ratio", "definition": "实际交付自然日晚于预计自然日的订单数 / 两个日期均有效的订单数"},
}

CATALOG = """
仅有下列批准视图，SQLite 方言：
v_orders：一行一笔已交付且存在商品明细的订单。
  order_id TEXT, purchase_date TEXT(YYYY-MM-DD), month TEXT(YYYY-MM),
  state TEXT(客户收货州代码), gmv REAL(BRL), gmv_cents INTEGER,
  eligible_late INTEGER(两个交付日期有效为1否则0), is_late INTEGER(实际交付自然日晚于预计自然日为1否则0)。
v_items：一行一条上述订单的商品明细。
  order_id TEXT, item_id INTEGER, product_id TEXT, purchase_date TEXT, month TEXT,
  state TEXT, category TEXT(英文品类，缺失为unknown), price REAL(BRL), price_cents INTEGER,
  eligible_late INTEGER, is_late INTEGER。
两个视图数据范围相同，禁止把 v_orders 的金额与 v_items 直接连接后求和。
gmv：v_orders SUM(gmv_cents)/100.0；品类用 v_items SUM(price_cents)/100.0。
orders：COUNT(DISTINCT order_id)。aov=gmv/orders。不能用AVG(price)或SUM(DISTINCT price)。
late_rate：COUNT(DISTINCT CASE WHEN is_late=1 THEN order_id END)*1.0 /
 NULLIF(COUNT(DISTINCT CASE WHEN eligible_late=1 THEN order_id END),0)。
品类延迟率也按去重订单计算。品类订单数重叠，不可相加；金额可相加。
日期按 purchase_date，用 >= start AND < end。退货退款、营销、利润、实时数据不可用。
所有指标只基于数据快照中已交付订单，不代表当月实时确认收入。
结果必须有 period, group_key 和 spec.metrics 指定的列。
period=该期间label；总计group_key='全部'；其他group_key为month/state/category值。
多个期间用 UNION ALL，保留各期间的完整分组，不得只返回TOP N。
无订单的总计也返回一行：gmv=0, orders=0, aov=NULL, late_rate=NULL。
金额保留完整计算精度，不在SQL中过早ROUND；NULL代表无法计算，不是零。
"""
