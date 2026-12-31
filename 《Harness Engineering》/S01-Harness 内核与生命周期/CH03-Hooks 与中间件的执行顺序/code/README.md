# CH03 离线实验

从[课程代码导航](../../../code/README.md)进入，按[运行环境](../../../code/运行环境.md)准备课程专用虚拟环境。以下命令都在《Harness Engineering》根目录运行。无需网络、密钥或第三方包。每条命令独立运行，先预测再对照输出，末行应显示“验证通过”。不要使用关闭断言的 `-O`。

## 3.1 通知是否能阻止调用

同一个检查返回 False。先预测忽略返回值和显式判断时的入场次数，再对照两条轨迹。前者执行一次，后者零次。

macOS 或 Linux

```sh
code/.venv/bin/python "S01-Harness 内核与生命周期/CH03-Hooks 与中间件的执行顺序/code/01_hooks.py"
```

Windows PowerShell

```powershell
.\code\.venv\Scripts\python.exe "S01-Harness 内核与生命周期/CH03-Hooks 与中间件的执行顺序/code/01_hooks.py"
```

## 3.2 改变计时范围

每组先看向外包裹的顺序，再看进入顺序。授权从 20 ms 变为 800 ms 时，外层读数从 125 变为 905 ms，内层仍为 100 ms。使用模拟时钟。可将循环中的 800 换成 50 再运行，预测外层 155 ms。

macOS 或 Linux

```sh
code/.venv/bin/python "S01-Harness 内核与生命周期/CH03-Hooks 与中间件的执行顺序/code/02_order.py"
```

Windows PowerShell

```powershell
.\code\.venv\Scripts\python.exe "S01-Harness 内核与生命周期/CH03-Hooks 与中间件的执行顺序/code/02_order.py"
```

## 3.3 对比两种拒绝

放行后证据应同时包含成都和北京。两种拒绝都保留成都，只有直接返回拒绝对象时计时层收到 Denied。检查工具入场和通知列表。

macOS 或 Linux

```sh
code/.venv/bin/python "S01-Harness 内核与生命周期/CH03-Hooks 与中间件的执行顺序/code/03_short_circuit.py"
```

Windows PowerShell

```powershell
.\code\.venv\Scripts\python.exe "S01-Harness 内核与生命周期/CH03-Hooks 与中间件的执行顺序/code/03_short_circuit.py"
```

## 3.4 四条退出路径

先遮住调用方结果，根据清理顺序判断能排除哪些路径。取消用事件同步，实际触发 asyncio 取消。异常与取消均从工具向外清理，核对最终类型和剩余占用为零。

macOS 或 Linux

```sh
code/.venv/bin/python "S01-Harness 内核与生命周期/CH03-Hooks 与中间件的执行顺序/code/04_cleanup.py"
```

Windows PowerShell

```powershell
.\code\.venv\Scripts\python.exe "S01-Harness 内核与生命周期/CH03-Hooks 与中间件的执行顺序/code/04_cleanup.py"
```

## 3.5 移除可选日志

模型与工具分别跑四种出口和两种日志配置。三个数字依次表示实际入场、成功通知、新增回复或证据。拒绝全零，成功全一，异常和取消均为 1、0、0。核对日志关闭后计数不变。测试字符串即使进入模拟异常也不能进入日志。

macOS 或 Linux

```sh
code/.venv/bin/python "S01-Harness 内核与生命周期/CH03-Hooks 与中间件的执行顺序/code/05_guarded_entry.py"
```

Windows PowerShell

```powershell
.\code\.venv\Scripts\python.exe "S01-Harness 内核与生命周期/CH03-Hooks 与中间件的执行顺序/code/05_guarded_entry.py"
```
