# CH08 · Simple Agent 综合实践

先按[课程运行环境](../../../code/运行环境.md)激活课程 `code/.venv`，运行环境自检后进入本章 `code` 目录。项目包内含实际复用的 CH05、CH07 定义，通过相对导入组织，不依赖前章目录。可将本目录复制到自己的项目，在 Python 3.12 项目专用虚拟环境中安装 `requirements.txt` 并启动。课程环境已经安装这些包。

## 运行完整 CLI

```shell
python -m simple_agent.main "帮我查询成都和北京明天的最高温度，并给出穿衣建议"
```

程序展示提取出的地点和日期，输入 `y` 确认。`--yes` 是明确接受提取结果的快捷选项，主要用于固定测试。`--trace` 打印本任务的模型请求、原始输出、工具调用、事实和停止原因，其中可能含用户问题，请勿公开含敏感信息的记录。

| 模式 | 模型 | 天气工具 |
|---|---|---|
| 默认 `offline` | 预设模型 | 固定成都、北京数据 |
| `live-weather` | 预设模型 | 真实 Open-Meteo |
| `live-model` | 真实 Responses SDK | 固定成都、北京数据 |
| `live` | 真实 Responses SDK | 真实 Open-Meteo |

预设模型仅理解本章固定问句与成都、北京的简单查询，普通问题仅给出示例文本。真实模型的意图识别需要用户核对。真实天气限定国内可核实地点，成都指四川省会、北京指中国首都，重名地点澄清，不保证任意地名唯一匹配。当天时间与预报温度会变化。真实天气数据来自 [Open-Meteo](https://open-meteo.com/)，定位数据来自 [GeoNames](https://www.geonames.org/)。

```shell
python -m simple_agent.main "成都和北京明天最高温" --mode live-weather --yes --trace
```

使用 `live-model` 或 `live` 前，按课程环境说明设置 `OPENAI_API_KEY` 与 `OPENAI_MODEL`。要求模型支持 Responses、结构化输出和函数调用。命令会发起可能计费的请求，默认总预算为 5 次，SDK 自动重试关闭。需要按实际任务调整时显式设置 `--max-calls`。真实模型与实际天气联合运行未在本轮验证（环境未配置完整线上模型参数）。

```shell
python -m simple_agent.main "成都和北京明天最高温" --mode live --max-calls 5 --trace
```

## 八个独立实验

从本章讲义的 8.1～8.6 学习后，按下表定位相应实践。05 每组会打印实际请求、调用 ID、参数、结果、本轮温度事实与连续无进展批次。重点比较 duplicate 的最后两轮，观察计数从 1 到 2。

默认运行全部只使用本地数据或模拟 HTTP 传输，无须凭据。保留断言，不使用 `-O`。

| 小节 | 实验入口与命令 | 核对结果 |
|---|---|---|
| 8.1 | [任务契约](01_task.py) · `python 01_task.py` | 结构错误、缺城、非法日期与可执行输入分别处理 |
| 8.2 | [独立入口](02_entry.py) · `python 02_entry.py` | 普通问答两次模型请求，取消确认零工具，连续任务状态独立 |
| 8.3 | [工具依赖](03_weather.py) · `python 03_weather.py` | 缺定位、错日期被拦截；真实请求用 `--live` |
| 8.4 | [完整循环](04_loop.py) · `python 04_loop.py` | 单城与两城正常完成，逆序温差 -5℃ |
| 8.4、8.5 | [故障对照](05_failures.py) · `python 05_failures.py` | 11 组故障，补查、预算、重复、两阶段超时和提前答案 |
| 8.5 | [SDK 接口验证](06_sdk.py) · `python 06_sdk.py` | 检查实际 SDK 传输参数，输入项 1、1、5、9，普通聊天无工具 |
| 8.6 | [命令行验收](07_cli.py) · `python 07_cli.py` | 普通、单城、双城、缺城和上限，核验退出码 |
| 8.6 | [独立迁移](08_transfer.py) · `python 08_transfer.py` | 24/16、16/21、0/0 的差值分别为 8、-5、0 |

🧪 先预测再运行：在 05 中比较北京补查成功的两组，上限 5 和上限 4。两组都会执行五次工具；后者没有剩余模型请求用于候选答案。查看最后的事实、停止原因和是否有答案。

## 从入口阅读

- [main.py](simple_agent/main.py) 负责配置、装配、确认与显示。
- [task.py](simple_agent/task.py) 负责候选任务检查。[agent.py](simple_agent/agent.py) 负责编排，[budget.py](simple_agent/budget.py) 负责共享模型预算。
- [model.py](simple_agent/model.py) 封装三类模型请求，[protocol.py](simple_agent/protocol.py) 复用 CH05 注册、校验和输出读取器。
- [weather.py](simple_agent/weather.py) 实现定位、时间、预报及工具校验。[state.py](simple_agent/state.py) 维护上下文和事实，[answer.py](simple_agent/answer.py) 核验并渲染结果。
- [mock.py](simple_agent/mock.py) 生成可控故障及示例数据，固定时间为 2026-12-28 16:30 UTC，目标日为 30 日。

## 验证范围及排查

使用 macOS Python 3.12.4 实跑八个入口及全局解释器拦截，真实天气模式通过。若提示虚拟环境错误，检查 `python -c "import sys; print(sys.prefix)"`。如果定位或天气返回 HTTP 错误、超时，先跑离线版，再核对真实请求。`clarify` 时确认日期、城市和具体行政区域。若出现 `limit`，可看事实是否齐全以及最后一轮是否已返回候选答案。
