# CH03 Structured Output 与结构化数据 · 实验手册

从[课程运行环境](../../../code/运行环境.md)第 2 节更新依赖，确保课程 code/.venv 内有 jsonschema 4.26.0。激活后进入本手册所在目录，按下表任选一条命令。均可独立运行，全部离线，无须 API Key。

guard.py 检查解释器并定位 CH01 的 common/llm_client.py，勿单独搬走 CH03。weather.py 包含讲义中的 Schema 和处理函数。mock_api.py 拦截 SDK 发出的请求，返回固定的样本。它不调用线上模型，也不会自动执行天气查询。

| 对应章节 | 运行命令 | 预测与核对 |
|---|---|---|
| 3.1 | `python 01_text.py` | 日期放在第一行时程序会抛异常吗？观察按行号和按标签的差异。 |
| 3.2 | `python 02_json.py` | 看两份解析失败的行列，再比较另外两份 cities 的类型。 |
| 3.3 | `python 03_schema.py` | 重放 11 组样本。重点看缺键、null、数字城市和错城。 |
| 3.4 | `python 04_formats.py` | 只改格式参数，比较三份实际请求，定位 strict 与 schema。 |
| 3.5 | `python 05_errors.py` | 同一段残缺文本如何分别得到 incomplete 和 invalid_json？ |
| 3.6 | `python 06_evidence.py` | 所有候选都通过结构校验，比较有日期和无日期时的判断。 |
| 3.7 | `python 07_history.py` | 北京换成南京，检查实际发送三条消息，且上一轮仍保留北京。 |
| 3.7 | `python 08_parser.py` | 换成苏州和杭州，观察六个不同结果及服务请求次数。 |

## 改变一个条件

1. `python 07_history.py --case stale` 保持用户更正不变，故意让模拟回复保留北京。应看到 review 和 cities。
2. `python 07_history.py --case follow` 改为追问上海，保留上轮日期。应得到 ready。
3. `python 07_history.py --case lost` 重放历史未发送且回复缺日期的组合故障。与 follow 对照，第二次请求从三条变成一条，程序回查 date_text。两个因素一起改变，不能由此断言真实模型的反应。
4. 以下命令适用于 macOS / Linux 终端。Windows 可在 PowerShell 7.3+ 默认原生参数传递模式运行。若终端丢失双引号，请用下面的 Python 方式传参。

```bash
python 08_parser.py --text '查南京明天的天气' --candidate '{"cities":["南京"],"date_text":null,"task":"weather_query"}'
```

在当前目录的课程 Python 交互环境里也可以执行：

```python
import json, subprocess, sys
data = {"cities": ["南京"], "date_text": None, "task": "weather_query"}
subprocess.run([sys.executable, "08_parser.py", "--text", "查南京明天的天气",
                "--candidate", json.dumps(data)], check=True)
```

只把原话中的“明天”删掉，保持候选不变。前者应回查日期，后者应补问。自定义模式会检查发送路径，判断结果由你对照原话核实。

## 适用范围

核对依据仅覆盖六座城市（成都、北京、上海、南京、杭州、苏州），日期为今天、明天、后天或未给。支持“查南京明天的天气”“帮我查询苏州和杭州后天的天气”“帮我查一下明天的天气”“查成都明天、北京后天的天气”“帮我看看”“帮我写一首诗”“帮我写一首关于成都的诗”等固定句式。双轮追问与更正用 07。未覆盖的表达在候选结构正确时返回 confirm，不能据此评估模型对自然语言的理解能力。

若收到 invalid_json，先核对参数中的双引号和逗号。若提示模块缺失，回到课程 code/ 目录用同一虚拟环境执行依赖安装和 verify_env.py。
