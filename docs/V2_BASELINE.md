# V2 改造前快照 · 2026-12-14

- main 与本地标签 archive/pre-v2-20261214 均指向 40062b8dc0d3034f834618b10411fd3a53a34405。恢复阅读可用 `git show archive/pre-v2-20261214:src/commerce_agent/agent.py`。本地未跟踪的 main.py、tutorial.md 保留在工作区，未写入 Git。
- 投递材料记录的是历史 58 项测试，[旧版验证记录](VALIDATION.md)与[旧版评测集](../evaluation/cases.json)原样保留。两次提交 35da761、40062b8 之间有新增测试，无法仅据文件日期断定投递时使用的具体提交。
- 当前快照 Python 3.12.15，执行 `python -m pytest -q --disable-warnings`，73 passed in 13.93s。Windows 下 TestClient 依赖本地回环。测试未使用付费模型。
- [留出集原评分](../evaluation/results/holdout-original-v1.json)与[重评分](../evaluation/results/holdout-final.json)分开保存。修正后 20/20 与 19/20 仅相差一道，不能外推至新业务。
- 已有编译器可覆盖四项指标。当前模型生成 SQL、参考 SQL 核对存在重复执行，两者可能同时遵循错误计划。V2 需要单独核验计划和证据，计量实际执行次数。
