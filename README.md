# 电商经营分析 Agent

基于 Python、LangChain、LangGraph 的本地电商分析助手。V2 提供 12 项指标、标准查询编译、单层下钻、受限探索和自然月追问。

**[真实模型实验与独立测试](docs/V2_LIVE.md) · [V2 运行与演示](docs/V2.md) · [离线对照](docs/V2_EXPERIMENTS.md) · [任务与验收](tests.md)**

下文保留原有四指标模式的说明。CLI 和 API 未指定 variant 时沿用 verified。

**业务边界**：分析可观察的数值构成，不证明营销、竞争等因果关系。不支持退款、利润、实时经营数据或修改数据库。单用户、一个 API worker。

## 快速开始（Windows）

本机已创建独立 Conda 环境 commerce-analyst-agent，Python 3.12。项目与原论文助手、react-agent 分离。

~~~powershell
conda activate commerce-analyst-agent
cd E:\codex_workspace\commerce-analyst-agent
python -m pip install -r requirements-lock.txt
python -m pip install -e . --no-deps
# 已生成私有 .env；其他机器复制 .env.example，填写聊天模型配置
commerce-agent download
commerce-agent import
commerce-agent data-info
commerce-agent analyze "比较2018年7月和2018年8月的成交商品金额、成交订单量和客单价，并按品类和地区分析金额变化。"
~~~

自动下载失败时，在 https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce 登录下载，
解压五个指定 CSV 至 data/raw，再执行 import。原始 CSV、密钥、业务数据库均不进入 Git。

启动两个终端：

~~~powershell
python -m uvicorn commerce_agent.api:app --host 127.0.0.1 --port 8011
python -m streamlit run src/commerce_agent/ui.py --server.address 127.0.0.1 --server.port 8511 --browser.gatherUsageStats false
~~~

打开 http://127.0.0.1:8511 ，API 文档为 http://127.0.0.1:8011/docs 。
也可以运行 scripts/start.ps1。模型调用可能产生服务商费用，页面展示 Token；未知价格不换算成假费用。

## 不使用网络或密钥的演示

人工数据必须位于不同目录，防止覆盖真实数据：

~~~powershell
commerce-agent --data-dir ./data-demo demo-data
commerce-agent --demo --data-dir ./data-demo analyze "比较2018年7月和2018年8月的成交商品金额，并按品类和地区分析变化"
~~~

离线模型是规则演示，不是 LLM，不计入真实模型准确率。真实模型可直接连接人工数据验证，但界面与报告仍标记人工来源。
筛选品类时可写「品类 electronics」或「electronics 品类」。规则演示使用仓库中的英文品类名，无法识别的品类会先请求澄清。

## 指标与数据粒度

- v_orders：一行一笔已交付且有商品明细的订单。
- v_items：一行一条上述订单的商品明细。不可把订单金额连接明细后重复求和。
- 成交商品金额 gmv：商品价格之和，BRL，不含运费。
- 成交订单量 orders：同范围去重订单数。
- 客单价 aov：gmv / orders；零分母返回 NULL。
- 延迟交付率 late_rate：实际交付自然日晚于预计自然日的订单数 / 两个日期均有效的订单数；按订单去重，同一天交付不算延迟。
- 时间依据下单日期，使用左闭右开区间。数据快照中的已交付状态不代表月末当时的状态。
- 维度为 month、state（收货州）、category（英文品类）；缺失品类进入 unknown。
- 品类金额可相加；品类订单可能重叠，订单数、客单价、比率不可直接跨品类相加。
- 最近一个月锚定符合口径订单的最大下单日期所在月，可能是不完整月。

导入检查五表主键、外键、价格、日期，生成 data/data-quality.json 和各文件 SHA256。
缺失交付日期不进入延迟分母；缺少商品明细的已交付订单单独计数并排除；无效下单日期或金额拒绝导入。
导入通过后原子替换仓库。更换仓库后需重启 API，旧任务不可在新数据上续跑。

## 执行与核验

LangGraph：plan → clarify（interrupt/Command）或 model → tools → model → report。

模型用结构化计划声明期间、指标、过滤条件，再通过 LangChain 工具产生 SQL。
SQL AST 仅允许 SELECT/UNION/非递归 CTE；SQLite 再实施只读连接、视图授权、函数白名单与执行期限。
单条查询三秒、最多二百行；六次模型调用、六次查询尝试、同规格最多两次修正，任务活动时间三分钟。
澄清等待不占活动预算。失败、解析错误、越权与核验失败都保留记录。
查询输出只允许非空文本列 `period`、`group_key` 和规格声明的指标列，指标值为有限数值或 `NULL`。失败查询保留修正所需的诊断信息，结果行在查询通过检查后才纳入证据。

核验版将模型 SQL 与固定指标口径的可信 SQL 参考计算对照，并对可加的金额分组做总额对账。
参考计算不是再次询问模型；其额外数据库计算不计作模型查询尝试，但包含在单次查询期限内。
独立 Pandas 计算用于离线评测。运行时参考 SQL 和模型仍共享数据视图，因此另用手算小数据验证视图和指标。
核验只能证明结果符合声明规格，不能证明规格完全符合用户意图。

报告关键数值、涨跌方向和贡献排序由程序从查询单元格计算；未知/失败查询引用会反馈模型有限修正。
模型定性摘要单独标为未审阅，不作为主报告结论；日期缺失先澄清，明确超出数据范围直接说明不支持。
定性语言与用户意图、因果措辞仍需要人工抽查。没有通过查询的任务不会被标为完整完成。

## 接口

- POST /analyses：{question, variant: verified|baseline}，同步执行，最长约三分钟。
- GET /analyses：最近任务。
- GET /analyses/{id}：计划、证据、检查、调用记录、结果。
- POST /analyses/{id}/resume：{answer}，只允许等待澄清的任务。
- GET /analyses/{id}/report：Markdown 报告。
- GET /health：数据、模式和模型配置状态，不返回密钥。

运行记录、检查点、仓库分别使用 runs.sqlite、checkpoints.sqlite、warehouse.sqlite。
澄清可跨进程重启继续；运行中崩溃的任务标记 interrupted，请重新发起。
本地进程锁限制一次一个分析；不要启用多 worker 或同时用 CLI/API 操作相同记录目录。

## 测试与评测

~~~powershell
python -m pytest -q
python -m ruff check src tests
commerce-agent evaluate --split dev --variant both
# 版本冻结后再运行；不要据此反复调提示词
commerce-agent evaluate --split holdout --variant both
~~~

evaluation/cases.json 有40题，开发/留出各20题：指标12、关联8、比较8、澄清6、边界6。
题集由 AI 起草并做程序核对，**尚待项目所有者人工审阅**。不能宣称已由40名用户或人工专家验收。
自定义题集可通过 `evaluate --cases` 传入。单项分析题使用 `spec`，要求多个查询的题使用 `specs` 数组，数组中每项都须有对应维度的正确结果。
按实际返回的完整结果与独立 Pandas 参考对照；澄清与不支持题按行为评分。
模型和参考计算可能存在共同盲区，分数不等于完整报告质量。

baseline 是同一 ReAct 工具循环去掉执行后指标参考核验的受控对照；共享计划、口径、权限和调用预算，
用于分析核验机制的增益，不冒充其他开源框架的原始基准。交替执行顺序，保存模型名、数据哈希、题集哈希、耗时与Token。
不在代码中预填80%正确率或提升比例；以 artifacts/evaluations/ 的真实记录为准。

## 阅读路线

先读 docs/READING_GUIDE.md，再读 docs/ARCHITECTURE.md、docs/DATA_AND_EVALUATION.md。
实际验证状态见 docs/VALIDATION.md。演示流程与诚实的简历写法见 docs/DEMO_AND_RESUME.md。

## 当前实际结果

2026-10-27：58项测试通过；真实留出集核验版20/20、基线19/20。
含评分器等价分组修正，未重新调用模型；原始与重评分报告均保留。
题目由AI起草、待人工审阅，样本较小，不能解释为通用SQL能力100%。
详见[验证记录](docs/VALIDATION.md)、[真实失败案例](docs/CASE_STUDY.md)与evaluation/results。

演示素材：[截图序列视频（非连续录屏）](docs/demo-walkthrough.webm)、[实际分析报告](docs/examples/olist-july-august.md)。
