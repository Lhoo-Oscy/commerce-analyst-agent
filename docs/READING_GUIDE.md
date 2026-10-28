# 两周实现后的精读路线

建议顺序：

1. catalog.py / schemas.py：把“一行是什么”“金额与订单数怎么算”讲清楚。
2. ingest.py：从CSV到订单粒度、明细粒度，找出为何不直接让模型查询五张原表。
3. queries.py / oracle.py：同一指标用SQL和Pandas独立实现，自己手算小数据验证。
4. sql_guard.py：SQL可解析、可执行、结果正确是三个不同问题。
5. agent.py：画出五个节点，跟踪一次错误SQL的ToolMessage怎样触发下一次修正。
6. service.py：区分业务记录ID、thread_id、checkpoint，跑一次澄清后重启续跑。
7. report.py：解释为何数值引用必须落到真实结果单元格。
8. evaluate.py：看懂评分的对象、未覆盖内容、baseline与核验版的公平条件。
9. 最后看API/UI；测试可帮助理解粒度与失败边界，不必逐条精读。

面试前应能自己完成：
- 给四个指标新增一个人工可计算的数据例子。
- 解释订单关联明细为什么会重复，为什么SUM(DISTINCT price)也可能错。
- 找出一次真实失败并按 trace 讲清修正过程。
- 说明核验无法解决的用户意图错误和数据缺失。
- 说明为什么只用一个Agent、SQLite，以及什么时候需要换成PostgreSQL/任务队列。
