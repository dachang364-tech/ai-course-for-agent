# CH05 离线实验

从[课程代码导航](../../../code/README.md)进入，先按[运行环境](../../../code/运行环境.md)准备课程虚拟环境。保留相邻 CH04 的 code 目录，本章直接调用其中的 ContextBuilder。仅需标准库，费用和回执为模拟值，不发送请求。

在本手册所在目录打开终端，先选解释器。macOS 或 Linux 使用下面的命令。

```sh
python_course=../../../code/.venv/bin/python
```

Windows PowerShell 使用下面的命令。

```powershell
$python_course = "..\..\..\code\.venv\Scripts\python.exe"
```

下表使用 macOS 或 Linux 命令。PowerShell 在每条命令前加调用运算符，例如 `& $python_course -B 01_window.py`。每个脚本可单独运行，勿使用关闭断言的 -O。输出中的三元组依次是步骤、输入估计和余额。

| 小节 | 命令 | 先预测，再核对 |
|---|---|---|
| 5.1、5.3 | `$python_course -B 01_window.py` | 比较缩窗与加工具，六次最终余额依次为 0、80、80、0、0、−1 |
| 5.2 | `$python_course -B 02_pairs.py` | 即使窗口只有 750，四种错误仍在选择前拦截 |
| 5.4 | `$python_course -B 03_rollback.py` | 同现额外开销从 0 改为 1，B 退出，余额从 0 变为 70。仅在复核超限时拒发 |
| 5.5 | `$python_course -B 04_usage.py` | 两个模拟输入偏差为 30 和 51，第三次回执缺失 |
| 5.5 | `$python_course -B 05_goal.py` | 只变任务时，900 从余 80 变为差 30。改成 930 刚好容纳 |

跟写 5.4 时，可以在当前目录使用课程解释器导入这份已经组装好的样本。它已包含示例 B 和天气工具，直接从 5.4.5 调用分配器即可，不要再插入 B。

```python
from weather import fixture, estimate
from budget import BudgetAllocator

request, sources, groups = fixture()
draft, rows, trace = BudgetAllocator(1000, 200, 50).allocate(
    request, sources, groups, lambda d: estimate(d, extra=1)
)
print(trace)
```

想验证 5.5 最后一题，在同一目录用课程解释器进入 Python，运行下面的代码。对照两次必要输入和最终余额。

```python
from weather import fixture, estimate
from budget import BudgetAllocator

for more in (True, False):
    args = fixture(diagnose=True, extra_tool=more)
    print(BudgetAllocator(960, 200, 50).allocate(*args, estimate)[2])
```

保留日历工具时必要输入 780，直接拒发。移除后必要输入 680，试放 B 达 750，撤回后余 30。
