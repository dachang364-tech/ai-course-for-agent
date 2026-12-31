# CH01 离线实验

从《Harness Engineering》课程根目录开始，按[运行环境](../../../code/运行环境.md)准备 Python 3.10+ 的课程虚拟环境。无需密钥或网络。所有入口共享 [harness.py](harness.py)，其中 `record`、`verify` 和 `run` 对应讲义正文。`replay` 按固定顺序提供模拟响应并打印输入，不能据此判断真实模型的纠错能力。

## 运行一个实验

macOS 或 Linux 在课程根目录执行以下命令。

```sh
chapter="S01-Harness 内核与生命周期/CH01-从工具循环到任务验收/code"
code/.venv/bin/python "$chapter/01_early_answer.py"
```

Windows PowerShell 使用下面两行。

```powershell
$chapter = "S01-Harness 内核与生命周期/CH01-从工具循环到任务验收/code"
.\code\.venv\Scripts\python.exe "$chapter/01_early_answer.py"
```

将命令末尾的文件名换成表中任意一个即可独立运行。保留默认的断言检查，勿加 `-O`。每次先看中间记录，最后核对“验证通过”。如果提示解释器错误，请回到课程根目录核对路径。

| 小节 | 文件 | 先预测，再核对 |
|---|---|---|
| 1、2 | [01_early_answer.py](01_early_answer.py) | 北京由 12°C 改为 15°C，原循环和新循环分别会返回什么？ |
| 3 | [02_observations.py](02_observations.py) | 重复、失败和 0°C 各自改变了哪些键？ |
| 4 | [03_feedback.py](03_feedback.py) | 找出第 3 轮真正收到的最后一条消息 |
| 5 | [04_budget.py](04_budget.py) | 对比上限 4 和 3，定位第一次不同的退出判断 |
| 6 | [05_scenarios.py](05_scenarios.py) | 比较重复查询和工具失败时的输入与最终记录 |
| 6 | [06_transfer.py](06_transfer.py) | 先查乙城，预测提交 5 和 −5 分别会怎样 |

🧪 **自己换一组数据**　复制第六个脚本到同一目录，把甲城改成 8°C、乙城保留 5°C。先写下期望的温差，再把两次提交改为 −3 和 3，同时更新答案断言和末行说明。运行后应看到第三轮被拒绝、第四轮接受 3°C。若改动响应序列，应确保每次调用都有对应的模拟响应，否则 `next` 会抛出 `StopIteration`。
