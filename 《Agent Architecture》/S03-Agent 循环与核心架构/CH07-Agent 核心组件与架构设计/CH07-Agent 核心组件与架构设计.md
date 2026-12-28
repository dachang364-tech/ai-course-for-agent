---
title: "Agent 核心组件与架构设计"
chapter: "CH07"
stage: "S03"
importance: "核心"
mastery: "应用"
mastery_goal: "把可运行的循环拆成可替换的组件，在保留控制流程的情况下接入真实工具，解释更换模型或工具会影响哪些接口。"
created_at: "2026-12-28T23:29:09+08:00"
updated_at: "2026-12-28T23:39:46+08:00"
research_refs:
  R009: 1
  R010: 1
---
# CH07 Agent 核心组件与架构设计

> 🎯 **学习目标**　把可运行的循环拆成可替换的组件，在保留控制流程的情况下接入真实工具，解释更换模型或工具会影响哪些接口。

假设昨天运行成功的两城天气助手，今天换了一家天气服务。新服务只返回一天的预报。你改了天气查询函数，屏幕上再次出现了“成都比北京高 5℃”。

怎么证明程序真的调用了新服务？如果旧函数恰好也返回这两个温度，光看最后这句话就无法判断。本章会沿着一条请求，追到真正被调用的函数，再追到程序接受答案的那一步。

## 7.1 为什么需要将 Agent Loop 拆分成多个组件？

### 7.1.1 从一条看起来正确的结果开始

先回忆 CH06 的一次成功执行。用户指定成都和北京。模型先提出两次定位请求，下一轮提出两次天气查询，最后给出答案。对于固定日期的两个样例，程序可以把温度保存成 `{"成都": 21, "北京": 16}`。

现在做一次很小的改动。我们准备了一份新的工具注册表，仍然用 `get_weather` 这个名字。注册表是一个字典，键是工具名，值里既有向模型展示的声明，也有实际执行的 Python 函数。

```python
old = {"get_weather": {"fn": lambda: 21}}
new = {"get_weather": {"fn": lambda: 24}}

def execute(name):
    return old[name]["fn"]()

def dispatch(name, registry):
    if name not in registry:
        raise LookupError(name)
    return execute(name)

print(dispatch("get_weather", new))  # 21
```

调用方明明传入了 `new`。为什么仍然得到 21？

把两次字典查询并排放在一起，就能看到请求从哪里走偏了。

| 执行位置 | 读取的表 | 做出的决定 |
|---|---|---|
| `dispatch` | `new` | 新表里有这个名字，允许执行 |
| `execute` | `old` | 从旧表取出函数，得到 21 |

这里的 `registry` 只影响了第一步。第二步又从全局变量里取了一次实现。如果两个函数都返回 21，这个错误还会藏得更深。

修复时可以把已经查到的条目直接交给执行器。

```python
def execute(entry):
    return entry["fn"]()

def dispatch(name, registry):
    return execute(registry[name])

assert dispatch("get_weather", new) == 24
assert dispatch("get_weather", old) == 21
```

这次替换只需要调用方决定用哪张表。执行器拿到的就是刚才选定的条目。**决定使用哪个实现的地方越明确，验证替换是否生效就越容易。**

### 7.1.2 沿着一次调用划分职责

同样的方法也可以用来检查日期。CH06 用固定的 `DAY` 检查天气结果和最终答案。如果两个地方分别改成读取当前时间，第一次查询发生在午夜前，第二次核验发生在午夜后，连“明天”都可能指向两个日期。

我们可以在任务开始时读一次时钟。等定位成功，按每座城市的时区计算目标日，把它保存下来。随后查询和核验都读取这个值。

这两个例子暴露了两种依赖。第一种是某个函数悄悄依赖了外部的工具实现。第二种是多个地方各自决定同一个任务事实。前者让我们难以替换实现，后者会让同一个任务出现相互矛盾的判断。

下面这张图按职责画出五个组件。读箭头时，先看控制器需要什么，再看由谁提供。图中表示调用关系，组件可以全部运行在同一个 Python 进程里。

```mermaid
flowchart TD
    A[控制器] -->|构建输入与追加反馈| C[上下文管理]
    A -->|提交输入与声明| M[模型调用层]
    A -->|查找并执行函数| T[工具系统]
    A -->|登记事实与核对答案| S[运行状态]
    M -->|按配置选择| P[预设模型或 SDK]
    T -->|按注册条目调用| W[固定函数或 HTTP 服务]
    classDef normal fill:#EAF2FF,stroke:#4776AA,color:#17385C
    classDef external fill:#F1F5F9,stroke:#64748B,color:#334155
    class A,C,M,T,S normal
    class P,W external
```

例如，模型说“查询北京”。模型调用层负责提取这个请求。工具系统查找函数并校验参数。成功后，程序把结果交给运行状态和上下文管理组件。控制器只需要知道如何发起这些操作，以及每种结果能否继续执行。

组件之间约定的输入、输出和行为叫作**接口**。这里可以先用普通 Python 方法来表达接口。若调用方还需要知道供应商在 JSON 的第几层放了温度，它就依赖了供应商的具体格式。供应商改字段名，调用方也要跟着改。这就是一种耦合。

### 7.1.3 先把重构和功能变化分开

如果同时修改工具、日期规则和模型，程序从 5℃ 变成 8℃ 时，很难知道是哪一步造成的。

先做一次等价对照。沿用 CH06 的固定目标日 2026-12-29，给新实现一个能推得相同目标日的启动时刻。用相同的城市和动作顺序，在旧实现中只传坐标，在新实现中再带上日期和时区。两边都应返回成都 21℃、北京 16℃。

| 核对位置 | 应保持一致 | 允许变化 |
|---|---|---|
| 模型请求 | 定位、查天气、回答的顺序 | 组织输入的 Python 对象 |
| 工具调用 | 调用 ID 与反馈对应、地点一致 | 新声明中增加日期和时区 |
| 任务结束 | 相同目标日、温度、温差和停止原因 | 运行状态的存储结构 |

再把任务启动时刻往后移一天。此时目标日也应跟着改变。如果程序仍然使用旧的固定日期，就能定位到日期计算或传递过程。

从下一节开始，除特别说明外，固定时刻统一使用 **2026-12-28 16:30 UTC**。成都和北京此时已经是 29 日凌晨，目标日为 30 日。固定温度仅用于复算。

## 7.2 如何设计 Agent 的运行状态与上下文管理？

### 7.2.1 同一条结果为什么要保存到三个地方？

北京查询结束后，程序可能需要回答三个问题。

- 如果现在收到最终答案，是否已经有依据核对北京的温度？
- 下一次模型请求中，有没有带上北京工具调用的结果？
- 如果模型最后答错了，能否还原当时发送的内容？

第一个问题要查已确认事实，第二个要查下一轮输入，第三个要查当时的记录。这三种用途决定了数据更新的规则。

| 数据 | 什么时候写入 | 北京查询失败时留下什么 |
|---|---|---|
| 运行状态 `state` | 确认地点、日期或温度时 | 地点和日期仍在，温度缺失 |
| 模型上下文 `context` | 一批调用得到对应结果后 | 这次调用及失败原因 |
| 执行记录 `trace` | 请求前记输入，返回后补动作和结果 | 轮次、参数、错误和当时的事实 |

如果把天气查询失败统一处理成“什么也不写”，状态中的温度确实没有被污染，但模型也失去了补查的依据。

### 7.2.2 先定义什么样的事实可以入账

这里的任务限定为比较两座不同城市当天所说的“明天”。程序会从已经确认的城市集合中接收目标，预报工具在返回成功前负责验证数据类型和单位。我们先实现保存这些结果的对象。

```python
from datetime import datetime, timezone
from copy import deepcopy
```

```python
class WeatherState:
    def __init__(self, cities, started_at=None):
        self.cities = tuple(cities)
        self.started_at = started_at or datetime.now(timezone.utc)
        if self.started_at.utcoffset() is None:
            raise ValueError("需要带时区的任务启动时刻")
        self.locations, self.target_dates, self.highs = {}, {}, {}
        self.seen = set()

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

    def evaluate(self, answer):
        if any(c not in self.highs for c in self.cities):
            return "missing_data"
        a, b = self.cities
        if self.target_dates[a] != self.target_dates[b]:
            return "different_dates"
        expected = dict(date=self.target_dates[a], unit="C", highs=self.highs,
                        delta=round(self.highs[a] - self.highs[b], 2))
        # Python 中 True == 1，禁止布尔值冒充温度或差值。
        if (answer == expected and type(answer["delta"]) in (int, float)
                and all(type(t) in (int, float) for t in answer["highs"].values())):
            return "completed"
        return "wrong_answer"
```

定位和天气分别写入不同的字段。第一次拿到成都位置，只会增加 `locations` 和 `target_dates`。天气结果的日期与该城目标日一致，并且单位为 C，才会进入 `highs`。

这里的 `seen` 用于防止同一任务重复执行已经成功的动作。把“工具名和城市”作为键有个前提，每个城市只查一个固定目标日和一种指标。如果需求改为比较未来三天，这个键会把同一城市第二天的合法查询也挡住。此时要把日期和必要的指标加入键中，温度表也要改为按城市和日期查找。

`evaluate` 先检查事实齐不齐，再核对答案。这个顺序很重要。如果缺少北京，程序连正确的差值都还算不出来，应该返回 `missing_data`。如果两城都有数据，模型把差值写反了，才是 `wrong_answer`。

当前答案只提供一个 `date` 字段，适合本章两城。换成跨时区且目标日不同的任务，本例会返回 `different_dates`。要支持这种比较，需要让每个城市分别携带日期。

### 7.2.3 模型下一次能看到什么？

我们使用手动维护历史的方式。用户消息作为第一项。每轮结束时先追加完整模型输出，再追加所有对应反馈。固定指令和工具声明由模型层另外传入，因此不算入本例的历史项数。

```python
class ContextManager:
    def __init__(self, question):
        self.items = [{"role": "user", "content": question}]

    def build(self):
        return deepcopy(self.items)

    def append_turn(self, output, results):
        self.items.extend(deepcopy(output + results))
```

为什么 `build()` 不直接返回 `self.items`？假设调用方拿到列表后，为了调试临时删掉最后一条。若两者引用同一个对象，后续请求就会真的丢失一条消息。使用深拷贝还能避免嵌套字典被改写。这里的历史很短，可以用额外的复制成本换取更容易检查的快照。

现在做一次最小的反馈实验。只取北京这一次调用，省略已经成功的成都部分。

```python
import json

ctx = ContextManager("查询北京明天的最高温度")
request = {
    "type": "function_call", "call_id": "call_d",
    "name": "get_weather",
    "arguments": json.dumps({
        "latitude": 39.90, "longitude": 116.41,
        "timezone": "Asia/Shanghai", "date": "2026-12-30"
    })
}
result = {"ok": False, "error": "missing_target_date"}
feedback = {
    "type": "function_call_output", "call_id": "call_d",
    "output": json.dumps(result)
}

before = ctx.build()
ctx.append_turn([request], [feedback])
after = ctx.build()
assert len(before) == 1 and len(after) == 3
assert after[1]["call_id"] == after[2]["call_id"]
```

`before` 仍然只有用户问题。`after` 的第三项告诉模型调用 `call_d` 没有找到目标日。只读第三项看不出原请求查了哪天，必须通过相同的 ID 回到第二项。

### 7.2.4 如何区分反馈丢失和事实丢失？

假设两次工具查询都已成功。第一次故障发生在本轮结果准备追加之前，第二次发生在事实写入后。我们分别只改动一处数据，比较两种故障。

| 人为改动 | 下一次请求前 | 候选答案到来时 |
|---|---|---|
| 删除北京的工具反馈 | 请求有 ID，结果缺 ID，配对检查应阻止发送 | 不应继续到这一步 |
| 只从 `highs` 删除北京 | 调用与结果完整，可发送 | 证据缺失，无法确认比较完成 |

把下面两行放在一批调用都执行完、结果还没追加到上下文的位置，`event` 表示本轮记录。

```python
check_pairs(response.calls, results)
event["facts"] = state.facts()
```

第一行只检查此时的配对。如果结果在检查后才被删掉，例如上下文裁剪误删一项，先前的检查不会发现。此时要对照本轮完整输出、结果与下一轮实际发送的请求。第二行给这一轮留下事实快照，后续再改状态也不影响它。7.5 的简化循环展示第一行，完整实现同时保留快照。

前一种故障要查组装反馈的位置，后一种要查状态更新。诊断时先找第一次不一致的地方。在发请求前保存输入快照，工具返回后再保存结果及更新后的事实。否则，如果每一轮都引用最后那份 `highs`，回看第一轮时就会误以为还没查天气就拿到了两座城市的温度。

> [!TIP]
> 调试时可以针对某个 `call_id` 依次查找模型请求、工具返回和下一轮输入。检查任务完成条件时，还要看对应城市的有效事实。模型收到过某个数字，并不能证明这个数字适用于目标日期。

## 7.3 如何设计可替换的模型调用层？

### 7.3.1 控制器需要从模型拿到什么？

假设模型一次返回了两条天气请求。为了执行它们，程序只要知道函数名、参数和调用 ID。为了继续下一轮，程序还要保留本轮完整的输出项。

这两个用途可以由一个返回对象同时支持。

```python
from dataclasses import dataclass, field
```

```python
@dataclass
class Reply:
    kind: str
    output: list
    calls: list = field(default_factory=list)
    answer: object = None
```

例如，收到工具调用时，`kind` 是 `"tool_calls"`，执行器遍历 `calls`，上下文管理组件使用 `output`。收到最终文本时，模型层尝试将文本解析成约定的 JSON 对象，放入 `answer`。解析成功只表示可以继续核对。

| 模型层观察到的结果 | 给控制器的信号 | 控制器接下来做什么 |
|---|---|---|
| 工具调用，可同时带说明文字 | `tool_calls` | 校验并执行请求 |
| 纯文本且符合 JSON 语法 | `text` | 把候选答案交给状态组件 |
| 纯文本无法解析 | `bad_answer` | 结束本次尝试并报告格式错误 |
| 拒绝、未完整生成、空输出 | `refusal`、`not_completed`、`empty` | 分别记录原因，避免误判完成 |
| 请求超时 | `TimeoutError` | 由控制器核对剩余预算 |

这里的 JSON 要求来自两城比较任务。普通聊天的文本直接交给用户就可以，不必强行解析。

### 7.3.2 让预设模型真的依赖上轮反馈

最简单的预设模型可以提前排好三份返回值。它能验证循环执行了三次，却无法检验第二次请求有没有拿到日期。即使删掉定位结果，队列仍然会交出正确的天气参数。

我们改用另一种办法。预设模型从它实际收到的输入中提取反馈，再用反馈中的值组装下一次请求。下面保留完整的三轮路径和北京补查分支。

```python
CITIES = ("成都", "北京")

def call(key, name, **args):
    return dict(type="function_call", name=name, call_id="call_" + key,
                arguments=json.dumps(args, ensure_ascii=False))


def text_reply(answer):
    content = [dict(type="output_text", text=json.dumps(answer, ensure_ascii=False),
                    annotations=[])]
    return Reply("text", [dict(type="message", status="completed", id="msg_end",
                               role="assistant", content=content)], answer=answer)


class MockLLMClient:
    def __init__(self, early=False):
        self.early = early

    def generate(self, items, tools):
        feedback = {x["call_id"]: json.loads(x["output"]) for x in items
                    if x.get("type") == "function_call_output"}
        if not feedback:
            calls = [call(k, "get_location", city=c) for k, c in zip("ab", CITIES)]
            return Reply("tool_calls", calls, calls)
        if any(not feedback.get("call_" + k, {}).get("ok") for k in "ab"):
            return Reply("need_location", [])
        locs = [feedback["call_" + k]["data"] for k in "ab"]

        def forecast(key, loc):
            return call(key, "get_weather", latitude=loc["latitude"],
                        longitude=loc["longitude"], timezone=loc["timezone"],
                        date=loc["target_date"])

        if "call_c" not in feedback:
            calls = [forecast(k, loc) for k, loc in zip("cd", locs)]
            return Reply("tool_calls", calls, calls)
        if (feedback.get("call_d", {}).get("error") == "missing_target_date"
                and "call_e" not in feedback and not self.early):
            calls = [forecast("e", locs[1])]
            return Reply("tool_calls", calls, calls)
        highs = {r["data"]["city"]: r["data"]["high"] for r in feedback.values()
                 if r["ok"] and "high" in r["data"]}
        if self.early:
            highs.setdefault("北京", 16)  # 故意猜一个看似正确的值
        if len(highs) != 2:
            return text_reply({"missing": True})
        return text_reply(dict(date=locs[0]["target_date"], unit="C", highs=highs,
                               delta=round(highs["成都"] - highs["北京"], 2)))
```

第一轮没有反馈，返回 `call_a` 与 `call_b`。第二轮只有两条定位反馈，`forecast` 要从中读出目标日。第三轮若北京缺日，就用原来的北京位置新建 `call_e`。已有 `call_e` 时不再重复补查。

🧪 **只改变一个条件。** 把成都定位反馈的 `target_date` 从 30 日换成 31 日，保持程序中的目标日期仍为 30 日。预设模型会请求 31 日，执行器应当拒绝。这能同时检查模型有没有读反馈，以及程序有没有独立保存判断依据。

`early=True` 是一个故障开关。模型会在缺少北京时凑上 16℃，方便我们检验程序能否拒绝看似正确的答案。这个模拟器只认识约定的两座城市、调用顺序和 ID，适合做可重复的对照。

### 7.3.3 用相同接口接入原生 SDK

调用真实模型时，用户问题、输出历史和工具声明仍由调用方提供。我们还需要告诉模型如何使用定位反馈，以及最终答案应包含哪些字段。

下面复用 CH05 的 `parse_response`。它先检查响应状态和拒绝，再提取函数调用。如果没有调用，就读取普通文本或标记空输出。

```python
from openai import APITimeoutError, APIError

INSTRUCTIONS = (
    "先分别调用 get_location 获取两城坐标、时区和 target_date，再用 get_weather "
    "查两城最高温。缺日时最多补查一次。不要猜测。最后只返回 JSON，键为 date、"
    "unit（值为 C）、highs（以中文城市名为键的数值对象）、delta（首城减次城，"
    "四舍五入到两位小数）。"
)


class OpenAILLMClient:
    def __init__(self, client, model):
        self.client, self.model = client, model

    def generate(self, items, tools):
        try:
            response = self.client.responses.create(
                model=self.model, instructions=INSTRUCTIONS,
                input=items, tools=tools, store=False)
        except APITimeoutError as exc:
            raise TimeoutError from exc
        except APIError:
            return Reply("api_error", [])
        parsed = parse_response(response)
        output = [item.model_dump(exclude_unset=True) for item in response.output]
        if parsed["kind"] == "text":
            try:
                answer = json.loads(parsed["text"])
            except ValueError:
                return Reply("bad_answer", output)
            return Reply("text", output, answer=answer)
        return Reply(parsed["kind"], output, parsed.get("tool_calls", []))
```

注意 `response.output` 和 `parsed` 的区别。前者保留原始输出项，后者用于分支判断。例如一轮返回了需要继续传递的推理项和两条工具请求，执行器只处理两个函数调用，上下文却要保留相应的完整输出项。手动维护历史时，需遵循目标模型对输出项回传的要求，可对照 [OpenAI 函数调用指南](https://developers.openai.com/api/docs/guides/function-calling)。

这里使用 CH05 的 Responses 接口。创建客户端时将 SDK 自动重试设为零，避免程序只统计到一次 `generate`，底层却已经尝试多次。工具超时表示一次查询没有成功，模型超时则意味着本轮没有拿到可执行的动作。两种错误发生的位置不同。

```python
from openai import OpenAI

# 使用本地配置的凭据，model_name 由创建者指定。
model_client = OpenAI(max_retries=0, timeout=30)
llm = OpenAILLMClient(model_client, model_name)
```

上面的 `model_client` 是模型 SDK 客户端，任务完成后应关闭。下一节的 `httpx.Client` 负责天气请求。即使示例把二者都简写成 `client`，它们也不能互换。

### 7.3.4 怎样判断更换模型会影响哪些代码？

先在同一接口下把预设模型换成 SDK，再考虑更换供应商。这两种替换的工作量可能差得很大。

假设新供应商把工具调用请求放在另一种消息结构里。只要它仍然能表达同一批动作，模型适配器就可以把新格式转换成控制器需要的 `calls`。反方向也要处理，新供应商接收的历史、工具声明和工具反馈都要转换成它支持的形式。

如果控制器依赖原生 SDK 对象的属性，例如直接访问某个供应商独有的嵌套字段，替换时就需要连控制器一起改。把这些访问留在适配器里，可以缩小改动范围。

本章在**新任务开始时**切换模型实现。不要假定正在执行的任务可以把上一家供应商的原生输出直接传给另一家。若新模型没有函数调用能力，就需要重新设计交互方式，单纯重命名字段不足以解决问题。

## 7.4 如何设计工具系统并接入真实 HTTP 服务？

### 7.4.1 从一句“明天”推导工具参数

用户只给了城市名和相对日期。天气服务需要知道地点和哪一天。模型可以提出查询请求，却不能凭空确定用户所在任务的启动时刻。

先看一个城市的数据从哪里来。这里选用 [Open-Meteo 地理编码](https://open-meteo.com/en/docs/geocoding-api) 和[日预报接口](https://open-meteo.com/en/docs)。样例明确指定四川省会成都和中国首都北京。

```mermaid
flowchart TD
    A([启动任务]) -->|冻结一次| B[带时区的启动时刻]
    A -->|城市名| C[请求地理编码]
    C --> D{地点唯一且可用？}
    D -->|否| E([报告缺失或请求澄清])
    D -->|是| F[经纬度与时区]
    F -->|时区| G[换算当地日期并加一天]
    B --> G
    G -->|目标日期| H[构造定位反馈]
    F -->|坐标与时区| H
    H -->|下一轮请求| I[校验参数并请求日预报]
    I --> J{目标日与温度有效？}
    J -->|是| K([返回摄氏最高温])
    J -->|否| L([返回工具错误])
    classDef check fill:#FFF2D5,stroke:#B57819,color:#694007
    classDef ok fill:#DBF5EB,stroke:#238064,color:#124D40
    classDef err fill:#FDE8E8,stroke:#B94444,color:#7F2020
    class D,J check
    class K ok
    class E,L err
```

这条路径用了三个函数。`get_location` 负责定位，`get_current_time` 负责将同一个启动时刻换算到给定时区，`get_weather` 负责查询预报。我们只向模型公开定位和天气两个工具，时钟由程序在定位成功后调用。这样模型不会在还没有时区时先猜一个当地日期。

如果将时间也公开为独立工具，就要告诉模型何时请求、怎样使用反馈，并且为这次调用分配 ID、检查结果、计算预算。遇到用户直接问当地时间时，独立公开这个能力就有意义。

### 7.4.2 确认城市，再计算目标日期

查询“成都”时，地理编码服务可能返回多条名字相同的结果。实际查询中，除了四川省会，候选还包括其他同名地点。仅凭名称完全匹配，甚至再加上省份，也可能无法选出唯一结果。

本例把已确认的地区和地点类型作为筛选条件。对其他城市没有这种先验信息时，先核对用户提供的行政区。若仍有多个候选，返回 `ambiguous_city` 让用户补充。不要把第一条搜索结果直接写成任务事实。

地点确定后，按时区转换任务启动时刻。

```python
from datetime import timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
```

```python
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

```python
started_at = datetime.fromisoformat("2026-12-28T16:30:00+00:00")
local = get_current_time(started_at, "Asia/Shanghai")
day = (local.date() + timedelta(days=1)).isoformat()
assert day == "2026-12-30"
```

| 用于计算的时区 | 同一时刻的当地时间 | 当地明天 |
|---|---|---|
| UTC | 12 月 28 日 16:30 | 12 月 29 日 |
| Asia/Shanghai | 12 月 29 日 00:30 | 12 月 30 日 |
| America/Los_Angeles | 12 月 28 日 08:30 | 12 月 29 日 |

如果先在 UTC 下取出日期，再加一天，就会把成都和北京的目标日都算早一天。另一种容易忽略的情况是重试跨过了午夜。任务开始时先冻结同一个时刻，补查时仍用原来的目标日，就不会把两天的预报混在一起。

### 7.4.3 响应成功后，怎样确认拿到的是目标日最高温？

现在假设目标日是 30 日。天气服务可以返回多天，也可以只返回指定的一天。

| 服务返回的日期 | 同顺序的最高温度 | 应读取的位置 |
|---|---|---|
| 29 日、30 日 | 19℃、21℃ | 下标 1 |
| 30 日 | 21℃ | 下标 0 |
| 29 日 | 19℃ | 无匹配项 |
| 30 日、30 日 | 21℃、22℃ | 匹配不唯一 |

只取第二项会让单日响应越界。只取第一项又会把第一组的 19℃ 当成明天的温度。可靠的关联条件是目标日期。找到日期对应的位置后，还得确认这个位置的数值可以用于比较。

```python
import math

class ToolError(Exception):
    pass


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

特别注意 `0`、`None` 和 `True`。0℃ 是有效温度，`None` 表示没有值。Python 中布尔值可以参与整数运算，因此这里显式检查类型。摄氏和华氏也不能混合计算。本例在单位不符时给出错误，另一种做法是在清楚原始单位的前提下统一换算。

### 7.4.4 将 HTTP 细节留在工具内部

下面的客户端只负责与外部服务交互。`locate` 交出位置，`weather` 交出通过校验的摄氏温度。统一的工具结果由执行器补上城市、日期和单位。若更换供应商，先从这两个方法检查哪些部分需要更改。

```python
import httpx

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

    def weather(self, latitude, longitude, timezone, date):
        data = self.read("https://api.open-meteo.com/v1/forecast",
                         latitude=latitude, longitude=longitude, timezone=timezone,
                         start_date=date, end_date=date, temperature_unit="celsius",
                         daily="temperature_2m_max")
        if data["timezone"] != timezone:
            raise ToolError("wrong_timezone")
        return extract_high(data, date)
```

`start_date` 和 `end_date` 使用相同的日期，明确请求单日预报。即便只要求一天，解析时仍要核对返回日期。服务能够接收请求，只证明请求经过了这一层处理。

这里用同一客户端访问两个服务，调用者负责在任务结束后关闭客户端。遇到网络超时、HTTP 错误或数据格式问题，执行器会把异常转换为 CH05 使用的错误结构。

### 7.4.5 让工具声明和实际执行共用一张表

CH05 的 `register` 会保存工具声明、Python 函数、参数验证器和业务校验函数。`parse_args` 根据这份条目解析参数。我们继续使用它们，把实际执行函数也从同一个条目中取出。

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
        if key in state.seen:
            return failure("duplicate")
        try:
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
```

把 `get_weather` 的一次请求代入执行器，就能看出每一步可以阻止什么错误。

| 已知条件或输入 | 应采取的动作 | 会请求天气服务吗 |
|---|---|---|
| 还没有定位北京 | 返回 `need_location` | 否 |
| 坐标正确，日期为 29 日，目标为 30 日 | 返回 `wrong_date` | 否 |
| 参数有效，服务没有返回目标日 | 返回 `missing_target_date` | 会 |
| 同一次任务已成功查询该城 | 返回 `duplicate` | 否 |
| 目标日、温度、单位均有效 | 返回成功结果，交给状态组件登记 | 会 |

`invocations` 只是课堂用的调用计数记录。它在真正进入函数之前追加，所以参数被拦截时不会增加。复用工具系统时，这个列表会累计，检查单次任务应取本次新增的部分。正式业务还需要按任务隔离诊断数据。

### 7.4.6 把实现绑定到工具名

现在只剩下最后一步，告诉工具系统应该执行哪组函数。

```python
def build_mock_tools():
    def weather(latitude, longitude, timezone, date):
        return {(30.67, 104.06): 21, (39.90, 116.41): 16}[latitude, longitude]
    return ToolSystem(get_location, weather)


def build_http_tools(client):
    source = HTTPWeather(client)
    return ToolSystem(source.locate, source.weather)
```

固定实现复用 CH05 的 `get_location`，只认识两组教学坐标。它为受控测试提供固定温度，没有查询真实天气。HTTP 实现则根据实际参数请求外部服务。

```python
with httpx.Client() as client:
    tools = build_http_tools(client)
    # 在客户端仍打开时创建 Agent 并完成本次任务。
```

两组函数在内部都交出位置或温度值，`ToolSystem.execute` 负责构造控制器最终看到的结果。也可以把城市和日期的组装放进具体天气函数，直接返回完整数据字典。采用后一种方式时，应相应调整注册时的包装函数，避免执行器把字典当成温度。下一节用简化的固定天气函数说明外部可见的字段。

### 7.4.7 如何用两城任务核对组件是否装配正确？

下一节先用简写说明依赖关系，再展开控制器。为了能把其中的片段连起来运行，先约定以下三处接口。

| 下一节的示意 | 本章两城实现的实际用法 |
|---|---|
| 7.5.3 用两个单城问题说明独立任务 | 完整控制器在循环前拦截单城并返回 `clarify`。7.5.4 的简化循环省略这一步，不能用它复现澄清。验证隔离时连续执行两次双城任务 |
| 7.5.5 固定日期 | 注入固定时钟，避免运行当天的日期改变答案 |
| 7.5.7 用 `build_http_tools()` 表示切换工具 | 实际工厂需要客户端，调用 `build_http_tools(client)`。在客户端关闭前完成整个任务 |

还要分清天气函数和执行器这两层的返回值。7.5.7 中的城市、日期、温度、单位字典展示了完整天气数据。按本节的注册方式，底层天气函数只返回数值，不能把完整字典直接传给 `finite`。

| 数据经过的位置 | 成功时的值 |
|---|---|
| 注册的天气函数 | `21` |
| 执行器组装的 `data` | `{"city": "成都", "date": "2026-12-30", "high": 21, "unit": "C"}` |
| 控制器收到的执行结果 | `{"ok": True, "data": data}` |

下面把装配过程写成两个函数。先定义这两个函数，等 7.5.3 的构造器和 7.5.4 的 `run` 合并到同一个 `Agent` 类之后再调用。如果还想复现单城澄清，先在 `run` 内创建 `state` 和 `trace` 后、首次模型请求前加入以下判断。

```python
if len(state.cities) != 2 or len(set(state.cities)) != 2:
    return {"reason": "clarify", "answer": None, "state": state, "trace": trace}
```

本章沿用的 CH05 定义可以按下表一次准备好。不要把 5.5.10 仅用于说明签名的函数当作定位实现。

| 用途 | 复用的定义 |
|---|---|
| 注册与参数 | 5.1.2 的 `register` 与 `Draft202012Validator`，5.2.3 的 `check_city`、`parse_args` 和 `json` |
| 错误与反馈 | 5.3.2 的 `failure`，5.4.1 的 `validate_ids`，5.4.4 的 `check_pairs` 和 `Counter`，5.5.9 的 `make_tool_output` |
| 定位与模型 | 5.6.1 的 `location_tool` 和带时区的 `get_location`，5.6.2 的 `parse_response` |

下面两个函数均接收或创建独立的任务组件。

```python
def check_isolation():
    fixed = datetime.fromisoformat("2026-12-28T16:30:00+00:00")
    agent = Agent(MockLLMClient(), build_mock_tools(), ContextManager,
                  lambda cities: WeatherState(cities, fixed))
    question = "比较成都和北京明天的最高温度"
    first = agent.run(question, CITIES)
    second = agent.run(question, CITIES)
    assert first["reason"] == second["reason"] == "completed"
    assert first["state"] is not second["state"]
    assert len(second["trace"][0]["input"]) == 1
    assert first["answer"] == second["answer"]
    return second["answer"]


def query_with_http(client):
    agent = Agent(MockLLMClient(), build_http_tools(client),
                  ContextManager, WeatherState)
    return agent.run("比较成都和北京明天的最高温度", CITIES)
```

等控制器定义完成后，调用 `check_isolation()` 可以核对固定数据。要单独试用实时服务，客户端的使用范围如下。

```python
with httpx.Client() as client:
    result = query_with_http(client)
    print(result["reason"], result["state"].highs)
```

读下一节的协作图时，候选答案还要经过下图的判断。图中的“返回结果”包括失败时返回的诊断信息。

```mermaid
flowchart TD
    A([收到候选答案]) --> B{两城事实齐全？}
    B -->|否| C[保留已知事实并报告缺失]
    B -->|是| D{日期、单位、温度与温差一致？}
    D -->|否| E[记录答案不符]
    C --> F([不交付候选答案])
    E --> F
    D -->|是| G([交付已核验答案])
    classDef check fill:#FFF2D5,stroke:#B57819,color:#694007
    classDef err fill:#FDE8E8,stroke:#B94444,color:#7F2020
    classDef ok fill:#DBF5EB,stroke:#238064,color:#124D40
    class B,D check
    class C,E,F err
    class G ok
```

## 7.5 如何将各个组件组装成一个完整的 Agent？

在前面几节中，我们分别实现了模型调用层、上下文管理、运行状态和工具系统。

现在，我们已经可以独立调用模型，也可以独立查询天气。但是，当用户提出下面这个问题时，谁来负责协调这些组件完成任务？

> 帮我查询成都和北京明天的最高温度，并比较两个城市的温差。

我们需要先获得两个城市的地理位置，根据当地时间确定明天的日期，再查询天气预报。查询过程中，可能有一个城市没有返回数据，也可能模型在信息不足的情况下提前给出了答案。

这些情况都需要由程序处理。

在 CH06 中，我们已经实现过这样的控制逻辑。当时，我们将大部分逻辑写在了一个 `run()` 函数中。现在，我们将在保留原有控制流程的基础上，将前面实现的组件组装起来。

### 7.5.1 从 CH06 的 Agent Loop 开始

先回顾一下 CH06 的部分代码。

为了便于观察组件之间的关系，下面暂时省略重试、重复调用检测和部分异常处理。

```python
def run(question, cities, model, max_calls=5):

    context = [{"role": "user", "content": question}]

    trace = []
    highs = {}
    known = {}
    seen = set()

    while len(trace) < max_calls:

        event = {
            "round": len(trace) + 1,
            "input": context.copy(),
            "actions": []
        }

        trace.append(event)

        # 调用模型
        output, parsed = model(context.copy())

        # 模型给出最终回答
        if parsed["kind"] == "text":
            answer = json.loads(parsed["text"])
            return evaluate(cities, highs, answer)

        # 模型请求调用工具
        calls = parsed["tool_calls"]

        results = []

        for call in calls:

            result, ran = dispatch(
                call, cities, highs, known, seen
            )

            results.append(
                make_tool_output(call["call_id"], result)
            )

        # 将模型输出和工具结果加入上下文
        context.extend(output)
        context.extend(results)

    return "limit"
```

这段代码已经能够运行一个多轮任务。

现在假设我们需要将固定的天气数据换成真实的天气服务。

直觉上，我们只需要修改天气查询函数。

```python
def get_weather(latitude, longitude):
    ...
```

但是，继续查看 CH06 中的 `dispatch()` 函数，会发现它还包含下面这些逻辑。

```python
elif name == "get_weather":

    if data["date"] == DAY and data["unit"] == "C":
        highs[city] = data["high"]
```

这里使用了一个固定日期 `DAY`。

```python
DAY = "2026-12-29"
```

当我们将程序接入真实天气服务后，目标日期就需要根据任务开始时间和城市所在时区计算。

继续检查 `evaluate()`，还会发现它同样使用了 `DAY` 来判断最终答案是否正确。

此外，CH06 的 `dispatch()` 和 CH05 的 `execute_tool()` 都会从注册表中查找工具。如果我们只替换其中一处使用的注册表，就可能出现模型看到的是新工具声明，程序执行的却仍然是旧函数。

把这些依赖关系整理一下。

| 需要变化的内容 | 当前涉及的代码 |
|---|---|
| 更换天气数据来源 | `get_weather()` |
| 修改天气工具参数 | 工具声明、参数校验、执行函数 |
| 根据当地时间计算明天 | `DAY`、`dispatch()`、`evaluate()` |
| 更换工具注册表 | `dispatch()`、`execute_tool()` |
| 调整上下文组织方式 | `run()` |
| 调整任务完成条件 | `evaluate()` |

一个天气服务的变化，可能影响多个位置。

其中有些修改是必要的。例如，新的服务需要日期和时区参数，我们自然需要调整工具接口。

但是，天气服务使用哪家供应商、返回什么样的 JSON、如何解析最高温度，这些细节没有必要让 Agent Loop 知道。

我们希望最终的控制器仍然能够按照下面的流程工作。

```python
while 允许继续执行:

    构建模型输入

    调用模型

    如果模型请求工具:
        执行工具
        更新运行状态
        将结果反馈给模型

    如果模型给出答案:
        检查任务是否完成
        返回结果
```

无论天气数据来自本地字典、HTTP 服务还是其他业务系统，这个控制流程都可以保持稳定。

这就需要我们重新安排各个组件的职责。

### 7.5.2 确定各个组件之间的协作关系

先从一次完整的模型请求开始，观察各个组件分别负责什么。

```mermaid
flowchart TD
    U([用户提交任务]) --> A[Agent 控制器]

    A -->|读取任务进展| S[Runtime State]
    S -->|提供已知事实| A

    A -->|构建本轮输入| C[Context Manager]
    C -->|返回模型输入| A

    A -->|发送输入与工具声明| L[LLM Client]
    L -->|返回模型输出| A

    A --> D{模型输出类型}

    D -->|工具调用| T[Tool System]
    T -->|返回执行结果| E[处理工具反馈]

    E -->|保存有效事实| S
    E -->|追加调用与结果| C

    E --> F{允许继续执行？}
    F -->|是| A
    F -->|否| Z([停止并返回当前进展])

    D -->|候选答案| G[检查任务完成条件]
    G --> H([返回结果与完成状态])

    D -->|无法继续的异常| Z

    classDef normal fill:#EAF2FF,stroke:#4776AA,color:#17385C
    classDef decision fill:#FFF2D5,stroke:#B57819,color:#694007
    classDef success fill:#DBF5EB,stroke:#238064,color:#124D40
    classDef stop fill:#FDE8E8,stroke:#B94444,color:#7F2020

    class A,S,C,L,T,E,G normal
    class D,F decision
    class H success
    class Z stop
```

图中的控制器是整个执行过程的协调者。

每次需要调用模型时，它向上下文管理组件索取输入，将输入交给模型调用层。模型返回工具请求后，它再将请求交给工具系统执行。

工具执行完毕，控制器还需要安排两件事。

1. 将有效的执行结果保存到运行状态。
2. 将工具调用和对应结果放入模型下一轮可以看到的上下文。

这两件事非常容易混淆。

假设天气工具返回了成都明天的最高温度 `21℃`。

运行状态中可能保存的是：

```python
state.highs = {
    "成都": 21
}
```

而模型上下文中保存的工具结果可能是：

```python
{
    "type": "function_call_output",
    "call_id": "call_c",
    "output": (
        '{"ok": true, "data": {'
        '"city": "成都", '
        '"date": "2026-12-30", '
        '"high": 21, '
        '"unit": "C"}}'
    )
}
```

两份数据都包含成都的最高温度，但它们有不同的使用者。

| 保存位置 | 使用者 | 用途 |
|---|---|---|
| Runtime State | 程序 | 判断哪些城市已经查到有效预报 |
| Context | 模型 | 根据已有工具反馈决定下一步动作 |
| Trace | 开发者及诊断程序 | 还原温度是在哪一轮、通过哪个工具获得的 |

如果只更新运行状态，模型下一轮可能不知道成都已经查询成功。

如果只更新模型上下文，模型虽然能够给出答案，控制器却缺少独立判断任务是否完成的依据。

因此，在组装 Agent 时，我们需要明确每个组件接收什么数据、返回什么数据，以及谁有权修改这些数据。

### 7.5.3 如何将组件交给控制器？

我们先定义一个 `Agent` 类。

这个类负责保存执行任务所需要的组件，并在 `run()` 方法中协调它们。

```python
class Agent:

    def __init__(
        self,
        llm,
        tools,
        context_factory,
        state_factory,
        max_calls=5
    ):
        self.llm = llm
        self.tools = tools

        self.context_factory = context_factory
        self.state_factory = state_factory

        self.max_calls = max_calls
```

这里有一个值得注意的地方。

我们没有在 `Agent` 内部直接创建某个具体的模型客户端。

例如，没有这样写：

```python
class Agent:

    def __init__(self):
        self.llm = OpenAILLMClient()
        self.tools = OpenMeteoToolSystem()
```

如果采用这种写法，每次创建 Agent 时，都会创建指定的模型客户端和天气工具系统。

当我们想使用预设模型测试控制器时，就需要修改 `Agent` 的内部实现，或者在其中增加判断条件。

```python
if use_mock:
    self.llm = MockLLMClient()
else:
    self.llm = OpenAILLMClient()
```

随着模型供应商和工具实现越来越多，这些判断也会不断增加。

现在，我们把组件的创建过程移到 `Agent` 外部。

```python
llm = MockLLMClient()

tools = build_mock_tools()

agent = Agent(
    llm=llm,
    tools=tools,
    context_factory=ContextManager,
    state_factory=WeatherState,
    max_calls=5
)
```

`Agent` 接收已经准备好的组件，使用它们提供的接口完成任务。

如果需要切换真实模型，只需在创建 Agent 时提供另一个实现。

```python
agent = Agent(
    llm=OpenAILLMClient(client, model_name),
    tools=tools,
    context_factory=ContextManager,
    state_factory=WeatherState,
    max_calls=5
)
```

这种由外部创建依赖对象，再将它们传递给使用者的设计方式，叫作**依赖注入（Dependency Injection，DI）**。

在这个例子中，`Agent` 依赖模型调用能力，但具体使用哪个模型客户端，由创建 Agent 的程序决定。

#### 为什么 Context 和 State 传入的是工厂？

观察下面四个参数。

```python
llm=llm

tools=tools

context_factory=ContextManager

state_factory=WeatherState
```

前两个传入的是已经创建好的对象，后两个传入的是类本身。

这是因为这些组件的生命周期有所不同。

假设用户先后提交了两个独立任务。

```python
agent.run("查询成都明天的最高温度", ("成都",))

agent.run("查询北京明天的最高温度", ("北京",))
```

模型客户端通常可以复用，工具注册表也可以复用。

但是，第一个任务执行过程中产生的上下文、天气事实和停止原因，不应该自动进入第二个独立任务。

因此，我们需要在每次执行 `run()` 时重新创建上下文和运行状态。

```python
def run(self, question, cities):

    context = self.context_factory(question)

    state = self.state_factory(cities)
```

当 `context_factory` 保存的是 `ContextManager` 类时，下面两种写法的创建效果相同。

```python
context = self.context_factory(question)
```

```python
context = ContextManager(question)
```

区别在于，前一种写法允许我们在创建 Agent 时指定具体实现。

| 对象 | 创建时机 | 本例中的生命周期 |
|---|---|---|
| LLM Client | 创建 Agent 时 | 多个任务之间复用 |
| Tool System | 创建 Agent 时 | 多个任务之间复用 |
| Context Manager | 每次调用 `run()` 时 | 单次任务 |
| Runtime State | 每次调用 `run()` 时 | 单次任务 |
| Trace | 每次调用 `run()` 时 | 单次任务 |

这里假设模型客户端和工具系统没有保存某个用户独有的会话数据。若工具内部保存用户身份、临时凭据或任务缓存，就需要进一步考虑这些数据的隔离范围。

### 7.5.4 编写 Agent 的核心控制逻辑

组件准备好以后，我们可以开始实现 `run()`。

先明确前面各节提供的几个接口。本节使用经过统一处理的 Python 对象，省略各模型供应商特有的 SDK 字段。

| 调用方式 | 返回内容或作用 |
|---|---|
| `context.build()` | 构建本轮模型输入 |
| `llm.generate(items, tools)` | 返回完整输出、工具请求或候选答案 |
| `tools.definitions()` | 返回可供模型选择的工具声明 |
| `tools.execute(call, state)` | 校验请求、执行工具，返回统一结果 |
| `state.record(call, result)` | 根据工具结果更新已确认事实 |
| `context.append_turn(output, results)` | 追加本轮完整模型输出与工具反馈 |
| `state.evaluate(answer)` | 根据任务证据核对候选答案 |

我们先看核心实现。

```python
def run(self, question, cities):

    # 每次任务独立创建
    context = self.context_factory(question)
    state = self.state_factory(cities)

    trace = []

    for attempt in range(1, self.max_calls + 1):

        # 1. 构建本轮模型输入
        items = context.build()

        event = {
            "attempt": attempt,
            "input": items.copy(),
            "actions": []
        }

        trace.append(event)

        # 2. 调用模型
        response = self.llm.generate(
            items,
            self.tools.definitions()
        )

        event["output"] = response.output

        # 3. 模型给出候选答案
        if response.kind == "text":

            verdict = state.evaluate(response.answer)

            event["stop"] = verdict

            return {
                "reason": verdict,
                "answer": (
                    response.answer
                    if verdict == "completed"
                    else None
                ),
                "state": state,
                "trace": trace
            }

        # 4. 处理其他无法继续的响应
        if response.kind != "tool_calls":

            event["stop"] = response.kind

            return {
                "reason": response.kind,
                "answer": None,
                "state": state,
                "trace": trace
            }

        # 5. 执行本轮工具请求
        results = []

        validate_ids(response.calls)

        for call in response.calls:

            result = self.tools.execute(call, state)

            # 更新程序维护的任务事实
            state.record(call, result)

            # 记录执行过程
            event["actions"].append({
                "call": call,
                "result": result
            })

            # 构建反馈给模型的工具结果
            results.append(
                make_tool_output(
                    call["call_id"],
                    result
                )
            )

        # 检查每个请求是否都有对应结果
        check_pairs(response.calls, results)

        # 6. 为下一轮模型请求准备上下文
        context.append_turn(
            response.output,
            results
        )

    # 7. 达到调用上限
    return {
        "reason": "limit",
        "answer": None,
        "state": state,
        "trace": trace
    }
```

为了集中观察组件的协作过程，这个版本保留了最大模型调用次数、调用 ID 配对和任务完成检查。模型超时重试、无效重复检测、缺少城市时的澄清，以及调用 ID 异常的受控退出，仍沿用 CH06 的处理方式，暂时没有全部展开。

现在，我们把注意力放在其中几行代码上。

#### 第一步：构建模型输入

```python
items = context.build()
```

控制器需要知道本轮应该向模型发送什么。

至于如何组合用户问题、历史输出和工具结果，交给 `ContextManager` 处理。

如果以后需要调整历史消息选择策略，主要修改的就是这个组件。

#### 第二步：调用模型

```python
response = self.llm.generate(
    items,
    self.tools.definitions()
)
```

控制器向模型调用层提供两类信息。

- 当前模型可以看到的输入。
- 当前模型可以选择的工具。

模型调用层负责将这些信息转换成具体 SDK 所要求的请求格式，并将模型响应转换为控制器能够处理的统一结构。

控制器只需要根据下面的信息判断下一步。

```python
response.kind
```

例如：

```python
"tool_calls"
```

或者：

```python
"text"
```

同时，`response.output` 仍然保留后续构建上下文所需要的完整模型输出，避免在提取工具请求时丢失其他必须回传的输出项。

#### 第三步：执行工具

```python
result = self.tools.execute(call, state)
```

这一行代码内部可能包含很多操作。

```mermaid
flowchart TD
    A([收到工具调用请求]) --> B[从当前注册表查找工具]
    B --> C{工具是否存在？}

    C -->|否| E[构造工具错误]
    C -->|是| D[解析并校验参数]

    D --> F{参数及前置条件有效？}
    F -->|否| E
    F -->|是| G[调用已注册的函数]

    G --> H{执行结果有效？}
    H -->|否| E
    H -->|是| I[转换为统一成功结果]

    I --> Z([返回控制器])
    E --> Z

    classDef normal fill:#EAF2FF,stroke:#4776AA,color:#17385C
    classDef decision fill:#FFF2D5,stroke:#B57819,color:#694007
    classDef success fill:#DBF5EB,stroke:#238064,color:#124D40
    classDef error fill:#FDE8E8,stroke:#B94444,color:#7F2020

    class B,D,G normal
    class C,F,H decision
    class I success
    class E error
```

工具系统需要使用同一个注册表导出声明并查找实际执行函数。

本例将 `state` 传给执行器，是为了检查当前请求是否已经具备执行条件。例如，模型提交的坐标是否来自之前成功执行的定位工具，查询日期是否符合当前任务的目标日期。

执行器在这里读取任务状态，事实的写入统一由后面的 `state.record()` 完成。

对于控制器而言，无论底层调用的是本地函数还是远程 HTTP 服务，最终都得到相同形式的执行结果。

成功时：

```python
{
    "ok": True,
    "data": {
        "city": "成都",
        "date": "2026-12-30",
        "high": 21,
        "unit": "C"
    }
}
```

失败时：

```python
{
    "ok": False,
    "error": "missing_target_date"
}
```

控制器不需要解析天气服务原始返回的 JSON，也不需要了解具体的 HTTP 请求参数。

#### 第四步：更新状态并构建反馈

```python
state.record(call, result)
```

```python
results.append(
    make_tool_output(call["call_id"], result)
)
```

第一段负责更新程序维护的任务事实。

第二段负责将工具执行结果转换成模型能够接收的反馈。

即使工具执行失败，第二段通常仍然需要执行。模型需要知道这次调用发生了什么，才能决定是否补充参数、重新查询或者说明无法完成任务。

当本轮所有工具请求都执行完毕后，再统一更新上下文。

```python
context.append_turn(
    response.output,
    results
)
```

下一次循环调用 `context.build()` 时，模型就可以看到这一轮产生的新信息。

至此，各个组件之间的反馈循环已经形成。

接下来，我们用具体数据完整走一遍。

### 7.5.5 跟踪一次完整的 Agent 执行过程

继续使用本节开头的任务。

> 帮我查询成都和北京明天的最高温度，并比较两个城市的温差。

为了让每一步都可以复算，本例使用固定时钟、预设模型响应和模拟天气数据。

假设任务启动时刻为：

```text
2026-12-28 16:30:00 UTC
```

成都和北京所在时区均为 `Asia/Shanghai`。

转换为当地时间后得到：

```text
2026-12-29 00:30:00
```

因此，两座城市的目标日期都是：

```text
2026-12-30
```

本例由程序在定位成功后调用时钟组件，计算对应城市的目标日期。模型不需要再单独发起一次时间工具请求。

模拟天气数据如下。

| 城市 | 日期 | 最高温度 |
|---|---|---:|
| 成都 | 2026-12-30 | 21℃ |
| 北京 | 2026-12-30 | 16℃ |

开始执行。

```python
result = agent.run(
    question="查询成都和北京明天的最高温度，并比较温差",
    cities=("成都", "北京")
)
```

这里的 `cities` 是上游已经确认的任务目标，沿用 CH06 的处理方式。

#### 第一轮：获取两个城市的地理位置

任务刚刚创建时，运行状态如下。

```python
state.cities = ("成都", "北京")

state.locations = {}

state.target_dates = {}

state.highs = {}
```

上下文中只有用户问题。

```python
[
    {
        "role": "user",
        "content": "查询成都和北京明天的最高温度，并比较温差"
    }
]
```

控制器执行：

```python
items = context.build()

response = self.llm.generate(
    items,
    self.tools.definitions()
)
```

模型返回两个工具调用请求。

为了便于阅读，下面展示模型调用层提取出的关键字段。

```python
[
    {
        "call_id": "call_a",
        "name": "get_location",
        "arguments": '{"city": "成都"}'
    },
    {
        "call_id": "call_b",
        "name": "get_location",
        "arguments": '{"city": "北京"}'
    }
]
```

控制器依次将请求交给工具系统。

```python
result = self.tools.execute(call, state)
```

以成都为例，定位工具获得了下面的信息。

```python
{
    "city": "成都",
    "latitude": 30.67,
    "longitude": 104.06,
    "timezone": "Asia/Shanghai"
}
```

程序根据定位结果中的时区，结合任务启动时冻结的时刻，计算当地的明天。

```python
from datetime import timedelta
from zoneinfo import ZoneInfo

local_time = started_at.astimezone(
    ZoneInfo("Asia/Shanghai")
)

target_date = (
    local_time.date() + timedelta(days=1)
).isoformat()
```

得到：

```python
target_date = "2026-12-30"
```

随后将计算出的目标日期一并放入定位工具的成功结果。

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

为什么要把目标日期放入反馈？

因为下一轮模型需要构造天气查询参数。如果程序只在内部计算了日期，却没有将日期提供给模型，模型仅凭经纬度和时区，并不能确定本次任务所说的“明天”是哪一天。

完成北京的定位后，程序维护的运行状态变为：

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

此时，控制器已经获得两个城市的位置和目标日期，但还没有任何天气数据。

最后，上下文管理组件追加本轮模型输出和工具执行结果。

```python
context.append_turn(
    response.output,
    results
)
```

在本例的简化模型输出中，每个工具调用对应一个输出项，没有额外的消息或推理项。

因此，下一轮输入包含以下五项。

| 下标 | 内容 |
|---:|---|
| 0 | 用户问题 |
| 1 | 模型请求定位成都 `call_a` |
| 2 | 模型请求定位北京 `call_b` |
| 3 | 成都定位结果 `call_a` |
| 4 | 北京定位结果 `call_b` |

注意，两个定位结果都已经包含了下一次查询需要使用的目标日期。

#### 第二轮：查询两个城市的天气

控制器再次执行相同的代码。

```python
items = context.build()

response = self.llm.generate(
    items,
    self.tools.definitions()
)
```

虽然调用代码完全相同，但是这一次模型接收到的输入已经发生了变化。

第一轮调用时，模型只知道用户想查询成都和北京的天气。

现在，模型还知道这两个城市的经纬度、时区以及目标日期。

模型据此提出新的工具调用请求。

```python
[
    {
        "call_id": "call_c",
        "name": "get_weather",
        "arguments": (
            '{"latitude": 30.67,'
            '"longitude": 104.06,'
            '"timezone": "Asia/Shanghai",'
            '"date": "2026-12-30"}'
        )
    },
    {
        "call_id": "call_d",
        "name": "get_weather",
        "arguments": (
            '{"latitude": 39.90,'
            '"longitude": 116.41,'
            '"timezone": "Asia/Shanghai",'
            '"date": "2026-12-30"}'
        )
    }
]
```

我们取出成都的请求进行检查。

| 天气查询参数 | 参数值 | 依据 |
|---|---|---|
| `latitude` | 30.67 | 第一轮成都定位结果 |
| `longitude` | 104.06 | 第一轮成都定位结果 |
| `timezone` | Asia/Shanghai | 第一轮成都定位结果 |
| `date` | 2026-12-30 | 程序根据当地时间计算的目标日期 |

这些参数虽然都有明确来源，但程序仍然需要校验。

例如，模型如果将查询日期写成了 `2026-12-29`，即便这个日期格式完全正确，也不符合当前任务要求。

通过校验后，天气工具开始查询预报。

假设成都的天气服务返回下面的数据。

```python
{
    "daily": {
        "time": [
            "2026-12-29",
            "2026-12-30"
        ],
        "temperature_2m_max": [
            19,
            21
        ]
    },
    "daily_units": {
        "temperature_2m_max": "°C"
    }
}
```

天气工具根据目标日期查找对应的位置。

```python
dates = data["daily"]["time"]

temperatures = data["daily"]["temperature_2m_max"]

index = dates.index("2026-12-30")

high = temperatures[index]
```

计算过程如下。

```text
目标日期 = 2026-12-30

日期数组 = [2026-12-29, 2026-12-30]

匹配下标 = 1

温度数组 = [19, 21]

目标温度 = 21℃
```

这里已经假设工具完成了目标日期存在且唯一、数组长度匹配、温度有效以及单位一致等检查。

经过工具系统的转换，控制器得到：

```python
{
    "ok": True,
    "data": {
        "city": "成都",
        "date": "2026-12-30",
        "high": 21,
        "unit": "C"
    }
}
```

北京的天气工具同样返回：

```python
{
    "ok": True,
    "data": {
        "city": "北京",
        "date": "2026-12-30",
        "high": 16,
        "unit": "C"
    }
}
```

控制器分别调用：

```python
state.record(call, result)
```

更新后的运行状态中已经包含两个城市的有效最高温度。

```python
state.highs = {
    "成都": 21,
    "北京": 16
}
```

与此同时，模型上下文又增加了四项内容。

```text
5. 模型请求查询成都天气 call_c
6. 模型请求查询北京天气 call_d
7. 成都天气结果 call_c
8. 北京天气结果 call_d
```

加上之前的五项，第三轮模型请求将包含九个输入项。

#### 第三轮：生成并检查最终答案

到这里，程序已经拥有完成温度比较所需要的数据。

那么，为什么还要调用一次模型？

因为在这个 Agent 的设计中，天气工具负责提供事实，模型负责根据这些事实组织最终回答。

因此，控制器再次调用模型。

```python
response = self.llm.generate(
    context.build(),
    self.tools.definitions()
)
```

这一次模型没有继续请求工具，而是返回了候选答案。

为了便于程序核验，本例继续使用结构化回答。

```python
response.kind = "text"

response.answer = {
    "date": "2026-12-30",
    "unit": "C",
    "highs": {
        "成都": 21,
        "北京": 16
    },
    "delta": 5
}
```

模型调用层已经对候选答案完成了解析。

接下来，控制器调用：

```python
verdict = state.evaluate(response.answer)
```

程序首先检查两座城市是否都有有效的天气事实。

```python
missing = [
    city
    for city in state.cities
    if city not in state.highs
]
```

结果为：

```python
missing = []
```

然后，根据任务中指定的城市顺序计算温差。

$$
\Delta T = T_{\text{成都}}-T_{\text{北京}}
$$

代入已经确认的天气数据。

$$
\Delta T=21-16=5℃
$$

模型回答中的日期、单位、温度和温差全部符合程序维护的事实。

最终得到：

```python
verdict = "completed"
```

控制器结束循环，返回执行结果。

```python
{
    "reason": "completed",
    "answer": {
        "date": "2026-12-30",
        "unit": "C",
        "highs": {
            "成都": 21,
            "北京": 16
        },
        "delta": 5
    }
}
```

将结构化结果转换成面向用户的表达，就可以得到：

> 成都明天的最高温度为 21℃，北京为 16℃，成都比北京高 5℃。

#### 回顾三轮执行过程

将刚才的执行过程放到一张时序图中。

重点观察每一轮是谁发起请求、谁执行工具，以及工具结果如何进入下一轮模型输入。

```mermaid
sequenceDiagram
    participant A as Agent 控制器
    participant C as 上下文管理
    participant L as 模型调用层
    participant T as 工具系统
    participant S as 运行状态

    Note over A,S: 第一轮 获取地理位置

    A->>C: 构建输入
    C-->>A: 用户问题
    A->>L: 发送模型请求
    L-->>A: 两个定位请求

    A->>T: 执行成都和北京定位
    T-->>A: 坐标、时区、目标日期
    A->>S: 保存定位事实
    A->>C: 追加调用与定位结果

    Note over A,S: 第二轮 查询天气

    A->>C: 构建输入
    C-->>A: 包含定位结果的上下文
    A->>L: 发送模型请求
    L-->>A: 两个天气查询请求

    A->>T: 执行天气查询
    T-->>A: 成都21℃、北京16℃
    A->>S: 保存有效温度
    A->>C: 追加调用与天气结果

    Note over A,S: 第三轮 生成答案

    A->>C: 构建输入
    C-->>A: 包含天气结果的上下文
    A->>L: 发送模型请求
    L-->>A: 候选答案

    A->>S: 核对事实与答案
    S-->>A: completed
```

再从运行数据的角度观察。

| 模型请求轮次 | 输入项数 | 本轮工具执行次数 | 已确认最高温度 |
|---|---:|---:|---|
| 第 1 轮 | 1 | 2 | 暂无 |
| 第 2 轮 | 5 | 2 | 成都 21℃、北京 16℃ |
| 第 3 轮 | 9 | 0 | 成都 21℃、北京 16℃ |

整个任务共发起了 3 次模型请求，执行了 4 次模型提出的工具调用。

程序内部根据时区计算日期的操作没有单独计入模型发起的工具调用次数。

这组数字对应本例选定的执行路径。如果模型选择先查询成都，再查询北京，或者模型响应中还包含其他输出项，轮次和输入项数都可能发生变化。

### 7.5.6 如果其中一个工具执行失败，会发生什么？

刚才的例子中，所有工具都成功返回了结果。

现在，我们只改变一个条件。

北京的天气服务正常响应，但是返回的数据中缺少目标日期。

```python
{
    "daily": {
        "time": [
            "2026-12-29"
        ],
        "temperature_2m_max": [
            18
        ]
    },
    "daily_units": {
        "temperature_2m_max": "°C"
    }
}
```

🧠 **先预测一下。**

此时程序能否将北京的最高温度记录为 `18℃`？已经查询成功的成都数据是否需要丢弃？下一轮模型应该看到什么？

先看天气工具的处理逻辑。

```python
target_date = "2026-12-30"

dates = data["daily"]["time"]

if target_date not in dates:
    return {
        "ok": False,
        "error": "missing_target_date"
    }
```

虽然天气服务返回了一个有效的温度值，但是这个温度属于 12 月 29 日。

当前任务需要的是 12 月 30 日的最高温度。

因此，北京的工具结果为：

```python
{
    "ok": False,
    "error": "missing_target_date"
}
```

控制器仍然执行原来的代码。

```python
state.record(call, result)
```

运行状态组件根据执行结果进行判断。

```python
def record(self, call, result):

    if not result["ok"]:
        return

    # 继续检查并保存有效的任务事实
    ...
```

北京没有产生新的有效天气事实。

成都的数据仍然保留。

```python
state.highs = {
    "成都": 21
}
```

但是，控制器在构建工具反馈时，仍然需要保留北京这次查询的失败结果。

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

比较一下两种情况下，第二轮结束后的组件状态。

| 观察对象 | 两城查询成功 | 北京缺少目标日期 |
|---|---|---|
| 成都天气事实 | 21℃ | 21℃ |
| 北京天气事实 | 16℃ | 未获得 |
| 成都工具反馈 | 成功 | 成功 |
| 北京工具反馈 | 成功 | 失败 |
| 已返回的工具结果数量 | 2 | 2 |
| 下一轮模型输入项数 | 9 | 9 |
| 是否具备比较条件 | 是 | 否 |

这里出现了一个值得注意的现象。

两种情况下，工具调用数量相同，返回的结果数量相同，下一轮模型的输入项数也相同。

但任务的实际进展不同。

<u>**判断任务是否完成，需要检查已经获得的有效事实，不能只统计执行了多少次操作。**</u>

接下来，模型可能做出不同的决策。

#### 情况一：模型请求重新查询北京

假设这次错误被允许进行一次补查，模型结合工具反馈，提出了新的请求。

```python
{
    "call_id": "call_e",
    "name": "get_weather",
    "arguments": (
        '{"latitude": 39.90,'
        '"longitude": 116.41,'
        '"timezone": "Asia/Shanghai",'
        '"date": "2026-12-30"}'
    )
}
```

注意，这次只请求查询北京。

成都已经有了有效结果，无须重复查询。

在 CH06 的重复调用控制中，我们已经区分过成功执行与失败执行。这里第一次北京查询失败，因此不能简单地将它登记为已经成功完成的重复请求。

假设补查成功，获得北京的最高温度 `16℃`。

```python
state.highs = {
    "成都": 21,
    "北京": 16
}
```

第四轮模型请求时，模型已经拥有两个城市的有效天气结果，可以生成最终答案。

整个过程变为：

| 模型请求轮次 | 模型决策 | 本轮工具执行次数 | 执行后的天气事实 |
|---|---|---:|---|
| 第 1 轮 | 定位成都和北京 | 2 | 暂无 |
| 第 2 轮 | 查询两城天气 | 2 | 成都 21℃ |
| 第 3 轮 | 补查北京 | 1 | 成都 21℃、北京 16℃ |
| 第 4 轮 | 给出比较结果 | 0 | 保持不变 |

总计发起 4 次模型请求，执行 5 次工具调用。

控制器的主要循环并没有发生变化。

变化的是第二轮工具返回的结果。这个结果改变了模型下一轮看到的信息，进而改变了后续执行路径。

#### 情况二：模型直接给出了比较结果

假设模型没有补查北京，而是直接回答：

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

这个答案甚至可能碰巧与真实天气一致。

但是，程序目前维护的事实只有：

```python
state.highs = {
    "成都": 21
}
```

当控制器调用：

```python
state.evaluate(response.answer)
```

运行状态组件将发现：

```python
missing = ["北京"]
```

因此返回：

```python
"missing_data"
```

程序不能确认这次温度比较已经完成。

即使模型输出了格式正确、计算正确、看起来合理的答案，它仍然缺少北京目标日期的天气查询依据。

#### 情况三：补查成功，但已经达到模型调用上限

再改变一个条件。

```python
max_calls = 3
```

执行过程如下。

```text
第 1 次模型请求
    定位成都、北京

第 2 次模型请求
    成都天气查询成功
    北京天气查询失败

第 3 次模型请求
    补查北京成功
```

第三轮结束时：

```python
state.highs = {
    "成都": 21,
    "北京": 16
}
```

天气数据已经齐全。

但是，按照当前控制器的设计，还需要再调用一次模型生成候选答案。

此时模型调用次数已经达到上限，因此循环结束。

```python
{
    "reason": "limit",
    "answer": None
}
```

这个例子帮助我们进一步区分三个概念。

| 概念 | 当前是否满足 |
|---|---|
| 已获得比较所需的全部天气数据 | 是 |
| 已生成并核验最终答案 | 否 |
| 可以继续调用模型 | 否 |

如果业务要求只计算温差，那么我们也可以设计另一种完成策略，由程序在数据齐全后直接计算并生成结果，从而节省最后一次模型调用。

但如果任务还要求模型结合天气情况生成自然语言的出行建议，就需要为最终回答预留调用预算，或者设计相应的降级方案。

这已经属于任务完成策略的设计问题。

### 7.5.7 如何验证组件真的可以被替换？

现在，我们已经能够完成两城天气查询任务。

接下来需要验证一个架构问题。

如果把模拟模型换成真实模型，把固定天气数据换成真实的 HTTP 服务，刚才的控制器究竟需要修改哪些地方？

#### 实验一：替换天气工具

先使用模拟模型和固定天气数据。

```python
agent = Agent(
    llm=MockLLMClient(),
    tools=build_mock_tools(),
    context_factory=ContextManager,
    state_factory=WeatherState,
    max_calls=5
)
```

假设模拟天气工具的实现如下。

```python
def get_weather(latitude, longitude, timezone, date):

    return {
        "city": "成都",
        "date": date,
        "high": 21,
        "unit": "C"
    }
```

这里仅展示成都这一条固定数据。

现在，我们希望切换到真实天气服务。

```python
agent = Agent(
    llm=MockLLMClient(),
    tools=build_http_tools(),
    context_factory=ContextManager,
    state_factory=WeatherState,
    max_calls=5
)
```

变化发生在：

```python
tools=build_http_tools()
```

真实天气工具内部会增加 HTTP 请求、响应解析、日期匹配、单位检查和异常转换。

但是，它仍然需要向控制器返回约定好的结果结构。

```python
{
    "ok": True,
    "data": {
        "city": "成都",
        "date": "...",
        "high": 21,
        "unit": "C"
    }
}
```

只要工具的声明、参数含义、返回结构和错误约定保持兼容，控制器就可以继续使用：

```python
result = self.tools.execute(call, state)
```

不过，仅仅看到程序最终输出了 `21℃`，还不足以证明工具已经切换成功。

假设新旧工具恰好都返回了相同的温度，即使程序错误地执行了旧函数，最终结果也可能正确。

因此，验证替换时还应该检查实际调用记录。

| 检查项 | 预期结果 |
|---|---|
| 导出的工具声明 | 来自新的工具注册表 |
| 实际执行的函数 | HTTP 天气工具 |
| HTTP 请求参数 | 与已确认的坐标、日期及时区一致 |
| HTTP 请求次数 | 与实际执行记录一致 |
| 统一工具结果 | 符合控制器已有接口 |

进行固定数据对照时，可以使用模拟 HTTP 传输检查请求内容。实际访问天气服务时，则需要使用任务启动时的真实时间，避免固定教学日期已经超出可查询的预报范围。

#### 实验二：替换模型调用层

这一次保留固定的天气工具，只替换模型调用层。

```python
agent = Agent(
    llm=OpenAILLMClient(client, model_name),
    tools=build_mock_tools(),
    context_factory=ContextManager,
    state_factory=WeatherState,
    max_calls=5
)
```

对于控制器而言，模型调用仍然是：

```python
response = self.llm.generate(
    items,
    self.tools.definitions()
)
```

预设模型可以按照我们指定的顺序返回结果。

真实模型则可能选择另一条合理的执行路径。

例如：

| 轮次 | 预设模型的一种路径 | 真实模型可能选择的路径 |
|---|---|---|
| 第 1 轮 | 定位成都和北京 | 定位成都 |
| 第 2 轮 | 查询两城天气 | 查询成都天气、定位北京 |
| 第 3 轮 | 给出最终答案 | 查询北京天气 |
| 第 4 轮 | — | 给出最终答案 |

两条路径都可能完成任务。

因此，验证模型替换时，要求每次模型调用的顺序完全一致，通常并不合理。

我们更应该检查：

- 工具调用能否被正确识别？
- 工具参数是否具有可靠依据？
- 每个调用是否都获得了对应的反馈？
- 两座城市的目标日期是否正确？
- 模型给出的温差是否符合实际查询结果？
- 控制器是否能够处理提前回答和执行上限？

如果这些条件都得到满足，即使模型选择的执行路径有所变化，Agent 仍然可以正确工作。

当然，模型之间的接口差异仍然需要处理。

例如，更换模型供应商时，工具声明格式、历史消息格式、调用 ID 的组织方式都可能发生变化。这些差异主要由模型调用层及其配套的上下文转换逻辑处理。

如果目标模型本身不支持当前任务要求的工具调用能力，那么仅靠包装一个相同名称的 `generate()` 方法，也无法获得等价的能力。

### 7.5.8 组件拆分以后，哪些代码可以保持稳定？

最后，我们回到本节最开始的问题。

当需求发生变化时，需要修改哪些地方？

| 需求变化 | 主要修改位置 | 控制流程是否需要改变 |
|---|---|---|
| 更换天气服务供应商，工具语义保持一致 | 天气工具实现 | 通常不需要 |
| 天气服务从数组改为按日期返回字典 | 天气响应解析逻辑 | 不需要 |
| 将预设模型替换成支持相同能力的真实模型 | 模型调用层 | 通常不需要 |
| 调整历史消息保留方式 | 上下文管理 | 通常不需要 |
| 将最大模型调用次数从 5 改为 8 | 控制器配置 | 不需要 |
| 增加降雨概率比较 | 工具、状态、任务完成条件 | 视执行策略而定 |
| 工具失败后必须由用户确认才能继续 | 控制器及相关状态 | 需要 |
| 增加跨任务的长期记忆 | 记忆组件、上下文构建及读写策略 | 视接入方式而定 |

我们可以看到，组件之间的边界决定了一个需求发生变化时，修改会传播到哪些地方。

如果天气服务将原来的返回格式：

```python
{
    "time": ["2026-12-29", "2026-12-30"],
    "high": [19, 21]
}
```

修改为：

```python
{
    "2026-12-29": 19,
    "2026-12-30": 21
}
```

只要天气工具仍然能够提取指定日期的最高温度，并按照约定返回结果，模型调用层、运行状态和控制器都可以继续复用。

可是，如果新的天气服务只能提供当前气温，无法提供明天的最高温度，那么即使我们将返回字段改名为 `high`，也无法满足原来的任务要求。

这说明组件之间的接口除了函数名称、参数类型和返回结构，还包含数据所代表的业务含义。

回顾本节实现的 Agent，各个组件分别承担了相对明确的职责。

- **模型调用层**负责与模型交互，取得下一步动作或候选答案。
- **上下文管理**负责组织模型能够看到的信息。
- **工具系统**负责校验并执行具体的外部操作。
- **运行状态**负责维护任务目标、已确认事实和完成判断所需要的数据。
- **控制器**负责协调这些组件，并决定执行过程何时继续、何时结束。

在 CH06 中，我们已经理解了 Agent 为什么能够根据工具反馈持续执行任务。

经过本节的组件拆分，我们进一步获得了独立修改、替换和验证这些能力的方法。

接下来，如果希望 Agent 在执行前制定计划，或者在新的任务中使用过去保存的信息，我们就可以继续分析 Planning 和 Memory 应该接入哪个位置，以及它们将如何影响模型后续的决策。

## 7.6 如何扩展 Agent 的架构能力？

### 7.6.1 北京缺少数据时，下一步由谁决定？

保留 7.5 中第二轮结束时的现场。成都已有 21℃，北京的定位和目标日期都已确认，天气服务却只返回前一天的数据。

如果业务规则明确要求“缺日时补查一次，仍然失败就说明缺失”，程序可以直接实现这个规则。模型无须再决定补查哪座城市。

```python
def next_step(state, retried):
    missing = [c for c in state.cities if c not in state.highs]
    if not missing:
        return "compare", []
    pending = [c for c in missing if c not in retried]
    if pending:
        return "retry", pending
    return "report_missing", missing
```

第一次调用时，`missing` 是 `["北京"]`，`retried` 是空集合，返回 `("retry", ["北京"])`。执行者真正发起补查后把北京放入 `retried`。若第二次还是缺日，`pending` 变成空列表，下一步是报告缺失。

这条固定工作流的优点是补查次数容易预测。它也有明确限制。如果地点尚未确定，反复请求天气没有帮助，应该先向用户确认地点。因此上面的函数只适用于已确认地点、允许补查的缺日场景。

当可选路径更多，例如既可以等待用户补充信息，也可以选择另一个获准的数据源，模型可以参与选择下一步。程序仍需负责校验地点、控制预算和判断完成条件。

### 7.6.2 Planning 如何影响下一轮决策？

在本章的两城任务里，最小的计划可以是一张根据事实重新计算的待办表。它描述还要完成的动作，以及为什么现在可以执行这些动作。

```python
def plan(state):
    pending = []
    for city in state.cities:
        if city not in state.locations:
            pending.append(("get_location", city))
        elif city not in state.highs:
            pending.append(("get_weather", city))
    return pending
```

| 已确认事实 | 根据事实得到的待办 |
|---|---|
| 暂无位置 | 定位成都、定位北京 |
| 两城位置和日期齐全 | 查成都天气、查北京天气 |
| 成都成功，北京缺日 | 查北京天气 |
| 两城预报齐全 | 无天气待办，进入答案生成和核验 |

把这张表交给控制器直接执行，就得到一种程序制定计划的方式。把它作为当前进展提示交给模型，模型可以结合最近一次错误提出后续动作。两种方式都需要在执行后重新计算计划。

例如，北京天气请求已经发出，工具却返回了缺日错误。若程序在发出请求时就把“查询北京”标成完成，剩余计划便错误地变为空。根据 `state.highs` 重新计算，北京仍然在待办里。

待办表也不意味着可以一直补查。它只回答“什么还没完成”。控制器还要根据错误类型、重试次数和剩余预算判断“现在还能不能做”。

### 7.6.3 Memory 可以替代当前任务的事实吗？

假设用户昨天明确表示，平时关注的城市是成都和北京，温度习惯使用摄氏度。今天用户又说“比较一下明天的最高温”。

如果应用在用户授权的范围内保存了偏好，新任务开始时可以读出这些信息，用来构建候选任务。是否需要再次确认城市，由应用约定决定。如果用户今天明确指定上海和杭州，就以本次输入为准。

| 数据 | 存放位置 | 下一个独立任务如何处理 |
|---|---|---|
| 常用城市、单位偏好 | 经允许保存的跨任务记忆 | 检查适用范围，再作为候选条件 |
| 本轮模型提出的工具请求 | 当前任务上下文 | 不自动带入新任务 |
| 昨天查到的成都最高温 | 带日期的历史事实 | 不能直接作为新目标日的预报 |
| 当前任务还剩几次尝试 | 当前运行状态或记录 | 新任务重新计数 |

假设昨天的记录写着“成都 21℃”，没有日期、单位来源和查询时刻。即使今天还是问成都，也无法确定这条记录能否回答今天的问题。更何况，天气预报会更新。课程中的保守做法是复用明确的偏好，重新获取天气事实。

从组件协作的位置看，Memory 可以在创建任务时提供候选信息。Planning 在任务执行过程中根据事实更新待办。二者都需要把本轮真正需要的信息交给上下文管理组件，模型才能看到。

### 7.6.4 独立实践：换一家天气服务

新服务保留了“指定日期的摄氏最高温”这个含义，但改用了以日期为键的字典。

```python
data = {
    "metric": "daily_high_c",
    "values": {
        "2026-12-29": 11,
        "2026-12-30": 24
    }
}
```

先不要改控制器。假设成都使用这家新服务，北京仍能返回目标日的 16℃。请先判断需要调整哪个函数，然后拿下面三组输入验证自己的实现。

| 成都的新响应 | 应保留的天气事实 | 可以交付比较吗 |
|---|---|---|
| 日最高温，30 日为 24℃ | 成都 24℃、北京 16℃ | 可以，成都高 8℃ |
| 日最高温，只有 29 日的 11℃ | 北京 16℃ | 缺少成都目标日 |
| 当前气温，30 日为 24℃ | 北京 16℃ | 缺少成都日最高温 |

第一步要核对指标。第二步要按目标日期查字典。第三步复用温度数值检查。

```python
def from_mapping(data, day):
    if data.get("metric") != "daily_high_c":
        raise ToolError("unsupported_metric")
    if day not in data["values"]:
        raise ToolError("missing_target_date")
    value = data["values"][day]
    if not finite(value):
        raise ToolError("bad_temperature")
    return value
```

要把它接回原来的系统，让新服务的 `weather` 方法在收到响应后调用 `from_mapping(data, date)`，将得到的摄氏最高温交给原执行器。注册时替换天气函数即可。定位、任务状态、模型输入和循环都可以保持原样。

具体绑定时可以先用固定坐标做一次小范围替换，只把成都切换到日期映射。这里的 `data` 是上面那份新响应。

```python
def mixed_weather(latitude, longitude, timezone, date):
    if (latitude, longitude) == (30.67, 104.06):
        return from_mapping(data, date)
    if (latitude, longitude) == (39.90, 116.41):
        return 16
    raise ToolError("no_location")

mixed_tools = ToolSystem(get_location, mixed_weather)
fixed_time = datetime.fromisoformat("2026-12-28T16:30:00+00:00")
mixed_agent = Agent(MockLLMClient(), mixed_tools, ContextManager,
                    lambda cities: WeatherState(cities, fixed_time))
comparison = mixed_agent.run("比较成都和北京明天的最高温度", CITIES)
assert comparison["answer"]["delta"] == 8
```

这次迁移还有一个很好的检查点。7.5 中固定的成都温度是 21℃，这里故意改为 24℃。如果最后仍显示成都高 5℃，先查新函数是否真的被调用，接着检查工具结果是否写入了本次状态，最后检查模型回答是否引用了旧数据。按这个顺序，你可以找到数值最早偏离预期的位置。

### 7.6.5 一个新需求应该改到哪一层？

假设用户接着要求“顺便比较一下明天的降雨概率”。只为原有温度结果增加一个字段够吗？

工具要先取得对应日期的降雨指标。运行状态要能够区分“温度齐全”和“降雨数据齐全”。完成条件需要判断两座城市的两个指标是否都有依据。模型也要知道用户希望比较哪些数据。只改提示词，程序就无法独立验证新增的结论。

所以评估需求时，可以从最后需要交付的结果往回查。

1. **输出的含义有没有变？** 从日期数组换到日期字典，仍旧查询摄氏最高温，先修改服务适配器。
2. **判断完成需要的事实有没有变？** 增加降雨比较时，同步修改工具能力、状态字段与答案校验。
3. **接下来允许执行的动作有没有变？** 如果规定每次补查前都要用户确认，还要修改控制器的停止与继续条件。

对两城天气任务，普通 Python 对象、一个受控循环和可替换的函数已经足以验证这些设计。到了 CH08，我们将把真实模型、地理编码、时间和天气服务放进同一个命令行程序，用执行记录核对从用户问题到最终建议的完整过程。
