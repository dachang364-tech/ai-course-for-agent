# CH02 离线实验

使用[课程虚拟环境](../../../code/运行环境.md)，从《Harness Engineering》根目录逐条运行。使用 Python 3.10+ 标准库，所有模型和工具都在内存中模拟。Windows PowerShell 将命令开头的 `code/.venv/bin/python` 换成 `.\code\.venv\Scripts\python.exe`。

```sh
code/.venv/bin/python "S01-Harness 内核与生命周期/CH02-运行状态、事件与组件接口/code/01_trace.py"
code/.venv/bin/python "S01-Harness 内核与生命周期/CH02-运行状态、事件与组件接口/code/02_compare.py"
code/.venv/bin/python "S01-Harness 内核与生命周期/CH02-运行状态、事件与组件接口/code/03_replay.py"
code/.venv/bin/python "S01-Harness 内核与生命周期/CH02-运行状态、事件与组件接口/code/04_versions.py"
```

| 入口 | 对应小节 | 运行前先预测，再核对输出 |
|---|---|---|
| [01_trace.py](01_trace.py) | 2.1–2.3 | 上限 3 轮时验收拒绝，4 轮时已补查但没有新候选，5 轮时通过。查看 a2 与 a4 的日期，并核对旧事件快照和错配拦截。 |
| [02_compare.py](02_compare.py) | 2.4 | 先核对三组模型回复完全相同。错日组同步调整了模型输入断言，两个失败运行的首个差异分别在第 6、8 条。冻结基准记录中的候选与观察，再计算两次验收。 |
| [03_replay.py](03_replay.py) | 2.4 | 删除记录副本中的第 9 条后定位缺失的继续决策。再试来源反馈，脚本应报告第 4 轮输入失配。 |
| [04_versions.py](04_versions.py) | 2.5 | 计划与部署版本不同仍能交付。只把配置所属服务换成库存，观察第 6 条和最后一条。 |

每个入口独立运行，最后显示“通过”。第三个实验会捕获预期的输入失配，其他错误会使脚本退出。若运行环境拦截启动，请检查解释器路径和优化选项，保留 Python 断言。

[控制器](harness.py)采用 2.5 的通用回复结构，用 `kind` 选择分支，`payload` 保存业务对象。2.3 的元组在这里展开为带序号的事件，历史按只读序列传给模型。[天气组件](weather.py)提供固定模型、模拟工具和两种验证器。各次运行使用独立生成的运行标识，讲义用 R1、R2、R3 方便对照。

正文 2.3 的可运行示例直接返回 `ToolRequest` 或 `Candidate`，这里按 2.5 改为 `Reply` 包装。两版组件分别配套使用。同步调用只显式核对 `action_id`，`run_id` 由控制器写入事件。

🧪 想验证脚本会发现什么，可在第二个入口把错日运行的 `FixedModel(PREVIOUS)` 改为 `FixedModel()`，工具仍返回前一天数据。预期第 3 轮日期检查失败。恢复原值后再次运行，三个对照应全部通过。
