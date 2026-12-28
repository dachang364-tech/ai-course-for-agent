---
title: "从零构建一个可用的 Simple Agent"
chapter: "CH08"
stage: "S04"
importance: "核心"
mastery: "应用"
mastery_goal: "独立交付可运行的命令行天气助手，依据调用记录核对两城的预报和建议，能定位工具失败、无效重复或提前结束的原因。"
created_at: "2026-12-29T00:00:11+08:00"
updated_at: "2026-12-29T00:13:58+08:00"
research_refs:
  R011: 1
---
# CH08 从零构建一个可用的 Simple Agent

配套学习资料｜[完整项目与实验手册](code/README.md) · [选择题](选择题.md) · [课程运行环境](../../code/运行环境.md)

> 🎯 **学习目标**　独立交付可运行的命令行天气助手，依据调用记录核对两城的预报和建议，能定位工具失败、无效重复或提前结束的原因。

在前七章中，我们分别学会了模型请求、结构化输出、工具调用和 Agent Loop。现在尝试把这些能力连接到同一个命令行入口。用户输入一句完整的问题，程序需要确认目标、执行工具、核对事实，并返回可解释的结果。

## 8.1 如何进行 Simple Agent 的需求分析与任务设计？

### 8.1.1 先确定我们要交付的程序

先看一个用户希望执行的完整任务。

> 帮我查询成都和北京明天的天气，比较两个城市的最高温度，并给出穿衣建议。

在 CH07 中，调用者已经把城市和问题分别传给控制器。现在用户只输入一句话，程序还需要从原话识别城市和任务类型。本章的命令行程序支持如下输入与交付条件。

| 用户输入 | 任务类型 | 什么时候可以交付 |
| --- | --- | --- |
| Transformer 是什么？ | 普通问答 | 得到完整、非空的文本 |
| 成都明天最高温 | 单城查询 | 成都目标日有有效摄氏最高温，候选答案核验通过 |
| 比较成都和北京明天最高温 | 双城比较 | 两城各有有效事实，日期、单位、温差方向和数值均核验通过 |
| 查明天天气 | 缺少目标 | 请求补充城市 |
| 成都后天最高温 | 超出本课日期范围 | 请用户确认或调整到明天 |

真实接口限定国内可核实地点。教材中的成都指四川省会，北京指中国首都。其他城市需要定位服务返回可唯一确定的地点，遇到重名先澄清；本地固定数据只覆盖成都和北京。程序在确认任务前展示城市及日期，用户可以拒绝错误提取的任务。

### 8.1.2 从一句话中提取任务

用户原话可能包含否定和修正，比如“只查成都，不查北京”。如果使用简单的字符串查找，只要城市名称出现在句子里就加入目标，两个城市都会被执行。我们复用 CH03 的结构化输出，让模型提取一个候选任务。

```python
candidate = {
    "task": "weather_query",
    "cities": ["成都", "北京"],
    "date_text": "明天"
}
```

这个对象里的三个字段分别回答：是哪种任务，要执行哪些城市，用户指的是哪一天。城市顺序也需要保留。如果用户要求北京减成都，不能悄悄换成成都减北京。下面给出意图提取接口的 JSON Schema。

```python
INTENT_SCHEMA = {
    "type": "object",
    "properties": {
        "task": {"type": "string", "enum": ["weather_query", "other", "unclear"]},
        "cities": {"type": "array", "items": {"type": "string"}},
        "date_text": {"type": ["string", "null"]}
    },
    "required": ["task", "cities", "date_text"],
    "additionalProperties": False
}
```

日期允许为 null，城市数组允许为空。如果用户说“查天气”，模型有办法表达信息缺失。若把城市、日期都强制为非空字符串，模型可能通过猜测来满足结构。

结构化输出约束生成的结构。真正执行前，程序还需要核对任务的具体含义。比如把后天当成明天，依然可以通过这个 Schema。8.4 会逐项检查可接受的城市数量和日期，并建立已确认的任务对象。

为了处理更正、否定及重名，课堂项目展示模型提取的城市和日期，让用户确认。确认行为由程序处理，不额外请求模型。用户如果拒绝当前任务，可以重新输入；重名定位结果会停止并提示进一步确认。

### 8.1.3 把成功和失败写成可以验证的条件

> 假设程序运行完后告诉用户“成都高 5℃”。怎样确认它完成了任务？

先找到计算温差所需的两个数值，再找各自的数据来源。最后核对程序返回的日期、单位、温差和任务目标。

| 检查项 | 成功条件 | 失败示例 |
| --- | --- | --- |
| 任务目标 | 用户确认成都、北京及明天 | 错提取上海 |
| 数据依赖 | 天气参数来自定位及当地日期 | 模型猜坐标 |
| 事实 | 两城目标日均有摄氏最高温 | 北京只有今天的预报 |
| 计算 | 21−16=5，成都比北京高 5℃ | 顺序反转，错误说高 5℃ |
| 执行 | 每次模型尝试计入预算，调用与反馈配对 | 达到上限仍继续请求 |

> [!IMPORTANT]
> 日最高温与当前气温描述不同的指标。用户要求的是明日最高温，本章即使取得今天的气温也不能用它完成比较。

输出穿衣建议时，同样需要明确事实范围。我们只查询最高温，因此只能生成基于最高温的粗略建议。后面的实现会给出可检查的教学规则，使建议与已确认事实对应。

## 8.2 如何搭建 Simple Agent 的项目结构？

### 8.2.1 选择一个能够独立启动的项目

CH07 的模型、上下文、工具和状态已经按照职责组织。若简单复制控制器就运行，会发现它依赖前面章节的工具注册、参数校验和响应读取代码。

本章将所需定义迁入同一个 Python 包中。这样可以在项目入口直接装配组件，也可以在课程环境之外创建项目自己的虚拟环境。

```text
simple_agent/
├── __init__.py
├── main.py
├── task.py
├── agent.py
├── budget.py
├── model.py
├── protocol.py
├── weather.py
├── state.py
├── answer.py
└── mock.py
requirements.txt
```

| 模块 | 来源与职责 |
| --- | --- |
| protocol | CH05 的注册、参数检查、调用结果配对与响应读取 |
| model | CH07 模型适配器，扩展意图、聊天、天气三种请求 |
| state | CH07 上下文和运行状态，保留独立任务事实 |
| weather | CH07 的地理编码、时钟、天气及工具系统 |
| task、budget、answer | 新增任务检查、共享预算和答案核验 |
| agent、main | 统一编排入口与配置装配 |
| mock | 固定响应和故障注入，用于独立验证 |

文件之间使用包内相对导入。例如：

```python
from .protocol import validate_ids, check_pairs, make_tool_output
from .state import WeatherState, ContextManager
from .budget import ModelBudget
```

这样项目部署时，不需要依赖前一个章节的绝对路径或动态修改模块搜索目录。

### 8.2.2 模型客户端为什么需要三个方法？

以前 CH07 的 `generate()` 始终给模型提供两城天气指令，并将最终文本解析为 JSON。

现在我们需要支持普通聊天。想象用户问“Transformer 是什么？”，模型返回普通文字，这时候直接调用 `json.loads()` 会报错。因此模型适配器需要选择不同的请求与解析契约。

| 操作 | 模型输入 | 请求参数 | 正常输出 |
| --- | --- | --- | --- |
| extract_intent | 用户问题 | 严格结构化 Schema | 意图对象 |
| chat | 用户问题 | 普通文本指令 | 文本 |
| generate | 历史和已确认 Task | 工具声明、天气指令 | 工具调用或天气候选 |

复用 CH05 的 `parse_response()`，它先检查响应状态、拒绝、工具调用和普通文本。定义一个 `Reply`，将原始输出保留给下一轮，将解析结果提供给控制器。8.4 会给出 `Reply` 和控制器详细实现。

下面展示真实模型适配器的关键部分。意图请求使用 8.1 的 `INTENT_SCHEMA`。

```python
import json
from openai import APITimeoutError, APIError

INTENT_INSTRUCTIONS = (
    "提取用户实际要求的天气任务、按原话排序的城市名、日期原文。"
    "排除被否定的地点。城市缺失返回空数组，日期缺失返回 null。"
    "普通问答为 other，不清楚为 unclear。不能猜城市、日期。"
)


def weather_instructions(task):
    fields = "date、unit（C）、highs（城市名映射到数值）"
    if len(task.cities) == 2:
        fields += "、delta（首城温度减次城温度，四舍五入两位小数）"
    return (
        f"已确认任务：城市顺序 {json.dumps(task.cities, ensure_ascii=False)}，"
        f"当地{task.date_text}最高温。先用 get_location，随后按反馈坐标、"
        "时区、target_date 调用 get_weather。缺日或超时最多补查一次。"
        f"不能猜测；结果齐全后仅返回 JSON，字段为 {fields}。"
        "如缺乏事实，可以返回不完整 JSON，程序会核对。"
    )


class OpenAILLMClient:
    def __init__(self, client, model):
        self.client, self.model = client, model

    def request(self, items, instructions, tools=None, intent=False, weather=False):
        options = dict(model=self.model, input=items,
                       instructions=instructions, store=False)
        if tools is not None:
            options["tools"] = tools
            options["include"] = ["reasoning.encrypted_content"]
        if intent:
            options["text"] = {"format": {
                "type": "json_schema", "name": "task", "strict": True,
                "schema": INTENT_SCHEMA
            }}
        try:
            response = self.client.responses.create(**options)
        except APITimeoutError as exc:
            raise TimeoutError from exc
        except APIError:
            return Reply("api_error", [])
        parsed = parse_response(response)
        output = [item.model_dump(exclude_unset=True) for item in response.output]
        kind = parsed["kind"]
        if kind != "text":
            if kind == "tool_calls" and not weather:
                return Reply("unexpected_tool_calls", output)
            return Reply(kind, output, parsed.get("tool_calls", []))
        value = parsed["text"]
        if intent or weather:
            try:
                value = json.loads(value)
            except ValueError:
                return Reply("bad_answer", output)
        return Reply("intent" if intent else "text", output, answer=value)

    def extract_intent(self, question):
        return self.request([{"role": "user", "content": question}],
                            INTENT_INSTRUCTIONS, intent=True)

    def chat(self, question):
        return self.request([{"role": "user", "content": question}],
                            "直接回答用户的普通问题，不调用天气工具。")

    def generate(self, items, tools, task):
        return self.request(items, weather_instructions(task), tools, weather=True)
```

这三个方法共享同一个原生 SDK 客户端。天气指令按已确认城市数量构建，单城不应被要求生成温差。

模型返回函数调用时，`output` 仍然保存完整 SDK 输出，以便按协议带回历史。支持工具调用的模型可能返回额外推理项，它们会增加历史长度。我们提取 `calls` 来执行函数，并保留 `output` 来构建下一轮，二者用途不同。

### 8.2.3 如何管理配置与对象生命周期？

为便于后面组合代码，下面列出保留的上下文管理和状态定义。两者由 CH07 迁入，工具尝试计数是本章新增字段。

```python
from copy import deepcopy
from datetime import datetime, timezone

class ContextManager:
    def __init__(self, question):
        self.items = [{"role": "user", "content": question}]

    def build(self):
        return deepcopy(self.items)

    def append_turn(self, output, results):
        self.items.extend(deepcopy(output + results))


class WeatherState:
    def __init__(self, cities, started_at=None):
        self.cities = tuple(cities)
        self.started_at = started_at or datetime.now(timezone.utc)
        if self.started_at.utcoffset() is None:
            raise ValueError("需要带时区的任务启动时刻")
        self.locations, self.target_dates, self.highs = {}, {}, {}
        self.seen = set()
        self.tool_attempts = {}

    def facts(self):
        return deepcopy((self.locations, self.target_dates, self.highs))

    def record(self, call, result):
        if not result["ok"]:
            return
        data = result["data"]
        city = data["city"]
        if city not in self.cities:
            return
        self.seen.add((call["name"], city))
        if call["name"] == "get_location":
            self.locations[city] = {k: data[k] for k in
                                    ("latitude", "longitude", "timezone")}
            self.target_dates[city] = data["target_date"]
        elif (call["name"] == "get_weather"
              and data["date"] == self.target_dates.get(city)
              and data["unit"] == "C"):
            self.highs[city] = data["high"]
```

实际应用从环境变量读取 API 密钥和模型名，调用者构建 SDK 客户端和天气 HTTP 客户端。

```python
import os
import httpx
from openai import OpenAI

model_name = os.environ["OPENAI_MODEL"]

with OpenAI(max_retries=0, timeout=30) as model_client:
    with httpx.Client() as weather_client:

        agent = SimpleAgent(
            llm=OpenAILLMClient(model_client, model_name),
            tools=build_http_tools(weather_client),
            max_calls=5
        )

        # 在两个客户端保持打开时处理任务
        result = agent.run(question, confirm)
```

这里的 `confirm` 由命令行层实现。它将候选任务展示给用户，等待确认。

```python
def confirm(task):
    print("待确认", task.cities, task.date_text)
    return input("确认执行？[y/N] ").strip().lower() == "y"
```

模型密钥由 SDK 从环境读取，程序不把密钥写入源码或日志。SDK 设置 `max_retries=0` 是为了让请求计数与控制器预算一致。

对于两个独立的用户任务，模型和工具客户端可以复用。但上下文、事实、成功动作和预算都应重新创建。

| 对象 | 创建时间 |
| --- | --- |
| SDK 客户端、HTTP 客户端、工具注册表 | 组装程序时 |
| 任务开始时刻、任务对象、共享预算 | 每次 run |
| 上下文、运行状态、成功动作与重试计数 | 每次天气循环 |
| 执行记录 | 每次 run 内，由各阶段追加 |

例如先执行成都和北京，再执行单城成都。第二个任务初始事实应该为空。如果第二次执行直接出现北京 16℃，就需要查状态是否错误复用。

工具系统的实际函数调用列表本身可以用于统计多个任务的次数。当前任务的执行次数取“本次结束长度减本次开始长度”。这样两城运行后接单城时，第二次得到 2，而不是累计的 6。

## 8.3 如何接入真实工具并实现工具之间的数据依赖？

### 8.3.1 三项能力如何连接起来？

工具的请求参数并不是独立产生的。用户说“成都明天的最高温”，模型知道城市，但还不知道坐标与任务所指的日历日期。程序先定位，再结合任务开始时刻计算当地明天，最后才能请求预报。

```mermaid
flowchart TD
    A([已确认城市]) --> B[地理编码]
    B --> C{地点可唯一确认？}
    C -->|否| X([定位错误或澄清])
    C -->|是| D[经纬度与时区]
    S[冻结任务启动时刻] --> E[计算当地明天]
    D --> E
    D --> F[保存定位事实]
    E --> F
    F --> G[校验天气请求]
    G --> H{地点、时区、日期一致？}
    H -->|否| Y([返回工具错误])
    H -->|是| I[查询日最高温]
    I --> J{目标日数据有效？}
    J -->|是| Z([返回有效温度])
    J -->|否| Y
    classDef check fill:#FFF2D5,stroke:#B57819,color:#694007
    classDef success fill:#DBF5EB,stroke:#238064,color:#124D40
    classDef error fill:#FDE8E8,stroke:#B94444,color:#7F2020
    class C,H,J check
    class Z success
    class X,Y error
```

本章只将 `get_location` 和 `get_weather` 注册为模型可请求的工具。`get_current_time` 由程序在定位成功后调用，不增加模型发起的工具执行次数。

### 8.3.2 如何获得可靠的地点和目标日？

真实项目使用 [Open-Meteo Geocoding API](https://open-meteo.com/en/docs/geocoding-api)。定位接口根据名称搜索，结果包含经纬度、时区及行政区域。地理编码可能返回同名的多个地点，程序不能直接选第一条。

本章限定国内地点，通过 countryCode 参数缩小搜索区域，并检查名称。成都与北京再按课程明确约定的省会、首都筛选。对于其他城市，如果结果不唯一，则返回 `ambiguous_city`。

```python
import httpx

class ToolError(Exception):
    pass

class HTTPWeather:
    def __init__(self, client):
        self.client = client

    def read(self, url, **params):
        response = self.client.get(url, params=params, timeout=8)
        response.raise_for_status()
        body = response.json()
        if not isinstance(body, dict) or body.get("error"):
            raise ToolError("bad_response")
        return body

    def locate(self, city):
        body = self.read("https://geocoding-api.open-meteo.com/v1/search",
                         name=city, language="zh", countryCode="CN", count=10)
        # 限定国内样例，排除名称不同的模糊匹配。
        matches = [x for x in body.get("results", [])
                   if x.get("country_code") == "CN" and x["name"].removesuffix("市") == city]
        # 样例任务明确指定四川省会成都、中国首都北京。其他任务不能照搬。
        targets = {"成都": ("四川", "PPLA"), "北京": ("北京", "PPLC")}
        if city in targets:
            region, feature = targets[city]
            matches = [x for x in matches
                       if x.get("admin1", "").removesuffix("省").removesuffix("市") == region
                       and x.get("feature_code") == feature]
        if not matches:
            raise ToolError("no_location")
        if len(matches) > 1:
            raise ToolError("ambiguous_city")
        return {k: matches[0][k] for k in ("latitude", "longitude", "timezone")}
```

定位返回 `timezone`，随后调用时钟函数将任务开始时刻转换为当地时间。

```python
from datetime import timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

def get_current_time(started_at, zone):
    try:
        tz = ZoneInfo(zone)
    except ZoneInfoNotFoundError:
        # 部分 Windows 环境没有 IANA 数据。仅兜底本课现代中国两城。
        if zone != "Asia/Shanghai" or started_at.year < 2000:
            raise ToolError("unknown_timezone")
        tz = timezone(timedelta(hours=8))
    return started_at.astimezone(tz)
```

假设任务开始时为 2026-12-28 16:30 UTC。

| 时区 | 当前当地时刻 | 明天 |
| --- | --- | --- |
| UTC | 28 日 16:30 | 29 日 |
| Asia/Shanghai | 29 日 00:30 | 30 日 |

```python
from datetime import datetime, timedelta

started_at = datetime.fromisoformat("2026-12-28T16:30:00+00:00")
local = get_current_time(started_at, "Asia/Shanghai")
target_date = (local.date() + timedelta(days=1)).isoformat()

assert target_date == "2026-12-30"
```

如果任务执行跨过午夜，时钟仍使用冻结的 `started_at`，防止补查时目标日期变化。不同国内地点可能具有不同的时区规则，本实现若在两城比较中发现目标日不同，会返回 `different_dates`，保留两城各自的日期并要求重新明确比较范围。

### 8.3.3 如何保证日最高温来自正确日期？

真实天气使用 [Open-Meteo Forecast API](https://open-meteo.com/en/docs)。

我们明确请求日最高温度 `temperature_2m_max`、摄氏单位、目标日期和时区。地理编码返回的坐标与时区由前一轮反馈提供。

```python
    def weather(self, latitude, longitude, timezone, date):
        data = self.read("https://api.open-meteo.com/v1/forecast",
                         latitude=latitude, longitude=longitude, timezone=timezone,
                         start_date=date, end_date=date, temperature_unit="celsius",
                         daily="temperature_2m_max")
        if data["timezone"] != timezone:
            raise ToolError("wrong_timezone")
        return extract_high(data, date)
```

上面的方法属于前一小节的 `HTTPWeather` 类，将它放在 `locate` 方法之后。返回的日期数组和温度数组按位置对应。假设服务返回：

```python
body = {
    "daily": {
        "time": ["2026-12-29", "2026-12-30"],
        "temperature_2m_max": [19, 21]
    },
    "daily_units": {"temperature_2m_max": "°C"}
}
```

这里需要定位目标日期在数组中的位置，并确认对应值真实有效。

```python
import math

def finite(x):
    return type(x) in (int, float) and math.isfinite(x)


def extract_high(body, day):
    daily = body["daily"]
    days, values = daily["time"], daily["temperature_2m_max"]
    if not isinstance(days, list) or not isinstance(values, list) or len(days) != len(values):
        raise ToolError("bad_series")
    if day not in days:
        raise ToolError("missing_target_date")
    if days.count(day) != 1:
        raise ToolError("ambiguous_date")
    high = values[days.index(day)]
    if body["daily_units"]["temperature_2m_max"] != "°C":
        raise ToolError("wrong_unit")
    if not finite(high):
        raise ToolError("bad_temperature")
    return high
```

```python
assert extract_high(body, "2026-12-30") == 21
```

🧪 **改变一个条件。** 将返回日期改成只有 29 日，最高温为 19℃。此时虽然 HTTP 请求成功，但没有证明 30 日的最高温，工具应该返回 `missing_target_date`。若只取第一项，错误就会在这一层发生。

### 8.3.4 怎样把真实服务接入统一工具系统？

继续使用 CH05 的 `register` 和 `parse_args`。CH07 已经将模型看到的工具声明与实际执行函数绑定在同一注册表。

```python
def schema():
    fields = {"latitude": "number", "longitude": "number",
              "timezone": "string", "date": "string"}
    return dict(type="function", name="get_weather", strict=True,
                description="按定位结果中的坐标、时区和目标日期查最高温。",
                parameters=dict(type="object", additionalProperties=False,
                                properties={k: {"type": v} for k, v in fields.items()},
                                required=list(fields)))


class ToolSystem:
    def __init__(self, locate, weather):
        self.registry = {}
        register(self.registry, location_tool, locate, check_city)
        register(self.registry, schema(), weather, lambda p: None)
        self.invocations = []

    def definitions(self):
        return [e["definition"] for e in self.registry.values()]

    def execute(self, call, state):
        name = call["name"]
        entry = self.registry.get(name)
        if not entry:
            return failure("unknown_tool")
        p, error = parse_args(entry, call["arguments"])
        if error:
            return failure(error)
        if name == "get_location":
            city = p["city"]
            if city not in state.cities:
                return failure("unexpected_city")
        else:
            matches = [c for c, loc in state.locations.items()
                       if all(p[k] == v for k, v in loc.items())]
            if len(matches) != 1:
                return failure("need_location")
            city = matches[0]
            if state.target_dates[city] != p["date"]:
                return failure("wrong_date")
        key = (name, city)
        if state.tool_attempts.get(key, 0) >= 2 and key not in state.seen:
            return failure("retry_exhausted")
        if key in state.seen:
            return failure("duplicate")
        try:
            state.tool_attempts[key] = state.tool_attempts.get(key, 0) + 1
            self.invocations.append((call["call_id"], name, city))
            value = entry["fn"](**p)
            if name == "get_location":
                lat, lon, zone = value["latitude"], value["longitude"], value["timezone"]
                if not (finite(lat) and finite(lon) and abs(lat) <= 90 and abs(lon) <= 180
                        and isinstance(zone, str) and zone):
                    return failure("bad_location")
                now = get_current_time(state.started_at, zone)
                day = (now.date() + timedelta(days=1)).isoformat()
                data = dict(city=city, latitude=lat, longitude=lon, timezone=zone,
                            target_date=day)
            else:
                if not finite(value):
                    return failure("bad_temperature")
                data = dict(city=city, date=p["date"], high=value, unit="C")
        except ToolError as exc:
            return failure(str(exc))
        except (TimeoutError, httpx.TimeoutException):
            return failure("timeout")
        except httpx.HTTPError:
            return failure("http_error")
        except (KeyError, TypeError, ValueError, AttributeError, OverflowError):
            return failure("bad_response")
        return {"ok": True, "data": data}


def build_mock_tools():
    def weather(latitude, longitude, timezone, date):
        return {(30.67, 104.06): 21, (39.90, 116.41): 16}[latitude, longitude]
    return ToolSystem(get_location, weather)


def build_http_tools(client):
    source = HTTPWeather(client)
    return ToolSystem(source.locate, source.weather)
```

注意两个与完成检查有关的地方。

第一，在真正调用天气服务前检查当前状态中的地点和目标日。模型如果还没有获得北京坐标就请求查询，返回 `need_location`，不会进入外部函数。

第二，只有成功执行并通过校验的结果能够登记为事实。成功动作可阻止后续重复执行。失败动作最多允许两次实际尝试，其后以错误反馈告知模型。这样即使另一个城市的某次操作产生进展，也无法让单个失败动作无限补查。

工具执行次数在真正进入注册函数之前追加，参数被拦截不会增加实际调用次数。运行状态里的动作尝试计数按任务创建。下面用表格核对三个容易混淆的场景。

| 输入或条件 | 结果 | 实际工具执行次数增加 |
| --- | --- | --- |
| 未定位，模型直接给天气坐标 | need_location | 0 |
| 地点正确，目标为 30 日，模型请求 29 日 | wrong_date | 0 |
| 参数正确，HTTP 返回错误 | http_error | 1 |
| 已经成功查询，换新调用 ID 再查 | duplicate | 0 |
| 参数正确，得到有效最高温 | ok | 1 |

工具执行完毕后，天气状态和模型上下文仍要分别更新。下一节会把这个流程完整组装起来。

> [!NOTE]
> 8.4 直接复用 `WeatherState`、`ContextManager`、`ToolSystem` 以及 CH05 的 `validate_ids`、`check_pairs` 和 `make_tool_output`。具体定义见前章相应小节。运行时 `SimpleAgent` 的 `run` 是类中的方法，下面的独立函数片段需缩进放入该类。为复现固定样例，完整实现通过可注入时钟替换 `datetime.now(timezone.utc)`，并增加工具计数、停止原因记录。`mock_llm` 和 `mock_tools` 是用于推演固定反馈的对象，具体绑定和验证在 8.5 展开。真实天气接口创建时须传入仍打开的 HTTP 客户端。

### 8.3.5 组装前确认完整入口的执行分支

下面的图补充说明天气目标的用户确认、普通问答的响应检查和答案核验的归属。图中天气循环只在产生候选答案或达到停止条件后返回。控制器读取任务状态中的事实，调用答案核验函数作出最终判断。

```mermaid
flowchart TD
    A([用户问题]) --> B[意图提取及任务检查]
    B --> C{任务明确？}
    C -->|否| Q([澄清或返回提取错误])
    C -->|是| D{天气任务？}
    D -->|否| E[普通模型请求]
    E --> F{完整有效的文本？}
    F -->|是| R([交付回答])
    F -->|否| X([返回停止原因])
    D -->|是| G{用户确认目标？}
    G -->|否| Q
    G -->|是| H[运行天气循环至返回]
    H --> I{候选答案已生成？}
    I -->|否且停止| X
    I -->|是| J[控制器调用答案核验函数]
    S[运行状态事实] --> J
    J --> K{核验通过？}
    K -->|是| R
    K -->|否| X
    classDef check fill:#FFF2D5,stroke:#B57819,color:#694007
    classDef ok fill:#DBF5EB,stroke:#238064,color:#124D40
    classDef error fill:#FDE8E8,stroke:#B94444,color:#7F2020
    class C,D,F,G,I,K check
    class R ok
    class Q,X error
```

下一节开头的 `run(question)` 用于引出待实现的入口，正式签名为 `run(question, confirm)`。8.4.7 的状态赋值与调用 ID 是纸面推演快照，真正的固定时钟装配见 8.5.1。8.4 中的时序图将核验画成读取状态的协作行为，具体执行者是控制器调用的 `evaluate_answer` 函数。末尾总结图表示成功主路径。

### 8.3.6 从教学控制器片段到项目入口的接线

8.4 先解释核心循环，项目入口还会展示实际调用次数与停止原因。将下一节的两个方法合并到同一个类后，补上下面三处代码。

在 `run` 创建共享预算之后，保存当前实际工具调用计数：

```python
start_tools = len(self.tools.invocations)
```

普通问答、确认取消及意图异常均从 `run` 内部的 `finish` 返回。其结果字典增加 `"tool_executions": 0`。天气分支则将原本直接返回 `self.run_weather(...)` 的行展开：

```python
result = self.run_weather(
    question, task, started_at, budget
)
result["tool_executions"] = (
    len(self.tools.invocations) - start_tools
)
result["trace"] = deepcopy(result["trace"])
return result
```

这样所有从 `run` 返回的结果都有同一个 `tool_executions` 字段，8.6.1 的显示函数可以直接读取。如果去掉这个字段，即使已经查询成功，显示阶段也会出现 KeyError。

在 `run_weather` 中，每批执行完毕、更新 `stalls` 后且检查阈值之前，追加：

```python
event["stalls"] = stalls

if stalls >= 2:
    return finish("no_progress")
```

两个方法各自的 `finish` 都应在返回前将停止原因写入最后一次实际模型记录（有记录时）。

```python
if budget.trace:
    budget.trace[-1]["stop"] = reason
```

这些是完整项目新增的观测字段。控制器仍按下一节所示的原则处理预算、工具调用与候选答案。


## 8.4 如何实现完整的 Simple Agent 执行流程？

在 CH07 中，我们已经实现了一个由多个组件组成的 Agent。

现在，我们尝试直接把这个 Agent 接入命令行程序，让用户输入任意问题。

```python
question = input("用户：")

result = agent.run(question)
```

用户可能提出三种不同的问题。

| 用户输入 | 预期行为 |
|---|---|
| Transformer 是什么？ | 直接回答 |
| 成都明天的最高温是多少？ | 查询一座城市的天气 |
| 比较成都和北京明天的最高温，并给出穿衣建议 | 查询两座城市，比较温差并生成建议 |

用户还可能只输入一句“帮我查一下明天的天气”，此时程序需要进一步确认城市。

我们需要将任务识别、Agent Loop、工具执行、运行状态和答案生成连接起来，形成一条完整的执行流程。

### 8.4.1 从用户输入到最终结果，需要经过哪些阶段？

以本章的综合任务为例。

> 帮我查询成都和北京明天的天气，比较两个城市的最高温度，并给出穿衣建议。

整个执行过程可以划分为三个阶段。

```mermaid
flowchart TD
    U([用户输入]) --> A[任务识别]
    A --> B{任务是否明确？}
    B -->|否| Q([请求澄清])
    B -->|是| C{任务类型}

    C -->|普通问答| L[直接请求模型]
    C -->|天气查询| S[创建任务状态]

    subgraph LOOP[Agent Loop]
        S --> M[构建上下文并请求模型]
        M --> D{模型输出类型}
        D -->|工具请求| T[校验并执行工具]
        T --> E[更新事实并追加反馈]
        E --> F{允许继续执行？}
        F -->|是| M
        D -->|候选答案| V{核对任务事实}
    end

    F -->|否| X([返回当前进展及停止原因])
    D -->|响应异常| X
    V -->|通过| R[生成温差与穿衣建议]
    V -->|失败| X
    R --> Z([最终结果])
    L --> Z

    classDef normal fill:#EAF2FF,stroke:#4776AA,color:#17385C
    classDef check fill:#FFF2D5,stroke:#B57819,color:#694007
    classDef done fill:#DBF5EB,stroke:#238064,color:#124D40
    classDef error fill:#FDE8E8,stroke:#B94444,color:#7F2020

    class A,L,S,M,T,E,R normal
    class B,C,D,F,V check
    class Z done
    class X error
```

第一个阶段负责理解用户想做什么。

第二个阶段根据任务类型，决定是否进入 Agent Loop。天气任务需要模型、工具和运行状态相互协作。

第三个阶段根据执行过程中获得的事实核对答案，并将结果交给用户。

这里有一个重要的设计决定。

**任务目标应在执行工具之前明确，后续模型提出的动作必须符合已经确认的任务目标。**

如果用户要查询成都和北京，模型在第二轮突然请求上海天气，工具执行器就需要检查这个请求是否符合当前任务。

### 8.4.2 如何定义一个明确的任务？

首先复用 CH03 学习过的 Structured Output。

将用户的自然语言问题转换为一个结构化对象。

```python
{
    "task": "weather_query",
    "cities": ["成都", "北京"],
    "date_text": "明天"
}
```

对于普通问题：

```python
{
    "task": "other",
    "cities": [],
    "date_text": None
}
```

对于缺少城市的天气问题：

```python
{
    "task": "weather_query",
    "cities": [],
    "date_text": "明天"
}
```

这些都是模型提取出的候选任务。程序还需要核对任务类型、字段是否合法，以及是否属于当前 Agent 支持的范围。

本例将已确认的任务保存为一个 `Task` 对象。

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class Task:
    kind: str
    cities: tuple[str, ...] = ()
    date_text: str | None = None
```

这里使用 `frozen=True`，使任务对象创建后不能直接修改字段。

例如：

```python
task = Task(
    kind="weather_query",
    cities=("成都", "北京"),
    date_text="明天"
)
```

模型可以决定先查询成都还是北京，但程序维护的目标城市仍然是这两座城市。接下来，编写候选任务的检查函数。

```python
def prepare_task(candidate):

    if not isinstance(candidate, dict):
        return None, "invalid_intent"

    if set(candidate) != {
        "task", "cities", "date_text"
    }:
        return None, "invalid_intent"

    kind = candidate["task"]
    cities = candidate["cities"]
    date_text = candidate["date_text"]

    if not isinstance(cities, list):
        return None, "invalid_intent"

    if any(
        not isinstance(city, str) or not city.strip()
        for city in cities
    ):
        return None, "invalid_intent"

    if date_text is not None and not isinstance(date_text, str):
        return None, "invalid_intent"

    if kind == "unclear":
        return None, "clarify"

    if kind == "other":
        return Task(kind="other"), "ready"

    if kind != "weather_query":
        return None, "invalid_intent"

    if not 1 <= len(cities) <= 2:
        return None, "clarify"

    if len(set(cities)) != len(cities):
        return None, "clarify"

    if date_text != "明天":
        return None, "clarify"

    return Task(
        kind="weather_query",
        cities=tuple(cities),
        date_text=date_text
    ), "ready"
```

为什么需要区分 `invalid_intent` 和 `clarify`？

观察下面四组输入。

| 模型提取结果 | 检查结果 | 原因 |
|---|---|---|
| `cities=["成都","北京"]`，日期为明天 | `ready` | 满足任务要求 |
| `cities=[]`，日期为明天 | `clarify` | 缺少目标城市 |
| `cities="成都"` | `invalid_intent` | 字段类型错误 |
| `cities=["成都"]`，日期为明年 | `clarify` | 超出当前支持范围 |

`invalid_intent` 表示需求提取结果不符合接口约定，应该检查模型调用或解析过程。

`clarify` 表示还需要用户补充信息，或者将需求调整为当前程序能够处理的范围。

此外，代码只能检查候选任务的结构和支持条件。如果用户说“只查成都，不查北京”，模型仍有可能把两个城市都提取出来。

因此，命令行入口应该能够展示提取出的天气任务，由用户确认目标城市和日期，再交给后续控制器执行。地点重名时，还需要确认具体的行政区域。

### 8.4.3 如何让整个执行过程共享模型调用预算？

在 CH06 和 CH07 中，我们使用 `max_calls` 限制 Agent Loop 的模型调用次数。

现在，进入 Agent Loop 之前，程序已经调用了一次模型进行意图识别。

假设我们仍然将 `max_calls` 设置为 5。

如果只限制循环内部的调用次数，整个任务最多可能使用 6 次模型请求。

| 执行阶段 | 模型请求次数 |
|---|---:|
| 意图识别 | 1 |
| Agent Loop | 最多 5 |
| 总计 | 最多 6 |

如果应用希望每个任务最多调用模型 5 次，就需要让不同阶段共享同一个预算对象。

我们同时利用这个对象管理模型请求记录。

先沿用 CH07 定义的 `Reply`。

```python
from dataclasses import dataclass, field


@dataclass
class Reply:
    kind: str
    output: list
    calls: list = field(default_factory=list)
    answer: object = None
```

然后实现模型调用预算。

```python
from copy import deepcopy


class ModelBudget:

    def __init__(self, maximum=5):

        self.maximum = maximum
        self.trace = []

    @property
    def used(self):

        return len(self.trace)

    @property
    def remaining(self):

        return self.maximum - self.used

    def ask(self, stage, operation, items):

        # 单次逻辑请求最多尝试两次
        for _ in range(2):

            # 每次实际发起请求前检查预算
            if self.remaining <= 0:
                return Reply("limit", [])

            event = {
                "attempt": self.used + 1,
                "stage": stage,
                "input": deepcopy(items),
                "actions": []
            }

            # 发起请求之前就计入一次
            self.trace.append(event)

            try:
                reply = operation()

            except TimeoutError:

                event["kind"] = "timeout"
                continue

            event.update(
                kind=reply.kind,
                output=deepcopy(reply.output)
            )

            return reply

        return Reply("retry_exhausted", [])
```

其中 `operation` 是一个可以调用的函数。它内部可以执行意图提取、普通问答或者天气任务中的模型请求。

例如：

```python
reply = budget.ask(
    stage="intent",
    operation=lambda: llm.extract_intent(question),
    items=[{"role": "user", "content": question}]
)
```

这里需要沿用前面章节的客户端配置，将 SDK 自动重试关闭，并由模型适配器将 SDK 超时转换成 `TimeoutError`。这样才能按照程序发起的模型请求准确计数。

假设意图识别第一次超时、第二次成功。

```text
第 1 次请求 → timeout
第 2 次请求 → intent
```

此时：

```python
budget.used
# 2

budget.remaining
# 3
```

如果后面两城天气任务需要 3 次模型请求，仍然可以刚好完成。

如果需求提取阶段已经耗尽预算，天气循环就不会再发起模型请求。

> [!IMPORTANT]
> **失败的模型请求同样消耗预算。** 工具调用次数则单独记录。一次模型请求可以提出多个工具调用。

### 8.4.4 如何统一单城市与两城市天气任务的完成条件？

在 CH07 中，天气任务固定要求比较两座城市。

当时的 `WeatherState.evaluate()` 中有这样的代码。

```python
a, b = self.cities
```

如果现在只有一座城市：

```python
cities = ("成都",)
```

这段解包代码无法运行。

因此，本章需要将完成条件从固定的两城比较扩展为支持不同数量的城市。

我们继续使用 CH07 的 `WeatherState` 保存：

```python
state.cities
state.locations
state.target_dates
state.highs
state.seen
```

它负责维护定位结果、目标日期、有效温度和已经成功执行的动作。

现在重新实现答案构造函数，根据状态计算程序认可的正确结果。

```python
def expected_answer(state):

    # 检查是否缺少目标城市的天气事实
    missing = [
        city
        for city in state.cities
        if city not in state.highs
    ]

    if missing:
        return "missing_data", None

    # 检查目标日期
    dates = {
        state.target_dates[city]
        for city in state.cities
    }

    if len(dates) != 1:
        return "different_dates", None

    answer = {
        "date": next(iter(dates)),
        "unit": "C",
        "highs": {
            city: state.highs[city]
            for city in state.cities
        }
    }

    # 只有比较任务才需要温差
    if len(state.cities) == 2:

        a, b = state.cities

        answer["delta"] = round(
            state.highs[a] - state.highs[b],
            2
        )

    return "completed", answer
```

假设成都已经获得有效天气数据。

```python
state.cities = ("成都",)

state.target_dates = {
    "成都": "2026-12-30"
}

state.highs = {
    "成都": 21
}
```

调用：

```python
reason, answer = expected_answer(state)
```

得到：

```python
reason = "completed"

answer = {
    "date": "2026-12-30",
    "unit": "C",
    "highs": {
        "成都": 21
    }
}
```

如果任务要求查询成都和北京，而程序只获得成都的数据：

```python
state.cities = ("成都", "北京")

state.highs = {
    "成都": 21
}
```

则得到：

```python
reason = "missing_data"

answer = None
```

两种情况下，`state.highs` 中都有成都的最高温，但任务是否完成取决于 `state.cities` 所定义的目标。

接下来，编写候选答案的核验函数。

```python
def evaluate_answer(state, candidate):

    reason, expected = expected_answer(state)

    if reason != "completed":
        return reason

    if candidate != expected:
        return "wrong_answer"

    # 避免 Python 中 True == 1 的情况
    if any(
        type(value) not in (int, float)
        for value in candidate["highs"].values()
    ):
        return "wrong_answer"

    if "delta" in expected:

        if type(candidate["delta"]) not in (int, float):
            return "wrong_answer"

    return "completed"
```

这里可以看出一个重要的关系。

**天气工具负责提供事实，模型负责给出候选答案，程序依据事实判断候选答案是否正确。**

### 8.4.5 如何编写完整的 Agent Loop？

现在，我们已经具备了几个关键组件。

| 组件 | 使用的接口 | 来源 |
|---|---|---|
| 模型调用层 | `llm.generate(items, tools, task)` | CH07 扩展 |
| 上下文管理 | `build()`、`append_turn()` | CH07 |
| 工具系统 | `definitions()`、`execute()` | CH05、CH07 |
| 运行状态 | `record()`、`facts()` | CH07 |
| 调用预算 | `ask()` | 本节 |
| 完成检查 | `evaluate_answer()` | 本节 |

模型调用层需要根据 `task` 构建天气任务指令。例如，单城任务要求返回 `date`、`unit` 和 `highs`，双城任务还要求返回 `delta`。

已经确认的城市顺序也应该明确提供给模型。

否则，用户要求计算成都减北京，模型可能理解为计算北京减成都。

下面重点实现控制器。

```python
class SimpleAgent:

    def __init__(
        self,
        llm,
        tools,
        state_factory=WeatherState,
        max_calls=5
    ):

        self.llm = llm
        self.tools = tools
        self.state_factory = state_factory
        self.max_calls = max_calls

    def run_weather(
        self,
        question,
        task,
        started_at,
        budget
    ):

        # 单次任务拥有独立状态及上下文
        state = self.state_factory(
            task.cities,
            started_at
        )

        context = ContextManager(question)

        stalls = 0
        used_ids = set()

        def finish(reason, answer=None):

            return {
                "reason": reason,
                "answer": answer,
                "state": state,
                "trace": budget.trace,
                "model_attempts": budget.used
            }

        while True:

            # 1. 构建当前模型输入
            items = context.build()

            # 2. 在共享预算内发起模型请求
            reply = budget.ask(
                stage="weather",
                operation=lambda: self.llm.generate(
                    items,
                    self.tools.definitions(),
                    task
                ),
                items=items
            )

            # 3. 处理候选答案
            if reply.kind == "text":

                verdict = evaluate_answer(
                    state,
                    reply.answer
                )

                if verdict == "completed":

                    return finish(
                        verdict,
                        reply.answer
                    )

                return finish(verdict)

            # 4. 处理其他停止条件
            if reply.kind != "tool_calls":

                return finish(reply.kind)

            event = budget.trace[-1]

            # 5. 在实际执行前检查调用 ID
            try:

                ids = validate_ids(reply.calls)

                if used_ids.intersection(ids):
                    raise ValueError("调用 ID 重复")

            except ValueError:

                return finish("invalid_ids")

            used_ids.update(ids)

            # 6. 保存本批执行前的状态
            before = state.facts()

            results = []

            for call in reply.calls:

                # 校验参数和执行前置条件
                result = self.tools.execute(
                    call,
                    state
                )

                # 登记有效事实
                state.record(call, result)

                # 保存本次执行记录
                event["actions"].append({
                    "call": deepcopy(call),
                    "result": deepcopy(result)
                })

                # 每条调用均生成对应反馈
                results.append(
                    make_tool_output(
                        call["call_id"],
                        result
                    )
                )

            # 7. 检查调用与结果是否完整配对
            check_pairs(
                reply.calls,
                results
            )

            # 8. 更新下一轮上下文
            context.append_turn(
                reply.output,
                results
            )

            event["results"] = deepcopy(results)
            event["facts"] = state.facts()

            # 9. 处理需要用户确认的地点
            ambiguous = any(
                action["result"].get("error")
                == "ambiguous_city"
                for action in event["actions"]
            )

            if ambiguous:

                return finish("clarify")

            # 10. 判断本批是否取得新进展
            if before == state.facts():

                stalls += 1

            else:

                stalls = 0

            if stalls >= 2:

                return finish("no_progress")
```

这里复用了前面章节的 `validate_ids()`、`check_pairs()` 和 `make_tool_output()`。

工具系统仍然负责检查目标城市、坐标、日期、单位及成功动作的重复执行。控制器在整批工具处理结束后检查进展。整个任务的模型调用次数由 `ModelBudget` 统一限制。

我们详细分析几个容易忽略的地方。

#### 为什么调用 ID 检查与重复动作检测要分别处理？

假设模型连续提出下面两个请求。

```python
{
    "call_id": "call_c",
    "name": "get_weather",
    "arguments": "..."
}
```

```python
{
    "call_id": "call_e",
    "name": "get_weather",
    "arguments": "..."
}
```

这两个请求拥有不同的 `call_id`，因此调用 ID 检查可以通过。

不过，如果它们请求的是同一个城市、同一日期，并且第一次已经成功执行，那么第二次属于重复动作。

| 检查对象 | 判断依据 | 负责组件 |
|---|---|---|
| 调用 ID 重复 | `call_id` | 控制器 |
| 工具动作重复 | 工具名称、已确认任务和参数语义 | 工具系统与运行状态 |
| 任务没有进展 | 整批执行前后的有效事实 | 控制器 |
| 调用预算耗尽 | 已发起的模型请求次数 | ModelBudget |

三种检查可能在不同的时间触发。

调用 ID 重复会在执行前拦截整批请求。重复动作则需要给该调用生成错误反馈，使模型知道为什么没有重新执行工具。

#### 为什么需要等整批工具执行完成后再判断进展？

假设同一轮模型提出两个请求。

| 调用 | 执行结果 |
|---|---|
| 重新查询已经成功的成都 | `duplicate` |
| 首次查询北京 | 成功，获得 16℃ |

处理第一条时，运行状态没有增加新事实。

处理第二条时，北京已经获得有效温度。

因此，整批执行取得了进展。

如果在第一条调用之后就检查无进展次数并停止，就可能导致后面合法的北京查询被提前中断。

这也是代码将进展检查放在 `for call in reply.calls` 循环之后的原因。

### 8.4.6 如何将普通问答、任务识别和 Agent Loop 连接起来？

现在，天气执行控制器已经实现。我们还需要一个总入口，负责创建任务、选择执行方式和统一返回结果。为 `SimpleAgent` 增加下面的 `run()` 方法：

```python
from datetime import datetime, timezone


def run(self, question, confirm):

    # 在任务开始时冻结一次时间
    started_at = datetime.now(timezone.utc)

    # 每个任务拥有独立预算
    budget = ModelBudget(self.max_calls)

    def finish(reason, answer=None):

        return {
            "reason": reason,
            "answer": answer,
            "state": None,
            "trace": budget.trace,
            "model_attempts": budget.used
        }

    user_items = [
        {
            "role": "user",
            "content": question
        }
    ]

    # 1. 使用结构化输出提取任务
    extraction = budget.ask(
        stage="intent",
        operation=lambda: self.llm.extract_intent(
            question
        ),
        items=user_items
    )

    if extraction.kind != "intent":

        return finish(extraction.kind)

    # 2. 检查任务结构与支持范围
    task, status = prepare_task(
        extraction.answer
    )

    if status != "ready":

        return finish(status)

    # 3. 普通问题走直接回答分支
    if task.kind == "other":

        reply = budget.ask(
            stage="chat",
            operation=lambda: self.llm.chat(
                question
            ),
            items=user_items
        )

        if reply.kind != "text":

            return finish(reply.kind)

        if (
            not isinstance(reply.answer, str)
            or not reply.answer.strip()
        ):

            return finish("bad_answer")

        return finish(
            "completed",
            reply.answer
        )

    # 4. 确认天气任务目标
    if not confirm(task):

        return finish("clarify")

    # 5. 进入天气 Agent Loop
    return self.run_weather(
        question,
        task,
        started_at,
        budget
    )
```

`confirm()` 由调用者提供，例如命令行程序可以展示任务，等待用户确认。模型调用层也需要相应提供三个方法。

| 方法 | 请求方式 | 候选结果 |
|---|---|---|
| `extract_intent(question)` | Structured Output | 任务对象 |
| `chat(question)` | 普通模型请求，无天气工具声明 | 文本回答 |
| `generate(items, tools, task)` | Function Calling | 工具请求或结构化天气答案 |

这三个方法可以复用底层的 SDK 客户端，并分别配置指令和响应解析方式。如果在普通聊天中直接复用 CH07 的天气模型调用方法，就可能出现下面的情况。

```python
reply = "Transformer 是一种神经网络架构。"

json.loads(reply)
```

由于普通文本不满足 JSON 语法，解析会失败。因此，总入口先根据已经提取的任务类型选择模型调用方法。

#### 不同输入对应的执行路径

| 输入 | 意图识别 | 后续执行 |
|---|---|---|
| Transformer 是什么？ | `other` | 一次直接回答 |
| 成都明天的天气 | `weather_query`，单城 | 天气循环 |
| 成都和北京明天的天气 | `weather_query`，双城 | 天气循环 |
| 明天的天气怎么样？ | `weather_query`，缺城 | 请求澄清 |
| 提取结果格式不合法 | `invalid_intent` | 返回解析问题 |

普通问答在正常情况下消耗 2 次模型请求，分别用于意图识别和直接回答。缺少目标城市的天气任务会在意图识别后停止，天气工具执行次数为 0。

### 8.4.7 完整推演一次两城天气查询

现在，将刚才实现的组件连接起来。

```python
agent = SimpleAgent(
    llm=mock_llm,
    tools=mock_tools,
    max_calls=5
)
```

其中 `mock_llm` 是按照已知反馈构造下一次请求的预设模型，`mock_tools` 使用固定数据。为了便于复算，假设任务启动时刻固定为：

```text
2026-12-28 16:30:00 UTC
```

成都和北京均使用 `Asia/Shanghai` 时区。

```text
当地时间：2026-12-29 00:30:00
目标日期：2026-12-30
```

模拟天气为：

| 城市 | 日期 | 最高温度 |
|---|---|---:|
| 成都 | 2026-12-30 | 21℃ |
| 北京 | 2026-12-30 | 16℃ |

📥 **用户输入**

> 帮我查询成都和北京明天的天气，比较两个城市的最高温度，并给出穿衣建议。

#### 第一次模型请求：识别任务

模型调用层执行：

```python
llm.extract_intent(question)
```

返回候选任务：

```python
{
    "task": "weather_query",
    "cities": ["成都", "北京"],
    "date_text": "明天"
}
```

程序验证结构，并向用户展示待确认任务。假设用户确认了成都、北京和明天。此时创建的目标为：

```python
Task(
    kind="weather_query",
    cities=("成都", "北京"),
    date_text="明天"
)
```

预算变化为：

```python
budget.used
# 1

budget.remaining
# 4
```

注意，这时还没有执行任何天气工具。

#### 第二次模型请求：获取两座城市的位置

程序进入天气循环。

初始任务状态：

```python
state.cities = ("成都", "北京")

state.locations = {}

state.target_dates = {}

state.highs = {}
```

初始上下文只有一条用户消息。确认后的任务通过模型指令另行提供。模型提出两个工具请求。

| `call_id` | 工具 | 参数 |
|---|---|---|
| `call_a` | `get_location` | `{"city":"成都"}` |
| `call_b` | `get_location` | `{"city":"北京"}` |

控制器将两个请求交给工具系统执行。成都的定位结果如下。

```python
{
    "ok": True,
    "data": {
        "city": "成都",
        "latitude": 30.67,
        "longitude": 104.06,
        "timezone": "Asia/Shanghai",
        "target_date": "2026-12-30"
    }
}
```

这里的 `target_date` 由程序根据定位得到的时区、任务开始时冻结的时间计算。北京完成定位后得到另一份结果。

```python
{
    "ok": True,
    "data": {
        "city": "北京",
        "latitude": 39.90,
        "longitude": 116.41,
        "timezone": "Asia/Shanghai",
        "target_date": "2026-12-30"
    }
}
```

控制器调用 `state.record()`，保存位置和目标日期。当前状态如下。

```python
state.locations = {
    "成都": {
        "latitude": 30.67,
        "longitude": 104.06,
        "timezone": "Asia/Shanghai"
    },
    "北京": {
        "latitude": 39.90,
        "longitude": 116.41,
        "timezone": "Asia/Shanghai"
    }
}

state.target_dates = {
    "成都": "2026-12-30",
    "北京": "2026-12-30"
}

state.highs = {}
```

虽然当前还没有温度，但已经获得天气查询需要的前置事实。

因此，这一轮属于有效进展。

随后，模型输出与两个工具反馈被追加至上下文。

对于本例的预设模型，历史输入项从 1 增加到 5。

```text
0. 用户问题
1. 成都定位请求
2. 北京定位请求
3. 成都定位结果
4. 北京定位结果
```

此时预算为：

```text
已使用：2
剩余：3
```

#### 第三次模型请求：查询两城天气

模型看到前一轮定位反馈，开始构造天气查询参数。

```python
[
    {
        "call_id": "call_c",
        "name": "get_weather",
        "arguments": {
            "latitude": 30.67,
            "longitude": 104.06,
            "timezone": "Asia/Shanghai",
            "date": "2026-12-30"
        }
    },
    {
        "call_id": "call_d",
        "name": "get_weather",
        "arguments": {
            "latitude": 39.90,
            "longitude": 116.41,
            "timezone": "Asia/Shanghai",
            "date": "2026-12-30"
        }
    }
]
```

为便于阅读，这里将 `arguments` 展示为解析后的字典。实际接口中它是 JSON 字符串。

工具执行器在发起查询之前检查请求参数。

| 检查项 | 成都请求 | 北京请求 |
|---|---|---|
| 坐标来自已知定位 | 通过 | 通过 |
| 时区符合定位结果 | 通过 | 通过 |
| 日期符合目标日期 | 通过 | 通过 |
| 是否已成功查询过 | 否 | 否 |

假设天气服务返回对应日期的有效温度。

```python
chengdu_result = {
    "ok": True,
    "data": {
        "city": "成都",
        "date": "2026-12-30",
        "high": 21,
        "unit": "C"
    }
}
```

```python
beijing_result = {
    "ok": True,
    "data": {
        "city": "北京",
        "date": "2026-12-30",
        "high": 16,
        "unit": "C"
    }
}
```

状态更新后：

```python
state.highs = {
    "成都": 21,
    "北京": 16
}
```

双方的最高温都已经确认。

上下文新增两个天气请求和两个工具结果，历史输入项从 5 增加到 9。

预算变为：

```text
已使用：3
剩余：2
```

#### 第四次模型请求：生成候选答案

模型已经获得完成任务所需要的数据，因此返回候选答案。

```python
{
    "date": "2026-12-30",
    "unit": "C",
    "highs": {
        "成都": 21,
        "北京": 16
    },
    "delta": 5
}
```

控制器调用：

```python
verdict = evaluate_answer(
    state,
    reply.answer
)
```

程序首先核对目标城市的数据是否齐全，然后确认日期和单位。

最后计算温差。

$$
\Delta T = T_{\text{成都}} - T_{\text{北京}}
$$

代入：

$$
\Delta T = 21 - 16 = 5℃
$$

候选答案中的温差为 5℃，与程序依据实际工具结果计算出的值一致。

因此：

```python
verdict = "completed"
```

整个任务停止执行。

#### 完整时序图

重点观察意图识别与三轮天气循环如何共享模型调用预算。

```mermaid
sequenceDiagram
    participant U as 用户
    participant A as Agent
    participant B as ModelBudget
    participant L as 模型调用层
    participant T as 工具系统
    participant S as 运行状态

    U->>A: 查询两城明天天气
    A->>B: 意图识别
    B->>L: 第1次模型请求
    L-->>B: 候选任务
    B-->>A: 结构化任务
    A->>U: 确认城市和日期
    U-->>A: 确认

    A->>B: 天气循环第1轮
    B->>L: 第2次模型请求
    L-->>B: 两个定位请求
    B-->>A: 工具请求
    A->>T: 执行两次定位
    T-->>A: 坐标、时区、目标日
    A->>S: 登记定位事实

    A->>B: 天气循环第2轮
    B->>L: 第3次模型请求
    L-->>B: 两个天气请求
    B-->>A: 工具请求
    A->>T: 执行两次天气查询
    T-->>A: 成都21℃、北京16℃
    A->>S: 登记温度事实

    A->>B: 天气循环第3轮
    B->>L: 第4次模型请求
    L-->>B: 候选答案
    B-->>A: 候选答案
    A->>S: 核对事实与温差
    S-->>A: completed
    A-->>U: 比较结果与建议
```

将整个过程整理成执行记录。

| 总模型请求序号 | 阶段 | 历史输入项数 | 实际工具执行 | 已获得温度 |
|---:|---|---:|---:|---|
| 1 | 意图识别 | 1 | 0 | 暂无 |
| 2 | 定位 | 1 | 2 | 暂无 |
| 3 | 查天气 | 5 | 2 | 成都 21℃、北京 16℃ |
| 4 | 最终回答 | 9 | 0 | 保持不变 |

整个任务使用了 **4 次模型请求、4 次模型发起的工具执行**。其中天气 Agent Loop 占用了 3 次模型请求。

### 8.4.8 如何生成有事实依据的穿衣建议？

用户要求的不只是温度比较，还希望得到穿衣建议。当前程序已经验证了下面这些事实。

```python
{
    "date": "2026-12-30",
    "unit": "C",
    "highs": {
        "成都": 21,
        "北京": 16
    },
    "delta": 5
}
```

如果直接让模型根据天气结果自由生成整段建议，我们还需要考虑如何验证生成内容。

例如，模型可能回答：

> 北京明天全天寒冷，而且会下雨。

但是，本例的工具只查询了日最高温度。降雨、最低温度和风速都没有查询。

因此，本章采用一条简单的教学规则，从已经确认的最高温度生成粗略穿衣建议。

| 当地日最高温度 | 教学建议 |
|---|---|
| ≥ 20℃ | 可考虑轻便外套 |
| < 20℃ | 可考虑较厚外套 |

实现如下。

```python
def clothing_advice(high):

    if high >= 20:

        return "可考虑轻便外套"

    return "可考虑较厚外套"
```

然后根据核验通过的结构化答案生成最终文本。

```python
def render_weather_answer(answer, cities):

    lines = [
        f"查询日期：{answer['date']}"
    ]

    highs = answer["highs"]

    for city in cities:

        high = highs[city]
        advice = clothing_advice(high)

        lines.append(
            f"{city}最高温度为{high}℃，{advice}。"
        )

    if len(cities) == 2:

        a, b = cities
        delta = answer["delta"]

        if delta > 0:

            lines.append(
                f"{a}比{b}高{abs(delta)}℃。"
            )

        elif delta < 0:

            lines.append(
                f"{a}比{b}低{abs(delta)}℃。"
            )

        else:

            lines.append(
                "两个城市的最高温度相同。"
            )

    lines.append(
        "以上穿衣建议仅依据日最高温度，"
        "实际还需结合早晚温差、降雨和风速。"
    )

    return "\n".join(lines)
```

📤 **预期最终回答**

> 查询日期：2026-12-30  
> 成都最高温度为21℃，可考虑轻便外套。  
> 北京最高温度为16℃，可考虑较厚外套。  
> 成都比北京高5℃。  
> 以上穿衣建议仅依据日最高温度，实际还需结合早晚温差、降雨和风速。

通过这种方式，最终展示的温度、温差和建议均具有明确来源，且无需增加一次模型调用。如果业务未来要求根据降雨、风力和最低温度给出更加细致的建议，就需要增加对应的工具数据和任务完成条件。

### 8.4.9 如果北京的天气查询失败，会发生什么？

我们只改变一个条件。

假设第三次模型请求之后，北京的天气服务正常返回了数据，但缺少目标日期的预报。

工具返回：

```python
{
    "ok": False,
    "error": "missing_target_date"
}
```

此时程序仍然保留成都的有效数据。

```python
state.highs = {
    "成都": 21
}
```

北京的失败结果会追加到上下文。

```python
{
    "type": "function_call_output",
    "call_id": "call_d",
    "output": (
        '{"ok": false, '
        '"error": "missing_target_date"}'
    )
}
```

程序剩余 2 次模型请求预算。

🧠 **先预测。** 此时还能否完成任务，取决于模型下一次做出什么决策，以及还需要多少次请求。

#### 情况一：模型请求补查北京

第四次模型请求中，模型根据失败反馈提出新的工具调用。

```python
{
    "call_id": "call_e",
    "name": "get_weather",
    "arguments": {
        "latitude": 39.90,
        "longitude": 116.41,
        "timezone": "Asia/Shanghai",
        "date": "2026-12-30"
    }
}
```

假设这次成功返回北京 16℃。

程序状态变为：

```python
state.highs = {
    "成都": 21,
    "北京": 16
}
```

预算变为：

```text
已使用：4
剩余：1
```

第五次模型请求生成最终答案。

核验通过后，任务完成。

| 请求序号 | 任务 | 工具执行次数 |
|---:|---|---:|
| 1 | 意图识别 | 0 |
| 2 | 两城定位 | 2 |
| 3 | 两城天气查询，北京失败 | 2 |
| 4 | 补查北京 | 1 |
| 5 | 生成正确答案 | 0 |

总共使用 5 次模型请求，执行 5 次工具调用。

#### 情况二：模型提前给出比较结果

假设模型在第四次请求时，直接返回：

```python
{
    "date": "2026-12-30",
    "unit": "C",
    "highs": {
        "成都": 21,
        "北京": 16
    },
    "delta": 5
}
```

它给出了一份格式正确、计算正确的候选答案。但是程序当前的事实仍然只有：

```python
state.highs = {
    "成都": 21
}
```

执行：

```python
evaluate_answer(state, reply.answer)
```

函数首先检查目标城市是否都有数据。

```python
missing = ["北京"]
```

因此得到：

```python
"missing_data"
```

最终答案不会通过核验。即使模型碰巧猜中了北京的真实温度，当前执行记录也不足以证明这个温度。

#### 情况三：北京补查成功，但预算变为 4 次

假设我们只修改：

```python
max_calls = 4
```

执行路径如下。

```text
第1次请求：识别任务
第2次请求：定位两城
第3次请求：查天气，北京失败
第4次请求：补查北京成功
```

此时两城事实均已保存。

```python
state.highs = {
    "成都": 21,
    "北京": 16
}
```

控制器准备再次调用模型。

```python
budget.remaining
# 0
```

`ModelBudget.ask()` 返回：

```python
Reply("limit", [])
```

控制器结束执行。

```python
{
    "reason": "limit",
    "answer": None,
    "model_attempts": 4
}
```

运行状态中仍然保存了经过验证的两城温度。用户界面可以展示这些事实，并说明本次执行尚未生成核验通过的最终答案。

| 对照项 | 上限 5 次 | 上限 4 次 |
|---|---:|---:|
| 识别任务 | 成功 | 成功 |
| 两城定位 | 成功 | 成功 |
| 北京补查 | 成功 | 成功 |
| 已确认两城温度 | 齐全 | 齐全 |
| 最终候选答案 | 已核验 | 未生成 |
| 停止原因 | `completed` | `limit` |

这组对照说明，**任务事实、候选答案和控制器停止原因是三个需要分别观察的对象。**

### 8.4.10 如何从执行记录定位问题？

假设用户运行了 Agent，结果没有完成任务。我们可以通过 `result["trace"]` 检查每次模型请求记录。

```python
for event in result["trace"]:

    print(
        "模型请求：",
        event["attempt"]
    )

    print(
        "执行阶段：",
        event["stage"]
    )

    print(
        "响应类型：",
        event.get("kind")
    )

    for action in event["actions"]:

        print(
            "工具名称：",
            action["call"]["name"]
        )

        print(
            "调用ID：",
            action["call"]["call_id"]
        )

        print(
            "工具参数：",
            action["call"]["arguments"]
        )

        print(
            "执行结果：",
            action["result"]
        )
```

最终再查看：

```python
print("停止原因：", result["reason"])
```

如果任务失败，先确定问题最早出现在哪个阶段。

| 观察到的现象 | 优先检查位置 |
|---|---|
| 模型提取了错误的城市 | 任务识别与确认 |
| 模型没有提出天气请求 | 模型指令与本轮输入 |
| 天气请求使用了错误日期 | 定位反馈及参数校验 |
| 工具返回超时 | HTTP 调用及异常转换 |
| 工具成功但模型仍重复请求 | 上下文中的工具反馈 |
| 模型回答正确但任务未通过 | 状态是否登记了有效事实 |
| 工具不断返回重复提示 | 成功动作记录、无进展计数 |
| 工具全部成功但未生成答案 | 剩余模型请求预算 |

🔍 例如，用户反馈程序不断尝试查询北京。

我们先在记录中找到北京第一次查询的调用 ID，再检查第一次工具执行的结果。

如果结果是 `missing_target_date`，后续尝试可能来自模型对失败的补查。

如果结果已经成功，就检查这一条成功结果是否进入了下一轮实际发送的上下文。如果反馈完整，再检查模型为何提出了重复动作，以及执行器有没有正确拦截。

这样，我们就能够沿程序真实发生的操作定位问题，而不用仅凭最终回答猜测。

### 8.4.11 验证组装后的 Simple Agent

使用固定数据和预设模型进行对照验证。

| 场景 | 模型请求次数 | 工具执行次数 | 预期停止原因 |
|---|---:|---:|---|
| 普通问答 | 2 | 0 | `completed` |
| 缺少城市 | 1 | 0 | `clarify` |
| 单城定位、查询、回答 | 4 | 2 | `completed` |
| 两城定位、查询、回答 | 4 | 4 | `completed` |
| 北京缺日后补查成功 | 5 | 5 | `completed` |
| 北京缺日后直接作答 | 4 | 4 | `missing_data` |
| 补查成功但预算上限为4 | 4 | 5 | `limit` |
| 意图识别连续两次超时 | 2 | 0 | `retry_exhausted` |

这些计数基于指定的执行路径，包含意图识别阶段的模型请求。

真实模型可以选择先完成成都查询，再完成北京查询，也可以同一轮提出多个工具请求。因此，真正的项目验收还需要核对工具参数、反馈配对、任务事实和停止条件。

经过本节，我们已经有了一个完整的执行结构。

```mermaid
flowchart LR
    A[用户问题] --> B[任务识别与确认]
    B --> C[模型自主决策]
    C --> D[工具执行]
    D --> E[反馈与事实更新]
    E --> C
    C -->|候选答案| F[程序核验]
    F -->|通过| G[结果展示]
```

只要接口保持兼容，预设模型可以切换为真实 LLM，固定天气工具也可以切换为真实 HTTP 服务。

接下来，我们就可以将这套程序接入真实模型和外部服务，通过实际执行记录验证整个任务。

## 8.5 如何运行真实 Agent 并分析执行记录？

### 8.5.1 先验证哪一部分？

现在我们希望把固定温度的 Agent 接入真实模型与天气服务。假设第一次运行出现了错误，有时很难判断是哪一个接口导致了问题。

我们可以从本地对照开始，每次只改变一个组件。

| 运行组合 | 模型 | 天气数据 | 核对目标 |
| --- | --- | --- | --- |
| 离线 | 预设模型 | 固定 HTTP 响应 | 循环、记录、计数和事实 |
| 模型接口验证 | 真实 SDK 经模拟网络 | 固定 HTTP 响应 | 实际请求格式和完整反馈 |
| 实时天气 | 预设模型 | 真实 HTTP 服务 | 地点、日期、服务响应及事实 |
| 真实联合 | 真实模型 | 真实 HTTP 服务 | 自主选择动作与真实事实的核验 |

先看预设模型如何根据反馈决定动作。它会从收到的历史中查找每个 `function_call_output`，然后使用定位反馈构造天气参数。为了让检验有意义，天气值也从这些结果中读取。

```python
import json

CITIES = ("成都", "北京")
DAY = "2026-12-30"

def call(key, name, **args):
    return dict(type="function_call", id="fc_" + key, call_id="call_" + key,
                name=name, arguments=json.dumps(args, ensure_ascii=False))


def output_text(value, kind="text"):
    text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
    return Reply(kind, [dict(type="message", id="msg_end", role="assistant",
                             status="completed", content=[dict(type="output_text",
                             text=text, annotations=[])])], answer=value)


def mock_intent(question):
    # 只支持固定课堂输入；复杂语义交给真实结构化模型。
    if "天气" not in question and "最高温" not in question:
        return dict(task="other", cities=[], date_text=None)
    if "不查" in question or "不要" in question or "不是" in question:
        return dict(task="unclear", cities=[], date_text=None)
    cities = sorted((c for c in CITIES if c in question), key=question.index)
    return dict(task="weather_query", cities=cities,
                date_text="明天" if "明天" in question else None)


class MockLLM:
    def __init__(self, fault="normal"):
        self.fault = fault

    def extract_intent(self, question):
        if self.fault == "intent_timeout":
            raise TimeoutError
        if self.fault == "invalid_intent":
            return output_text({"task":"weather_query","cities":"成都","date_text":"明天"}, "intent")
        return output_text(mock_intent(question), "intent")

    def chat(self, question):
        return output_text("离线示例：Transformer 是一种基于注意力机制的神经网络架构。"
                           if "Transformer" in question else "离线示例：普通问答分支已收到问题。")

    def generate(self, items, tools, task):
        if self.fault == "weather_timeout":
            raise TimeoutError
        feedback = {i["call_id"]: json.loads(i["output"]) for i in items
                    if i.get("type") == "function_call_output"}
        cities = task.cities
        if not feedback:
            if self.fault == "need_location":
                calls = [call("bad", "get_weather", latitude=30.67,
                              longitude=104.06, timezone="Asia/Shanghai", date=DAY)]
            else:
                calls = [call(f"loc{i}", "get_location", city=c)
                         for i, c in enumerate(cities)]
            return Reply("tool_calls", calls, calls)
        if self.fault == "need_location":
            return output_text({})
        locs = [feedback.get(f"call_loc{i}", {}) for i in range(len(cities))]
        if not all(r.get("ok") for r in locs):
            return output_text({})
        locs = [r["data"] for r in locs]

        def forecast(key, loc):
            return call(key, "get_weather", latitude=loc["latitude"],
                        longitude=loc["longitude"], timezone=loc["timezone"],
                        date=loc["target_date"])

        if "call_w0" not in feedback:
            if self.fault == "early" and len(cities) == 2:
                return Reply("tool_calls", [forecast("w0", locs[0])],
                             [forecast("w0", locs[0])])
            calls = [forecast(f"w{i}", loc) for i, loc in enumerate(locs)]
            return Reply("tool_calls", calls, calls)
        if self.fault == "duplicate":
            key = "dup" + str(len(feedback))
            calls = [forecast(key, locs[0])]
            return Reply("tool_calls", calls, calls)
        for i, loc in enumerate(locs):
            if (feedback.get(f"call_w{i}", {}).get("error")
                    in ("missing_target_date", "timeout")
                    and f"call_r{i}" not in feedback
                    and self.fault != "guess"):
                calls = [forecast(f"r{i}", loc)]
                return Reply("tool_calls", calls, calls)
        highs = {r["data"]["city"]: r["data"]["high"] for r in feedback.values()
                 if r["ok"] and "high" in r["data"]}
        if self.fault in ("early", "guess") and "北京" in cities:
            highs.setdefault("北京", 16)
        answer = dict(date=locs[0]["target_date"], unit="C", highs=highs)
        if len(cities) == 2 and all(c in highs for c in cities):
            answer["delta"] = round(highs[cities[0]] - highs[cities[1]], 2)
        if self.fault == "wrong_answer":
            answer["highs"] = {c: 99 for c in cities}
        return output_text(answer)
```

只把两城温度从 21℃、16℃ 改为 24℃、16℃，模型最后的候选温差也应该变为 8℃。如果仍然输出 5℃，这次对照便能发现某处仍在使用固定的旧答案。

这个预设模型只覆盖教学场景，使用约定的调用 ID 识别先前动作。在线模型会根据工具声明和完整反馈决定顺序。其 ID、动作顺序与文本格式可能变化。

要在固定时钟下运行预设模型，完整实现的构造器增加 `clock=None`，保存为 `self.clock = clock or (lambda: datetime.now(timezone.utc))`，并将 8.4.6 的 `started_at` 初始化改为 `self.clock()`。

```python
START = datetime.fromisoformat("2026-12-28T16:30:00+00:00")
fixed = START
agent = SimpleAgent(
    llm=MockLLM(),
    tools=build_mock_tools(),
    clock=lambda: fixed
)
result = agent.run("成都和北京明天最高温", lambda task: True)
assert result["answer"]["delta"] == 5
```

真实入口必须按用户输入确认任务，固定案例的 `lambda task: True` 表示该已知目标已确认。要验证真实 HTTP 适配器和故障，也可以使用本地模拟传输。下面展示实际固定响应函数。

```python
def fixture(missing=False, permanent=False, requests=None, temperatures=(21,16)):
    """模拟真实 HTTP 响应结构，且记录请求参数。"""
    failed = False
    def respond(request):
        nonlocal failed
        p = request.url.params
        if requests is not None:
            requests.append(dict(p))
        if request.url.path.endswith("/search"):
            city = p["name"]
            if city not in CITIES:
                return httpx.Response(200, json={"results": []})
            beijing = city == "北京"
            lat, lon = (39.90, 116.41) if beijing else (30.67, 104.06)
            return httpx.Response(200, json={"results": [dict(
                name=city, country_code="CN", admin1="北京市" if beijing else "四川",
                feature_code="PPLC" if beijing else "PPLA",
                latitude=lat, longitude=lon, timezone="Asia/Shanghai")]})
        beijing = float(p["latitude"]) == 39.90
        day = p["start_date"]
        if beijing and missing and (permanent or not failed):
            failed = True
            day = "2000-01-01"
        return httpx.Response(200, json={"timezone": "Asia/Shanghai",
            "daily": {"time": [day], "temperature_2m_max": [temperatures[int(beijing)]]},
            "daily_units": {"temperature_2m_max": "°C"}})
    return httpx.Client(transport=httpx.MockTransport(respond))
```

下面用同一套 HTTP 适配器复现已认可的固定样例。固定模型的 ID 与 8.4 纸面演算不同，实际日志 `call_loc0`、`call_loc1`、`call_w0`、`call_w1` 分别对应纸面演算的 a、b、c、d。真实模型的调用 ID 由服务返回。

```python
with fixture() as client:
    agent = SimpleAgent(
        llm=MockLLM(),
        tools=build_http_tools(client),
        clock=lambda: fixed
    )
    r = agent.run("成都和北京明天最高温", lambda task: True)
    assert r["reason"] == "completed"
    assert r["answer"]["delta"] == 5
```

将这个客户端交给 `build_http_tools(client)`。天气适配函数仍会发出请求并解析响应，请求由本地传输截获。固定数据路径和真实路径使用相同的参数验证。

### 8.5.2 如何核对实际 SDK 请求？

从 CH04 开始，我们已经多次使用模型 SDK 的模拟传输。这里将这种方法用于完整任务。

假设 SDK 发送了下面四个请求。对同一个问题，四个请求应当使用不同的配置或历史。

| 请求 | input 项数 | 其他请求字段 |
| --- | ---: | --- |
| 1 意图识别 | 1 | text.format 为 json_schema |
| 2 首次天气 | 1 | 两项工具声明与天气指令 |
| 3 第二轮天气 | 5 | 完整定位请求和定位反馈 |
| 4 最后答复 | 9 | 完整天气请求和天气反馈 |

这里的输入项数只针对固定样例，SDK 实际返回额外推理项时会增加。检查重点在于前一轮完整输出和逐项配对结果。

例如在第三次实际请求体中，应该能找到：

```python
feedback = {
    "type": "function_call_output",
    "call_id": "call_loc0",
    "output": (
        '{"ok":true,"data":{"city":"成都",'
        '"latitude":30.67,"longitude":104.06,'
        '"timezone":"Asia/Shanghai",'
        '"target_date":"2026-12-30"}}'
    )
}
```

收到这项反馈后，下一次天气请求使用目标日期 2026-12-30。

下面是验证请求的关键代码。`sent` 是模拟 HTTP 传输实际收到的请求体列表，`result["trace"]` 是控制器在每次请求前保存的快照。

```python
assert [len(x["input"]) for x in sent] == [1, 1, 5, 9]

assert [x["input"] for x in sent] == [
    event["input"] for event in result["trace"]
]

assert sent[0]["text"]["format"]["strict"] is True
assert json.loads(sent[2]["input"][3]["output"])["data"]["target_date"] == "2026-12-30"
assert json.loads(sent[3]["input"][5]["arguments"])["date"] == "2026-12-30"
```

本章真实 SDK 通过模拟 HTTP 传输已验证这些条件。它可以证明请求构造和解码过程按设计工作。预设响应仍由我们提供，因此不能通过这组结果判断真实模型的自主决策质量。

### 8.5.3 从固定天气切换到实时天气服务

接下来让预设模型保持相同的控制流程，只替换天气客户端。8.3 的工具系统内部使用 HTTP 客户端，因此装配只需要传入不同的客户端对象。

```python
with httpx.Client() as weather_client:

    agent = SimpleAgent(
        llm=MockLLM(),
        tools=build_http_tools(weather_client),
        max_calls=5
    )

    result = agent.run(
        "成都和北京明天最高温",
        confirm
    )
```

真实服务返回的地点与温度会变化。查询时应使用任务启动时刻计算当地明天。如果继续传固定时钟，固定教学日期可能已经超出服务可提供的范围。

✅ **本轮实测。** 在 2026-12-29 的本地环境运行实时天气模式，目标日期为 2026-12-30，服务返回成都 12.7℃、北京 2.0℃，程序计算温差为 10.7℃。两城各执行一次定位和一次天气请求，模型仍是预设响应，四次模型尝试均在本地完成。

这组数值是一次预报快照，后续请求可能变化。实时验收应核对天气服务实际返回的日期、单位和最高温，重新计算差值，而不能要求成都始终为 21℃。

### 8.5.4 如何验证真实模型与真实天气的联合任务？

完整项目允许同时选择真实模型客户端和真实天气客户端。真实模型需要具备 Responses、结构化输出以及 Function Calling 能力。创建客户端时，依然沿用共享预算和有限重试。

实联时应重点观察四处。

1. **已确认目标。** 意图响应是否准确保留城市、顺序和日期？
2. **工具请求。** 模型是否使用了已经确认的定位结果？传给工具的坐标和日期是否一致？
3. **执行反馈。** 外部服务真实返回了什么，下一轮模型是否看到每个调用的对应结果？
4. **结果核验。** 程序维护的事实与模型候选答案是否一致，最后是否真正结束？

如果真实模型先查完成都，再定位北京，仍然是合法路径。它可能需要比固定的三轮天气循环更多的模型请求。因此，在实际项目中，可以按业务成本与时延要求调整总预算。所有失败请求仍必须计入预算。

> [!NOTE]
> 本课程环境没有完整配置线上模型参数。本章已验证真实 SDK 与模拟传输、预设模型与真实天气服务，真实模型与真实天气联合路径有可执行入口，尚待实际凭据下验证。

### 8.5.5 如何从一次失败中找到最早的分歧？

我们选择北京缺日，然后让模型提前回答的场景。

假设第三次模型请求后工具返回：

```python
{
    "call_id": "call_w1",
    "result": {
        "ok": False,
        "error": "missing_target_date"
    }
}
```

读取这条记录，我们已经知道问题发生在天气工具返回阶段，当前任务需要的北京温度尚未获得。

下一次模型若回答“北京为 16℃”，最终候选中虽然出现了这个数值，但程序的事实表仍然不包含北京。

| 位置 | 正常路径 | 提前作答路径 |
| --- | --- | --- |
| 北京工具调用结果 | 目标日 16℃ | missing_target_date |
| 已确认最高温 | 成都21、北京16 | 成都21 |
| 第四次模型输出 | 正确候选答案 | 猜测了北京温度 |
| 完成检查 | completed | missing_data |

首次分歧在北京工具调用结果处。第四次模型回答错误是后续决策问题。修复时需要先区分接口是否缺数据、模型是否应补查、控制器是否仍允许补查。只改最终文本无法补齐证据。

如果模型重复请求已经成功的成都，记录可能显示 `duplicate`。继续看整批是否还有北京新事实。若整批没有任何新事实，两批连续无进展就停止。如果还有合法的北京查询，则应该把进展计数清零。

在两城天气均成功后，预设模型连续重复请求成都，使用新的调用 ID。此时工具系统返回 duplicate，模型仍收到对应反馈。整批没有新增事实，才增加无进展批次。

| 总模型请求序号 | 本批动作 | 温度事实 | 连续无进展批次 | 判断 |
| ---: | --- | --- | ---: | --- |
| 3 | 两城天气成功 | 成都21、北京16 | 0 | 继续 |
| 4 | 成都重复 | 不变 | 1 | 继续 |
| 5 | 成都再次重复 | 不变 | 2 | no_progress |

🔍 **从首次重复查找错误反馈。** 若同批北京仍然首次成功，则无进展计数重置。新 ID 不会让已成功动作重新具备执行条件。下方给出本例读取实际记录的方法，其中完整实现增加了 `event["stalls"] = stalls`。

```python
with fixture() as client:
    agent = SimpleAgent(
        llm=MockLLM("duplicate"),
        tools=build_http_tools(client),
        clock=lambda: fixed
    )
    r = agent.run("成都和北京明天最高温", lambda task: True)

for event in r["trace"][-2:]:
    for action in event["actions"]:
        print(action["call"]["call_id"],
              action["result"])
    print(event["facts"][2], event["stalls"])

assert r["reason"] == "no_progress"
```

### 8.5.6 怎样核对日志和实际执行？

真正的 Agent 可能发生许多条模型请求和工具动作。最终结果只告诉我们任务是否完成，而执行记录可以回答“怎么完成的”。

建议把一轮记录组织成下面的结构。

```python
{
    "attempt": 3,
    "stage": "weather",
    "kind": "tool_calls",
    "input": [...],
    "output": [...],
    "actions": [
        {
            "call": {
                "call_id": "call_w0",
                "name": "get_weather",
                "arguments": "..."
            },
            "result": {
                "ok": True,
                "data": {
                    "city": "成都",
                    "date": "2026-12-30",
                    "high": 21,
                    "unit": "C"
                }
            }
        }
    ],
    "facts": (...)
}
```

这里省略其余调用和结构细节。实际记录保留每项输入、模型原始输出、工具参数和结果。读取记录时，按照调用 ID 追溯来自哪一轮，使用了什么事实，再查看该事实是否进入状态和下一轮消息。

记录中可能包含用户原话，因此实际应用需要限制日志的访问范围。模型 API 密钥和 HTTP 鉴权信息由客户端配置，不需要写入执行记录。

## 8.6 如何完成 Simple Agent 的测试与独立交付？

### 8.6.1 把所有组件连接到项目入口

命令行程序会接收一个问题、配置模型与天气实现、创建 Agent 并调用入口。

```python
import argparse
import os
from contextlib import ExitStack

def display(result, trace=False):
    reason, answer, state = result["reason"], result["answer"], result["state"]
    if reason == "completed" and state is not None:
        print(render_weather_answer(answer, state.cities))
    elif reason == "completed":
        print(answer)
    else:
        print("任务未完成：", reason)
        if reason == "clarify":
            print("请确认国内目标城市（成都指四川省会、北京指中国首都）及明天的查询需求。")
        if state is not None:
            for city, value in state.highs.items():
                print("已确认", city, state.target_dates[city], f"{value}℃")
    print(f"模型尝试 {result['model_attempts']} 次，工具执行 {result['tool_executions']} 次")
    if trace:
        print(json.dumps({"reason":reason, "trace":result["trace"]},
                         ensure_ascii=False, indent=2))


def main(argv=None):
    parser = argparse.ArgumentParser(description="Simple Agent 天气助手")
    parser.add_argument("question", nargs="?", help="一个独立任务")
    parser.add_argument("--mode", choices=["offline","live-weather","live-model","live"],
                        default="offline")
    parser.add_argument("--max-calls", type=int, default=5)
    parser.add_argument("--yes", action="store_true", help="确认提取出的任务")
    parser.add_argument("--trace", action="store_true", help="打印请求与执行记录")
    args = parser.parse_args(argv)
    if args.max_calls < 1:
        parser.error("--max-calls 至少为 1")
    live_model = args.mode in ("live-model","live")
    live_weather = args.mode in ("live-weather","live")
    if live_model and not all(os.getenv(k) for k in ("OPENAI_API_KEY","OPENAI_MODEL")):
        parser.error("请配置 OPENAI_API_KEY 与 OPENAI_MODEL")
    print("数据模式：", args.mode)
    if live_weather:
        print("天气数据：Open-Meteo；定位数据：GeoNames")
    question = args.question or input("用户：")
    def confirm(task):
        print("待确认：", "、".join(task.cities), task.date_text,
              "（成都指四川省会，北京指中国首都）")
        if args.yes:
            return True
        try:
            return input("确认执行？[y/N] ").strip().lower() == "y"
        except EOFError:
            return False
    with ExitStack() as stack:
        if live_model:
            model_client = stack.enter_context(OpenAI(max_retries=0, timeout=30))
            llm = OpenAILLMClient(model_client, os.environ["OPENAI_MODEL"])
        else:
            llm = MockLLM()
        http = stack.enter_context(httpx.Client() if live_weather else fixture())
        agent = SimpleAgent(llm, build_http_tools(http), max_calls=args.max_calls,
                            clock=(lambda: datetime.now(timezone.utc)) if live_weather else (lambda: START))
        result = agent.run(question, confirm)
        display(result, args.trace)
    return 0 if result["reason"] == "completed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
```

这里的 `display` 根据停止状态展示结果。对于 `completed` 且为天气任务，调用前面实现的 `render_weather_answer`。如果任务未完成，显示具体原因和已确认的事实，并保留日期和单位。这样用户可以看到成都查询成功而北京缺失，避免将部分结果误解为完整比较。

项目入口负责选择实现，业务流程则位于 `SimpleAgent`。更改命令行的参数通常影响装配或预算，而不会改变核心循环。

### 8.6.2 为什么需要完整场景验收？

一条正常的两城查询跑通以后，仍需要核对前面各章总结的失败出口。

以下使用固定模型和数据验证，表中模型次数包括需求提取阶段，实际工具执行次数包括函数进入后失败的请求。

| 场景 | 主要核对对象 | 成功标准 |
| --- | --- | --- |
| 普通问答 | 模型请求体 | 普通回复、零天气工具 |
| 单城 | 任务事实 | 仅目标城、2次工具 |
| 两城 | 调用与结果配对 | 4次工具、温差5℃ |
| 工具依赖 | 执行器参数 | 未定位或错日不发起天气调用 |
| 缺少城市 | 入口 | clarify、零工具 |
| 只查成都就回答 | 完成检查 | missing_data |
| 北京查询失败 | 事实与反馈 | 成都保留、北京错误进入上下文 |
| 两城温差 | 数值与顺序 | 21−16=5℃ |
| 重复查询成功项 | 工具计数 | 重复动作被拦截 |
| 模型连续超时 | 共享预算 | 两次尝试后受控停止 |
| 达到执行上限 | 停止原因 | limit，保留已确认事实 |

提前回答、重复、超时和上限都是实际任务可能出现的分支。我们用预设模型故意制造这些分支，确保它们能被稳定复现。

### 8.6.3 独立实践：改变一个关键条件

假设我们改变成都的最高温度，设置为 24℃，北京仍为 16℃。

先预测结果。

| 改动条件 | 预期温差 | 是否应该修改控制流程 |
| --- | ---: | --- |
| 成都改为24℃ | 8℃ | 否 |
| 成都16℃，北京21℃ | −5℃ | 否 |
| 两城均为0℃ | 0℃ | 否 |
| 城市顺序改为北京、成都，原温度不变 | −5℃ | 否 |
| 改为单城成都 | 无温差字段 | 否 |

这里最值得观察的是 0℃。如果在程序中使用 `if not value` 判断天气缺失，那么有效的 0℃ 也会被拒绝。应检查数值类型、有限性及日期，而不是把零视为缺数据。

再考虑预算改变。

同样是北京首次查询失败，如果模型需要补查北京并生成最终候选，意图识别加天气循环总共 5 次请求。若最大次数改为 4，预期是数据齐全但最终答案尚未核验，返回 limit。

运行后查看最后的事实快照。如果只查到成都，那么失败发生在补查过程。如果两城数据都有但答案为空，再检查预算。

### 8.6.4 如何判断自己已经能够独立交付？

可以从一个全新的项目入口开始，尝试完成下面的任务。

- 输入普通问题，确认普通模型接口没有工具声明。
- 输入单城、双城和缺城问题，完成结构检查和用户确认。
- 将天气固定数据替换为真实服务，核对坐标、当地日期和返回温度。
- 让第二座城市第一次查询失败，确认补查时不重复查询已经成功的城市。
- 将上限降低一次，找出系统最后为何结束。
- 从两次连续独立任务的记录核对状态是否重新创建，并解释每个模型请求究竟看到了什么。

本章最终项目已将前七章的机制连接成一条完整的执行路径。它用模型识别任务与选择动作，通过工具获取外部证据，再通过程序约束执行边界及核验答案。

在后续的 Agent 系统设计中，我们可能增加更多工具、长期记忆、复杂计划、权限和持久化能力。这里的核心组件及数据流已经能够支持我们理解这些机制应接入的位置，以及它们会如何影响一次完整的任务执行。
