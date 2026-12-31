# CH07 离线实验

先按[课程运行环境](../../../code/运行环境.md)准备虚拟环境。从本手册所在的 CH07/code 目录运行，六条命令相互独立。Windows PowerShell 将解释器替换为 `..\..\..\code\.venv\Scripts\python.exe`。06 从同专题 CH05 的 code/weather.py 读取固定源码，仅在内存替换第 29 行，请保留课程目录结构。不需要模型、密钥或网络。看到环境提示时应核对解释器路径，不能使用 -O。

```sh
../../../code/.venv/bin/python -B 01_log.py
../../../code/.venv/bin/python -B 02_trim.py
../../../code/.venv/bin/python -B 03_summary.py
../../../code/.venv/bin/python -B 04_faults.py
../../../code/.venv/bin/python -B 05_rebuild.py
../../../code/.venv/bin/python -B 06_case.py
```

| 小节 | 入口 | 先预测，再核对 |
|---|---|---|
| 7.1–7.2 | 01_log | 100 降至 50，引用第 5–7 行，原文仍有十行 |
| 7.3 | 02_trim | 最后三条以孤立结果开头。预算 80 留 B、C，50 留 C，49 返回 None |
| 7.4 | 03_summary | 原摘要保留 T01，展示待办为空，覆盖位置仍为 8。模拟节省 57% |
| 7.5 | 04_faults | 正常为空列表，三个独立副本分别检出遗漏、漂移和过期 |
| 7.6 | 05_rebuild | 请求从 False 变 True。有效状态允许读、拒绝写，缺状态均拒绝 |
| 7.7 | 06_case | 100 保留三个原组，80 和 62 选择摘要与 C，61 暂停，切换 v2 要重新取证。逐行对照时 62 不够，75 留 B、C |

在 06_case 中把 `(62, "v1", True)` 改成 `(61, "v1", False)` 再运行，观察这一行由发送候选变成缺证据，完成后恢复。若保留 True，断言会捕获预测与结果的差异。

[core.py](core.py) 提供共享函数，入口使用固定标注、简化的调用结果和模拟成本。可从 03 的 apply_event、04 的 check、05 的 verify 和 06 的 choose 追踪判断。实验仅比较预先核对的样本，未调用模型、写工具或真实 Token 计数器。
