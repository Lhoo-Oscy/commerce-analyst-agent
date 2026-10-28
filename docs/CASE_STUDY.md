# 真实失败案例：品类金额与整单金额混淆

问题：比较七月和八月electronics品类的成交商品金额和客单价。

基线SQL用order_id IN筛选包含electronics的订单，再对v_orders.gmv_cents求和。
一笔订单可以同时有electronics和其他品类，所以这种写法会把其他品类的商品金额也算进来。

|月份|基线金额 BRL|正确品类金额 BRL|
|---|---:|---:|
|2018-07|9,326.85|9,270.95|
|2018-08|11,262.66|10,739.57|

核验版在同一模型回复中提出总计和品类两条SQL：总计查询忘记实现品类筛选，被核验器拒绝；品类查询正确，允许进入报告。
这次真实案例证明了错误查询不会进入最终数值证据，不能声称第二条SQL是模型读到反馈后重写的。
读反馈修正的分支由test_sql_error_repair、test_metric_error_repair等确定性集成测试覆盖。

## 基线实际SQL

~~~sql
SELECT '2018-07' AS period, 'electronics' AS group_key,
       SUM(gmv_cents)/100.0 AS gmv,
       COUNT(DISTINCT order_id) AS orders,
       CASE WHEN COUNT(DISTINCT order_id)=0 THEN NULL
            ELSE (SUM(gmv_cents)/100.0)/COUNT(DISTINCT order_id) END AS aov
FROM v_orders
WHERE purchase_date >= '2018-07-01' AND purchase_date < '2018-08-01'
  AND order_id IN (SELECT order_id FROM v_items WHERE category='electronics')
UNION ALL
SELECT '2018-08' AS period, 'electronics' AS group_key,
       SUM(gmv_cents)/100.0 AS gmv,
       COUNT(DISTINCT order_id) AS orders,
       CASE WHEN COUNT(DISTINCT order_id)=0 THEN NULL
            ELSE (SUM(gmv_cents)/100.0)/COUNT(DISTINCT order_id) END AS aov
FROM v_orders
WHERE purchase_date >= '2018-08-01' AND purchase_date < '2018-09-01'
  AND order_id IN (SELECT order_id FROM v_items WHERE category='electronics')
~~~

## 核验版被拒绝的查询反馈

指标核验失败: ('2018-07', '全部')/gmv: 得到 867953.46, 应为 9270.95; ('2018-07', '全部')/orders: 得到 6159, 应为 142; ('2018-07', '全部')/aov: 得到 140.9244130540672, 应为 65.28838028169015

## 核验版采用的品类查询

~~~sql
SELECT '2018-07' AS period, 'electronics' AS group_key,
  (SELECT COALESCE(SUM(price_cents),0)/100.0 FROM v_items WHERE category = 'electronics' AND purchase_date >= '2018-07-01' AND purchase_date < '2018-08-01') AS gmv,
  (SELECT COUNT(DISTINCT order_id) FROM v_items WHERE category = 'electronics' AND purchase_date >= '2018-07-01' AND purchase_date < '2018-08-01') AS orders,
  CASE WHEN (SELECT COUNT(DISTINCT order_id) FROM v_items WHERE category = 'electronics' AND purchase_date >= '2018-07-01' AND purchase_date < '2018-08-01') = 0 THEN NULL
       ELSE (SELECT COALESCE(SUM(price_cents),0)/100.0 FROM v_items WHERE category = 'electronics' AND purchase_date >= '2018-07-01' AND purchase_date < '2018-08-01') * 1.0 / (SELECT COUNT(DISTINCT order_id) FROM v_items WHERE category = 'electronics' AND purchase_date >= '2018-07-01' AND purchase_date < '2018-08-01') END AS aov
UNION ALL
SELECT '2018-08', 'electronics',
  (SELECT COALESCE(SUM(price_cents),0)/100.0 FROM v_items WHERE category = 'electronics' AND purchase_date >= '2018-08-01' AND purchase_date < '2018-09-01'),
  (SELECT COUNT(DISTINCT order_id) FROM v_items WHERE category = 'electronics' AND purchase_date >= '2018-08-01' AND purchase_date < '2018-09-01'),
  CASE WHEN (SELECT COUNT(DISTINCT order_id) FROM v_items WHERE category = 'electronics' AND purchase_date >= '2018-08-01' AND purchase_date < '2018-09-01') = 0 THEN NULL
       ELSE (SELECT COALESCE(SUM(price_cents),0)/100.0 FROM v_items WHERE category = 'electronics' AND purchase_date >= '2018-08-01' AND purchase_date < '2018-09-01') * 1.0 / (SELECT COUNT(DISTINCT order_id) FROM v_items WHERE category = 'electronics' AND purchase_date >= '2018-08-01' AND purchase_date < '2018-09-01') END
~~~
