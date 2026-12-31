# CH04 离线实验

按[课程运行环境](../../../code/运行环境.md)创建专用虚拟环境。在《Harness Engineering》根目录逐条运行。无需网络或密钥。每个入口先检查解释器和断言开关，最后一行应显示“验证通过”。共享模块 [context_demo.py](context_demo.py) 保存讲义中的模拟事件和组装器，供各入口导入。代码导航见[课程实验列表](../../../code/README.md)。

## 4.1 为什么相同温度无法证明可以比较？

观察同样的两份城市温度，预测将北京实际日期从 14 日改为 15 日后可用城市从 1 个变为 2 个。

macOS 或 Linux

```sh
code/.venv/bin/python "S02-Context Engineering · 上下文工程/CH04-从运行状态组装模型请求/code/01_projection.py"
```

Windows PowerShell

```powershell
.\code\.venv\Scripts\python.exe "S02-Context Engineering · 上下文工程/CH04-从运行状态组装模型请求/code/01_projection.py"
```

## 4.2 如何防止同名动作、未来事件和过期附件混入当前输入？

检查八条乱序候选只留下 R2 的 1 至 6。切换运行、任务、轮次时，附件均应被排除。额外验证缺号与重复抵消时仍能报错。

macOS 或 Linux

```sh
code/.venv/bin/python "S02-Context Engineering · 上下文工程/CH04-从运行状态组装模型请求/code/02_scope.py"
```

Windows PowerShell

```powershell
.\code\.venv\Scripts\python.exe "S02-Context Engineering · 上下文工程/CH04-从运行状态组装模型请求/code/02_scope.py"
```

## 4.3 两组三事件如何还原为两对历史消息？

先手排 c1、c2 的两组消息。错日应保留，两个标识错配、缺结果、重复调用和参数变化应分别停止。把第二个日期从 15 日换成 16 日，并同步将预期值 True 改为 False，观察日期不符的分支。

macOS 或 Linux

```sh
code/.venv/bin/python "S02-Context Engineering · 上下文工程/CH04-从运行状态组装模型请求/code/03_messages.py"
```

Windows PowerShell

```powershell
.\code\.venv\Scripts\python.exe "S02-Context Engineering · 上下文工程/CH04-从运行状态组装模型请求/code/03_messages.py"
```

## 4.4 改变资料能否改写应用规则或伪造比较资格？

观察直接拼接和独立编码的区别。附件中的引号与换行应可原样读回，工具自报的 usable 不能决定验收。检查错日缺北京，正确时差值为 4。

macOS 或 Linux

```sh
code/.venv/bin/python "S02-Context Engineering · 上下文工程/CH04-从运行状态组装模型请求/code/04_boundary.py"
```

Windows PowerShell

```powershell
.\code\.venv\Scripts\python.exe "S02-Context Engineering · 上下文工程/CH04-从运行状态组装模型请求/code/04_boundary.py"
```

## 4.5 如何从请求逐条回查来源并验证任务隔离？

对照打印的完整请求和来源表，从下标 5 找回 R2 第 6 条。核对附件过期只删末条，换任务只剩两条，错误输入在对应步骤停止。

macOS 或 Linux

```sh
code/.venv/bin/python "S02-Context Engineering · 上下文工程/CH04-从运行状态组装模型请求/code/05_builder.py"
```

Windows PowerShell

```powershell
.\code\.venv\Scripts\python.exe "S02-Context Engineering · 上下文工程/CH04-从运行状态组装模型请求/code/05_builder.py"
```
