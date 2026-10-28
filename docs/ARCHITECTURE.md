# 架构与状态

~~~mermaid
flowchart LR
    U[Streamlit / CLI] --> A[FastAPI / Service]
    A --> P[结构化计划]
    P --> C[必要时澄清并保存检查点]
    C --> P
    P --> M[模型选择查询工具]
    M --> S[SQL AST 检查]
    S --> E[SQLite 只读与执行期限]
    E --> V[指标参考与金额对账]
    V --> M
    M --> R[引用结果生成报告]
    A --> DB[(运行记录)]
~~~

## 模块职责

- ingest：从五个CSV建立事实表和批准视图，发布数据质量报告。
- catalog / schemas：四个指标、数据粒度、日期区间与结构化规格。
- sql_guard：三层访问防护、查询期限、行数限制、结果核验。
- queries：可信参考SQL编译器；不负责生成真实模型的SQL。
- agent：有界 LangGraph 流程、工具消息、修正与终止。
- report：从证据渲染数值，按前后期间计算差额。
- service / storage：单任务执行锁、任务历史、检查点与异常状态。
- oracle / evaluate：独立 Pandas 参考与成对评测。
- api / ui / cli：三个入口，不重复业务逻辑。

## 状态与路由

State 保存 question、plan、messages、evidence、attempts、模型/查询计数、Token、活动耗时、trace 和 report。
messages 用 add_messages，其余字段显式更新，避免重放节点时重复累计证据。

plan 调用结构化工具 create_analysis_plan，路由 analyze / clarify / unsupported。
clarify 中 interrupt 不执行模型或外部写入，继续时使用同一个 thread_id 和 Command(resume=answer)。
model 绑定 run_analysis_query 与 finish_analysis；tools 返回 ToolMessage，供下一轮修正或扩展。
report 检查所需维度是否完成，拒绝不存在的数值引用；未完成标 partial。

图检查点不是业务任务记录的替代品：检查点支持图续跑，runs 表用于页面历史与状态。
服务启动把 running 标为 interrupted；waiting 可继续。仅支持单进程，单用户，不含任务队列。

## 可靠性边界

固定指标参考计算验证数值是否符合 QuerySpec；不能证明 QuerySpec 是否正确解释了问题。
Pandas评测独立于SQL编译器，但共享导入视图，因此手算小数据负责验证共同数据口径。
只读授权限制数据面权限，不是任意不可信Python代码沙箱；没有开放Python执行工具。
数据范围与业务范围之外应明确说明不支持。窗口之外的新数据需重新导入并重启服务。

任务总预算按活动处理时间累计；外部模型请求超时单次最多30秒且不自动重试。
不支持硬终止任意自定义第三方模型实现；实际部署使用本项目配置的HTTP模型客户端。
