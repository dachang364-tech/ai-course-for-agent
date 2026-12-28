---
owner: "dc-learn-teacher"
task_id: "R011"
research_version: 1
created_at: "2026-12-28T23:51:07+08:00"
updated_at: "2026-12-28T23:51:07+08:00"
---
## S001 课程现有代码
- 类型与定位：课程 HEAD CH07 code/common/core.py 的 Agent.run、WeatherState.evaluate，model.py 的 INSTRUCTIONS 和 generate，weather.py 的 ToolSystem.execute。
- 核实范围：上述函数与字段静态检查。
- 支持内容：真实联合运行所需的改造点。

## S002 前置研究
- R006 V1 需求解析、R009 V1 反馈循环、R010 V1 组件替换与日期校验，核对实际结论。
- 支持内容：结构与业务验证、计数、完整回传、日期和接口契约。

## S003 独立计算
- 类型：固定样例手算与 Python 标准库断言，日期和温差、路径计数。
- 限制：只验证教学路径的预期，不代表真实模型行为。
