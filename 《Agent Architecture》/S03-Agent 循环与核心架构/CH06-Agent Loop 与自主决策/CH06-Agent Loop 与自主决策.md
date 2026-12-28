---
title: "Agent Loop 与自主决策"
chapter: "CH06"
stage: "S03"
importance: "核心"
mastery: "应用"
mastery_goal: "编写由工具反馈驱动的循环，从执行记录说明每轮为何继续、请求澄清或停止，并判断任务是否完成。"
created_at: "2026-12-28T19:53:55+08:00"
updated_at: "2026-12-28T20:02:13+08:00"
research_refs:
  R009: 1
---
# CH06 Agent Loop 与自主决策

> 比较成都和北京明天的最高温。

我们已经能让模型提出查询请求，能执行工具，也能把结果交回去。现在把程序停在第二次模型响应刚刚返回的那一刻。你会怎样判断接下来该做什么？

## 6.1 为什么需要 Agent Loop？

### 6.1.1 同一个问题，程序可以走几条路？

先从最熟悉的调用方式开始。把用户问题交给模型，取出文本，显示给用户。

```python
response = client.responses.create(model=MODEL, input=question)
print(response.output_text)
```

如果问题是“什么是最高温？”，一段解释通常就够了。现在用户问的是两座城市明天的预报。假设我们没有在输入中提供预报，也没有给这次请求配置查询工具，即使回答里出现了两个温度，程序能指出它们分别来自哪次天气查询吗？

CH05 里我们给模型提供了 `get_forecast(city, days)`。它从今天开始返回连续几天的最高温，因此要取明天的数据，传入的天数是 2。假设程序收到两条请求，执行后返回成都和北京的查询结果。只要第二次模型调用给出有依据的回答，任务就结束了。

现在只改一个条件。第一次模型响应里只有成都的请求。两条路径在第一轮模型输出时就已分开。请沿着表格看它如何改变第二轮输入。

| 时刻 | 首轮请求两城 | 首轮只请求成都 |
|---|---|---|
| 第一次调用后 | 执行成都、北京两次查询 | 执行一次成都查询 |
| 第二次调用前 | 上下文有两地数据 | 上下文只有成都数据 |
| 第二次模型输出 | 返回比较结果 | 请求查询北京 |
| 程序接下来要做的事 | 核对回答 | 执行北京查询，继续请求模型 |

最后一行揭示了固定写两次调用的局限。两条路径都正常返回了第二份响应，右边的任务却还差一座城市。

### 6.1.2 什么时候固定工作流更简单？

假设产品界面上只有两个城市选择框和一个日期选择框，点击按钮永远比较两地温度。用户已经填好成都、北京和明天，查询方式也固定。把这条路径交给 Python 就可以了。

```python
def compare_tomorrow(city_a, city_b, get_forecast):
    # 本例假设两个查询均成功，且使用同一日期口径与摄氏度
    a = get_forecast(city_a, 2)["high_c"][1]
    b = get_forecast(city_b, 2)["high_c"][1]
    return a, b, a - b
```

按成都、北京的顺序传入，固定数据得到 `(21, 16, 5)`。最后一个数为正，表示第一座城市更热。如果用户交换城市顺序，程序得到 `(16, 21, -5)`。即使增加失败分支、重试两次、用模型润色回答，开发者仍然可以事先写出每个分支下一步做什么。这就是固定工作流。

换到聊天界面，用户可能只说“那北京呢？”，也可能已经给了坐标，只想补查某天的预报。如果每一种输入都由代码指定动作，开发者要维护的组合就多了。另一种分工是把需求、可用工具和已有结果交给模型，让它选择下一步请求什么。程序检查动作能否执行，并决定是否允许继续。

| 设计问题 | 固定工作流 | 本章的 Agent |
|---|---|---|
| 查询顺序由谁安排 | 开发者写入流程 | 模型结合当前输入提出下一步 |
| 谁检查参数、执行函数 | 应用程序 | 应用程序 |
| 遇到北京超时怎么办 | 按预先写好的分支处理 | 把失败反馈给模型，控制器限制后续尝试 |
| 最适合验证什么 | 各预设分支的结果 | 每次动作的依据、反馈和停止原因 |

Function Calling 解决模型与程序如何交换调用请求和结果。两种设计都可以使用这个接口。区别要看**新信息出现之后，谁决定下一步动作**。这个划分与 [Anthropic 对工作流和 Agent 的讨论](https://www.anthropic.com/research/building-effective-agents)一致。

### 6.1.3 给程序加上 while 就是 Agent 吗？

先读下面几行。`pending` 里保存还没查过的城市。

```python
pending = ["成都", "北京"]
while pending:
    city = pending.pop(0)
    print("下一步查询", city)
```

把成都的查询结果改为“超时”，第二次仍然会取出北京。每一步要做的事情已经排好，`while` 只是重复处理队列。

如果让模型在收到超时结果后选择补查成都、继续查北京，或者先说明当前的信息缺口，程序事先只知道要怎样处理每一类输出。实际执行顺序要等反馈出现以后才确定。这种安排能适应更多输入，也可能多花几次请求，甚至过早结束。接下来的重点就是让这种变化可以被观察、验证和限制。

## 6.2 Agent 是如何思考、行动并获得反馈的？

### 6.2.1 从一句“成都明天热吗”开始

上一节的 `get_forecast` 可以直接接收城市名。为了看清动作之间的依赖，这里暂时把它拆成三个能力。定位工具接收城市，时间工具接收时区，天气工具要求提供坐标和日期。假设当地今天是 2026 年 12 月 28 日，以下数据均为课堂示例。

| 本轮开始时已知 | 模型选择的动作 | 程序执行后新增的信息 |
|---|---|---|
| 城市为成都 | `get_location("成都")` | 纬度 30.67、经度 104.06、时区 Asia/Shanghai |
| 时区已知 | `get_current_time("Asia/Shanghai")` | 当地日期为 12 月 28 日 |
| 坐标与当地日期已知 | 请求查询 12 月 29 日的预报 | 当天最高温 21℃ |
| 已有目标日温度 | 给出回答 | 用户收到带日期和单位的说明 |

为什么第三轮填 12 月 29 日？第二轮已经查到当地是 12 月 28 日。用 Python 把当地日期向后推一天，就得到了工具需要的绝对日期。

```python
from datetime import date, timedelta

local_day = date.fromisoformat("2026-12-28")
target_day = local_day + timedelta(days=1)
print(target_day.isoformat())  # 2026-12-29
```

日期计算也可以由程序完成，再把目标日期放进下一轮输入。这里要追踪的是**下一个动作使用了上一步的哪一份结果**。如果用户一开始就明确说了 12 月 29 日，并给出经纬度，按本例工具约定，模型可以直接请求预报。

### 6.2.2 Decision、Action 和 Observation 分别在哪里？

把第一轮放慢一点。用户说了“成都”，程序里还没有它的坐标。模型根据工具定义，提出一个定位请求。

```json
{
  "type": "function_call",
  "call_id": "call_L",
  "name": "get_location",
  "arguments": "{\"city\":\"成都\"}"
}
```

这是我们能从响应中观察到的 **Decision（决策）**。此时日志只能证明模型请求定位，无法证明定位已经成功。

应用程序接下来检查名称、解析参数、执行本地函数。这是 **Action（行动）**。借用 CH05 的执行器，核心调用只有一行。

```python
result = execute_tool(call)
```

如果执行成功，程序会拿到一条 **Observation（观察结果）**。

```python
{
    "ok": True,
    "data": {
        "city": "成都",
        "latitude": 30.67,
        "longitude": 104.06,
        "timezone": "Asia/Shanghai"
    }
}
```

把结果绑定到 `call_L`，和原始调用记录一起交回模型。下一次请求才有了查询当地时间的依据。

```mermaid
sequenceDiagram
    participant M as 模型
    participant P as 控制程序
    participant T as 定位工具
    M-->>P: Decision，提出定位成都的请求
    P->>T: Action，校验后执行定位
    T-->>P: Observation，返回坐标和时区
    P->>M: 追加原始调用与关联结果，发起下一次请求
    M-->>P: 根据时区请求当地时间
```

🧪 **把定位结果换成超时。** 模型提出的动作没变，程序也确实执行过定位。此时能确认的是“本次定位没有取得结果”。如果下一条请求仍然填写了一组坐标，就要追问这些坐标来自哪条有效记录。不能因为执行过定位，就把依赖标成已满足。

### 6.2.3 ReAct 中的反馈怎样改变后续动作？

[ReAct 论文](https://arxiv.org/abs/2210.03629)讨论了如何交替进行推理与行动，使外部环境返回的信息可以影响后续计划。程序调试时，我们可以从可见的请求、执行结果和下一步动作入手。它们能说明程序向模型提供了什么，以及随后模型提出了什么，无法还原模型内部的完整推理过程。

以北京为例，假设成都已经查完。下面的代码模拟一条明确的选择规则，帮助我们做一个对照。

```python
def choose_next(highs):
    # 这里已知成都查询成功，只改变北京的反馈
    if "北京" not in highs:
        return "请求查询北京"
    return "提出两城温度比较结果"

print(choose_next({"成都": 21}))
print(choose_next({"成都": 21, "北京": 16}))
```

第一次输入只有成都，程序选择补查北京。第二次已经有两城数据，可以组织回答。若两次都传入相同的旧字典，哪怕后台已经查到了北京，第一条分支仍会被重复选中。

这里的 `choose_next` 是为了观察差异而写的固定规则。真实模型的输出会有变化。要验证你的循环是否正确，先让模型这一侧可控，再仔细检查每轮到底传了什么。下一节回到按城市查询两天预报的简化工具，先把循环本身跑起来。

> [!TIP]
> 复现下一节时，保留 6.3.4–6.3.6 的工具、循环和模拟函数，用 6.3.7 生成三轮记录。6.3.9 的浅拷贝对照是独立例子，会重置 `trace`。进入 6.3.10 前重新运行 6.3.7，再做删项测试。6.3.1 的伪代码和单行分支片段用于阅读，不要逐块串行运行。

## 6.3 如何从零实现一个 Agent Loop？

在 CH05 中，我们已经实现了一次完整的工具调用流程。程序能够接收模型提出的函数调用请求，执行对应的 Python 函数，再将结果返回给模型。

回顾一下当时的核心代码。

```python
# 第一次调用模型
response_1 = client.responses.create(
    model=MODEL,
    input=input_list,
    tools=tools
)

# 执行工具，获得执行结果
tool_outputs = execute_tools(response_1)

# 更新上下文
next_input = [
    *input_list,
    *response_1.output,
    *tool_outputs
]

# 第二次调用模型
response_2 = client.responses.create(
    model=MODEL,
    input=next_input,
    tools=tools
)

return parse_response(response_2)
```

为了突出控制流程，这里将上一章的工具读取、执行和结果转换合并到了 `execute_tools()` 中。

假设用户提出下面的问题。

> 比较成都和北京明天的最高温。

第一次模型调用返回了成都的天气查询请求，程序执行工具，获得成都明天的最高温为 21℃。

随后，第二次模型调用返回了下面的内容。

```json
{
  "type": "function_call",
  "call_id": "call_B",
  "name": "get_forecast",
  "arguments": "{\"city\":\"北京\",\"days\":2}"
}
```

如果程序执行到最后一行：

```python
return parse_response(response_2)
```

它就会将北京的工具调用请求返回给上层，随后结束运行。

此时，成都的天气已经查询完成，北京的天气还没有开始查询，用户想要的两城温度比较自然也没有完成。

我们当然可以继续往下写。

```python
# 执行第二次模型提出的工具调用
tool_outputs_2 = execute_tools(response_2)

next_input_2 = [
    *next_input,
    *response_2.output,
    *tool_outputs_2
]

# 第三次调用模型
response_3 = client.responses.create(
    model=MODEL,
    input=next_input_2,
    tools=tools
)
```

假如第三次模型调用仍然要求使用工具，我们还需要继续编写第四次调用。

观察这几段代码，你会发现，每次重复的操作几乎完全相同。

| 操作 | 第一次执行 | 第二次执行 |
|---|---|---|
| 调用模型 | 使用用户原始输入 | 使用更新后的上下文 |
| 读取响应 | `response_1` | `response_2` |
| 执行工具 | 查询成都 | 查询北京 |
| 获取结果 | 成都天气 | 北京天气 |
| 更新上下文 | 追加成都调用与结果 | 追加北京调用与结果 |

真正发生变化的是每次模型调用所获得的上下文，以及模型根据这些信息提出的下一步动作。

既然处理过程相同，我们就可以把它提取出来，让程序反复执行。

这就是实现 Agent Loop 的起点。

### 6.3.1 从固定调用次数改造成循环

先不考虑工具执行失败、模型请求超时等异常情况，我们只关注最基本的执行过程。

```python
while True:

    # 调用模型
    response = call_model(context)

    # 判断模型是否请求使用工具
    if has_tool_calls(response):

        # 执行工具
        tool_outputs = execute_tools(response)

        # 更新上下文
        context.extend(response.output)
        context.extend(tool_outputs)

        # 进入下一轮
        continue

    # 模型返回文本，结束本次循环
    return response.output_text
```

这是一段用于说明控制逻辑的伪代码。

和 CH05 相比，我们去掉了 `response_1`、`response_2`、`response_3` 这样的变量命名，统一使用 `response` 表示当前这一轮的模型响应。

每次执行到 `while` 循环开头，程序都会根据最新的上下文重新调用模型。

如果模型提出工具调用请求，程序就执行工具、更新上下文，然后进入下一轮。

如果模型返回普通文本，当前这个简化版本就结束运行。

整个过程如下。

```mermaid
flowchart TD
    A([开始]) --> B[初始化上下文]
    B --> C[调用模型]
    C --> D{是否存在工具调用}

    D -->|是| E[执行工具]
    E --> F[获得工具结果]
    F --> G[将模型输出和工具结果追加到上下文]
    G -->|进入下一轮| C

    D -->|否，返回普通文本| H[返回文本]
    H --> I([结束])

    style C fill:#EAF2FF,stroke:#4776AA,color:#17385C
    style D fill:#FFF2D5,stroke:#B57819,color:#694007
    style G fill:#EAF2FF,stroke:#4776AA,color:#17385C
```

请特别注意图中从“更新上下文”返回“调用模型”的那条箭头。

如果去掉更新上下文的操作，程序虽然仍然可以不断调用模型，但模型每次看到的可能都是完全相同的用户问题。

```python
while True:

    response = call_model(context)

    if has_tool_calls(response):

        execute_tools(response)

        # 忘记更新 context
        continue

    return response.output_text
```

例如，第一次模型请求查询成都，程序成功查到了天气，却没有将查询结果放入下一次模型请求。

第二次模型调用时，模型仍然只看到了：

```text
比较成都和北京明天的最高温。
```

它完全可能再次请求查询成都。

即使本地已经执行了十次天气查询，只要这些结果没有进入模型能够读取的上下文，模型就无法通过这条交互路径获知查询结果。

**Agent Loop 能够持续推进任务的关键，在于上一轮的执行结果可以成为下一轮决策的输入。**

### 6.3.2 每一轮循环究竟包含哪些操作？

在开始编写完整程序之前，我们先约定本章中“轮次”的含义。

假设一次模型调用同时提出了两个工具请求。

```json
[
  {
    "type": "function_call",
    "call_id": "call_A",
    "name": "get_forecast",
    "arguments": "{\"city\":\"成都\",\"days\":2}"
  },
  {
    "type": "function_call",
    "call_id": "call_B",
    "name": "get_forecast",
    "arguments": "{\"city\":\"北京\",\"days\":2}"
  }
]
```

程序接收到响应后，分别执行两个工具，然后将两份结果一起回传给模型。

这应该算一轮还是两轮？

本章采用下面的计数方式。

> [!IMPORTANT]
> 每发起一次模型请求，就记为一次模型调用尝试。一次成功的模型调用及其后续工具处理构成一次循环迭代。同一份模型响应可以包含零个、一个或多个工具调用请求。

按照这个约定，我们就可以区分三个容易混淆的概念。

| 概念 | 表示什么 | 如何计数 |
|---|---|---|
| 模型请求次数 | 程序向模型发起了多少次请求 | 每次发起请求前加 1 |
| 工具调用请求数 | 模型提出了多少次工具请求 | 统计 `function_call` |
| 工具实际执行次数 | 程序真正执行了多少次工具 | 每次实际调用函数时记录 |

🧠 **先预测一下。**

下面两种执行方式，哪一种需要更多的模型调用？

**方式一：同一轮查询两座城市。**

```mermaid
sequenceDiagram
    participant P as Python 程序
    participant M as 大模型
    participant T as 天气工具

    P->>M: 第1轮，比较成都和北京的天气
    M-->>P: 请求查询成都和北京

    P->>T: 查询成都
    T-->>P: 成都明天 21℃
    P->>T: 查询北京
    T-->>P: 北京明天 16℃

    P->>M: 第2轮，回传两份结果
    M-->>P: 成都比北京高 5℃
```

**方式二：分两轮查询两座城市。**

```mermaid
sequenceDiagram
    participant P as Python 程序
    participant M as 大模型
    participant T as 天气工具

    P->>M: 第1轮，比较成都和北京的天气
    M-->>P: 请求查询成都
    P->>T: 查询成都
    T-->>P: 成都明天 21℃

    P->>M: 第2轮，回传成都结果
    M-->>P: 请求查询北京
    P->>T: 查询北京
    T-->>P: 北京明天 16℃

    P->>M: 第3轮，回传北京结果
    M-->>P: 成都比北京高 5℃
```

统计两条执行路径。

| 对比项 | 同轮查询 | 分轮查询 |
|---|---:|---:|
| 模型请求次数 | 2 | 3 |
| 工具调用请求数 | 2 | 2 |
| 工具实际执行次数 | 2 | 2 |
| 获得的天气结果 | 2 | 2 |
| 最终温差 | 5℃ | 5℃ |

两种方式完成了相同的任务，但第二种方式多进行了一次模型调用。

在这个例子中，两座城市的天气查询相互独立，可以在同一轮提出。

如果换成先查询城市坐标，再使用返回的坐标查询天气，那么第二个工具的输入依赖第一个工具的输出，程序就需要在中间增加一次反馈过程，让模型获得坐标之后再决定后续动作。

<u>在工具之间存在数据依赖时，调用顺序会直接影响后续请求能否正确构造。</u>

### 6.3.3 初始化 Agent 的运行状态

现在，我们准备编写一个真正能够运行的 Agent Loop。

先思考一下，程序进入下一轮循环时，需要保留哪些信息？

如果只保存用户的问题：

```python
question = "比较成都和北京明天的最高温。"
```

程序无法知道上一轮发生了什么。

如果只保存最近一次响应：

```python
response = ...
```

下一轮重新给 `response` 赋值之后，前一次的内容就可能无法再通过这个变量获取。

因此，我们需要在循环外部初始化一些变量，让它们在多次循环之间持续存在。

本节先使用三个变量。

```python
# 提供给模型的上下文
context = [
    {
        "role": "user",
        "content": question
    }
]

# 已经发起的模型请求次数
attempts = 0

# 每一轮的执行记录
trace = []
```

这三个变量具有不同的用途。

| 变量 | 保存的内容 | 主要使用者 |
|---|---|---|
| `context` | 用户输入、模型输出、工具结果 | 模型和应用程序 |
| `attempts` | 已发起的模型请求次数 | 循环控制程序 |
| `trace` | 每轮输入、输出和工具执行记录 | 开发者、诊断程序 |

这里需要重点理解 `context` 和 `trace` 的区别。

假设程序已经完成了两次天气查询，我们可能希望在执行记录中保存：

```python
{
    "round": 2,
    "tool_name": "get_forecast",
    "city": "北京",
    "duration_ms": 85,
    "success": True
}
```

其中，`duration_ms` 表示工具执行耗时。

这个信息对开发者分析性能非常有用。但是，当用户只希望比较两座城市的温度时，模型通常无须知道天气接口执行了多少毫秒。

同样，程序需要知道当前已经执行了多少轮，以便判断是否达到上限。这些控制信息也不一定需要全部发送给模型。

```mermaid
flowchart TD
    A[用户输入与工具执行结果]

    A --> B[context 模型上下文]
    A --> C[trace 执行记录]

    D[attempts 请求计数] --> E[循环控制程序]
    B --> F[下一次模型调用]
    C --> G[调试与问题诊断]

    style B fill:#EAF2FF,stroke:#4776AA,color:#17385C
    style C fill:#F1F5F9,stroke:#64748B,color:#334155
    style D fill:#FFF2D5,stroke:#B57819,color:#694007
```

我们在 CH02 学习过上下文管理。当时主要解决的问题是，如何让模型获得之前的对话信息。

现在，Agent 还需要管理一些只有程序自身才会使用的数据。

随着功能继续增加，我们还会保存任务目标、已获得的事实、缺失的信息以及停止原因。这些信息共同构成了 Agent 的运行状态（Agent State）。

本节先保留实现基本循环所必需的变量，下一节再进一步设计任务状态。

### 6.3.4 准备一个可以重复验证的天气工具

为了观察循环本身如何工作，我们继续使用 CH05 的固定天气数据。

本节将模型调用替换成一个本地模拟函数。这样可以精确控制模型在每一轮返回什么，并且可以反复验证同一条执行路径。

先准备天气工具。

```python
import json


def get_forecast(city, days):
    """返回从今天开始连续若干天的最高温。"""

    table = {
        "成都": [18, 21],
        "北京": [13, 16]
    }

    return {
        "city": city,
        "high_c": table[city][:days]
    }
```

调用：

```python
result = get_forecast("成都", 2)

print(result)
```

输出：

```python
{
    "city": "成都",
    "high_c": [18, 21]
}
```

接下来，我们需要一个能够处理模型调用请求的工具执行函数。

```python
def execute(call):

    # 解析模型提供的 JSON 参数
    params = json.loads(call["arguments"])

    # 执行天气查询函数
    data = get_forecast(**params)

    # 构造工具执行结果
    return {
        "type": "function_call_output",
        "call_id": call["call_id"],
        "output": json.dumps(
            {
                "ok": True,
                "data": data
            },
            ensure_ascii=False
        )
    }
```

这个函数保留了 CH05 中最关键的三个操作。

1. 解析调用参数。
2. 执行本地函数。
3. 将执行结果和原始 `call_id` 绑定。

例如，输入下面这条请求。

```python
call = {
    "type": "function_call",
    "call_id": "call_A",
    "name": "get_forecast",
    "arguments": '{"city":"成都","days":2}'
}
```

执行：

```python
result = execute(call)

print(result)
```

得到：

```python
{
    "type": "function_call_output",
    "call_id": "call_A",
    "output": '{"ok": true, "data": {"city": "成都", "high_c": [18, 21]}}'
}
```

> [!NOTE]
> 本节的最小示例只开放一个天气工具，并假定模拟模型提供的名称与参数合法。因此暂时省略工具注册、参数校验和执行异常处理。综合实践中会重新接入 CH05 的完整工具执行器。

### 6.3.5 编写第一个完整的 Agent Loop

现在，我们已经具备了执行工具和构造反馈的能力，可以开始编写循环控制程序。

先约定模型调用函数的接口。

```python
output = model(context)
```

它接收当前上下文，返回本轮的输出项列表。

例如，模型请求调用工具时：

```python
[
    {
        "type": "function_call",
        "call_id": "call_A",
        "name": "get_forecast",
        "arguments": '{"city":"成都","days":2}'
    }
]
```

模型给出普通回答时：

```python
[
    {
        "type": "message",
        "text": "成都明天最高温为21℃。"
    }
]
```

这里将 SDK 的模型响应简化成了 Python 字典，普通消息直接使用 `text` 字段。真实 Responses API 的消息仍然需要按照 CH04 的方法读取 `content`。

接下来编写完整的循环。

```python
def run_loop(question, model, max_calls=5):

    # 1. 初始化上下文
    context = [
        {
            "role": "user",
            "content": question
        }
    ]

    # 2. 初始化执行记录与请求计数
    trace = []
    attempts = 0

    # 3. 检查是否还允许发起模型请求
    while attempts < max_calls:

        # 4. 在调用模型之前计次
        attempts += 1

        # 保存本轮开始时的上下文
        event = {
            "round": attempts,
            "input": context.copy()
        }

        trace.append(event)

        # 5. 调用模型
        output = model(context.copy())

        # 保存模型的完整输出
        event["output"] = output

        # 6. 提取所有工具调用请求
        calls = [
            item
            for item in output
            if item["type"] == "function_call"
        ]

        # 7. 没有工具请求时，交回文本
        if not calls:
            return "text", output[0]["text"], trace

        # 8. 执行本轮的所有工具请求
        results = [
            execute(call)
            for call in calls
        ]

        event["results"] = results

        # 9. 将模型输出与工具结果追加到上下文
        context.extend(output)
        context.extend(results)

    # 10. 请求次数达到上限
    return "limit", None, trace
```

第一次阅读这段代码时，可以先抓住三个决定程序行为的位置。

#### ① 循环在什么条件下继续？

```python
while attempts < max_calls:
```

这里设置了一个最大模型请求次数，默认值为 5。

程序最初的状态为：

```python
attempts = 0
max_calls = 5
```

第一次进入循环时：

```python
0 < 5
```

条件成立，程序可以发起第一次模型请求。

当已经执行了 5 次模型请求，再次回到循环开头时：

```python
5 < 5
```

条件不成立，程序退出循环。

这个限制保证了当前示例不会无限发起模型请求。至于如何处理失败重试、无效重复等情况，我们将在 6.5 中进一步完善。

#### ② 哪一行代码决定是否执行工具？

```python
calls = [
    item
    for item in output
    if item["type"] == "function_call"
]
```

假设模型返回：

```python
output = [
    {"type": "message", "text": "我先查询天气。"},
    {"type": "function_call", "call_id": "call_A"},
    {"type": "function_call", "call_id": "call_B"}
]
```

为了观察筛选过程，这里省略了调用参数。

执行列表推导式后：

```python
calls = [
    {"type": "function_call", "call_id": "call_A"},
    {"type": "function_call", "call_id": "call_B"}
]
```

随后：

```python
if not calls:
    return "text", output[0]["text"], trace
```

因为 `calls` 中存在两条请求，所以程序不会提前返回，而是继续执行工具。

如果模型只返回一条普通文本消息，那么：

```python
calls = []
```

此时才会进入返回文本的分支。

当前示例限定无工具调用时，模拟模型一定返回一条普通文本消息。对于拒绝、空输出、生成中断等情况，需要使用 CH04 的完整响应读取逻辑。

#### ③ 为什么执行完工具之后没有写 continue？

注意循环的最后两行。

```python
context.extend(output)
context.extend(results)
```

这两行之后，循环体已经执行完毕。

按照 Python `while` 循环的执行规则，程序会自动回到循环开头，重新判断：

```python
attempts < max_calls
```

只要条件仍然成立，就会再次执行模型调用。

因此，这里即使不显式编写 `continue`，也能够进入下一轮。

整个函数只有两个正常返回位置。

```python
# 模型返回文本
return "text", output[0]["text"], trace
```

以及：

```python
# 请求次数达到上限
return "limit", None, trace
```

这里将第一个返回状态命名为 `text`，刻意没有使用 `completed`。

因为此时我们只能确认模型给出了文本，还没有检查用户的任务是否真正完成。

### 6.3.6 构造一个能够根据上下文作出选择的模拟模型

现在，`run_loop()` 已经编写完成，只差一个可以传入的 `model` 函数。

最简单的模拟方式，是提前准备三份响应。

```python
responses = [
    查询成都,
    查询北京,
    返回最终答案
]
```

每次调用时取出下一份。

但是这种模拟方式存在一个问题。

假设我们不小心删除了下面两行代码。

```python
context.extend(output)
context.extend(results)
```

预先准备好的模型仍然会依次返回成都请求、北京请求和最终答案。

从程序的最终输出看，整个任务可能完全正常。

实际上，第二次模型调用根本没有收到成都的天气数据。

为了能够发现这个问题，我们让模拟模型真正读取传入的 `context`，根据其中已经存在的工具结果选择下一步。

先设计它的行为规则。

| 当前上下文中已经获得的信息 | 模拟模型的下一步动作 |
|---|---|
| 用户只说“你好” | 直接回答 |
| 用户要求查询成都，尚无成都数据 | 请求查询成都 |
| 已获得成都数据，还需要北京数据 | 请求查询北京 |
| 查询目标所需的数据已经齐全 | 根据数据生成回答 |

下面是完整实现。

```python
def replay(context):

    # 获取用户原始问题
    question = context[0]["content"]

    # 普通问候，无须调用工具
    if question == "你好":
        return [
            {
                "type": "message",
                "text": "你好！"
            }
        ]

    # 从历史工具结果中提取已知温度
    temps = {}

    for item in context[1:]:

        if item["type"] == "function_call_output":

            data = json.loads(item["output"])["data"]

            city = data["city"]
            tomorrow_temp = data["high_c"][1]

            temps[city] = tomorrow_temp

    # 检查用户要求查询的城市
    for key, city in [
        ("call_A", "成都"),
        ("call_B", "北京")
    ]:

        # 用户提到了该城市，而且尚未获得天气
        if city in question and city not in temps:

            return [
                {
                    "type": "function_call",
                    "call_id": key,
                    "name": "get_forecast",
                    "arguments": json.dumps(
                        {
                            "city": city,
                            "days": 2
                        },
                        ensure_ascii=False
                    )
                }
            ]

    # 需要的天气数据已经齐全
    text = f"成都明天最高温 {temps['成都']}℃"

    if "北京" in question:

        difference = temps["成都"] - temps["北京"]

        text += (
            f"，北京 {temps['北京']}℃，"
            f"成都比北京高 {difference}℃"
        )

    return [
        {
            "type": "message",
            "text": text
        }
    ]
```

这个模拟函数专门服务于本节的三个输入场景：

- 普通问候。
- 查询成都明天的天气。
- 比较成都和北京明天的天气。

它使用固定规则决定查询顺序，并假设工具调用都能成功。示例中的温度也固定为成都高于北京。

真实语言模型如何选择工具和组织回答，可能与这些规则不同。

我们在这里需要验证的是循环控制程序能否正确传递反馈，以及收到不同动作之后能否走向正确的分支。

---

### 6.3.7 逐轮跟踪 Agent Loop 的完整执行过程

现在将前面编写的函数组合起来。

```python
question = "比较成都和北京明天的最高温。"

reason, answer, trace = run_loop(
    question=question,
    model=replay,
    max_calls=5
)

print("停止原因：", reason)
print("最终回答：", answer)
print("模型请求次数：", len(trace))
```

先不要急着看最终结果。

我们从第一轮开始，逐步观察 `context`、`attempts` 和 `trace` 的变化。

#### 第一轮：模型请求查询成都

程序刚进入循环时：

```python
attempts = 0
max_calls = 5
trace = []
```

初始上下文中只有用户的问题。

```python
context = [
    {
        "role": "user",
        "content": "比较成都和北京明天的最高温。"
    }
]
```

循环条件成立。

```python
0 < 5
```

发起请求前，先执行：

```python
attempts += 1
```

此时：

```python
attempts = 1
```

随后调用模拟模型。

```python
output = replay(context.copy())
```

模拟模型遍历上下文，尝试提取已经获得的天气信息。

但是目前还没有任何工具执行结果，因此：

```python
temps = {}
```

接着判断：

```python
"成都" in question
# True

"成都" not in temps
# True
```

两个条件同时成立，于是模拟模型返回：

```python
[
    {
        "type": "function_call",
        "call_id": "call_A",
        "name": "get_forecast",
        "arguments": '{"city": "成都", "days": 2}'
    }
]
```

循环控制程序发现 `calls` 不为空，继续执行工具。

```python
results = [
    execute(call)
    for call in calls
]
```

本地函数得到：

```python
{
    "city": "成都",
    "high_c": [18, 21]
}
```

随后，程序更新上下文。

```python
context.extend(output)
context.extend(results)
```

🔍 **观察第一轮结束后的上下文。**

```python
context = [
    {
        "role": "user",
        "content": "比较成都和北京明天的最高温。"
    },
    {
        "type": "function_call",
        "call_id": "call_A",
        "name": "get_forecast",
        "arguments": '{"city": "成都", "days": 2}'
    },
    {
        "type": "function_call_output",
        "call_id": "call_A",
        "output": '{"ok": true, "data": {"city": "成都", "high_c": [18, 21]}}'
    }
]
```

此时，`context` 中已经有三个元素。

| 下标 | 内容 | 相比上一轮 |
|---:|---|---|
| 0 | 用户原始问题 | 保留 |
| 1 | 成都天气调用请求 | 新增 |
| 2 | 成都天气查询结果 | 新增 |

第一轮执行结束，程序自动回到 `while` 循环开头。

#### 第二轮：模型根据成都的查询结果继续决策

再次判断：

```python
attempts < max_calls

# 1 < 5
# True
```

执行：

```python
attempts += 1

# attempts = 2
```

程序再次调用同一个函数。

```python
output = replay(context.copy())
```

虽然调用的 Python 代码和第一次完全相同，但传入的 `context` 已经发生变化。

这一次，模拟模型可以读取到成都的天气结果。

```python
temps = {
    "成都": 21
}
```

继续执行城市判断。

检查成都时：

```python
"成都" in question
# True

"成都" not in temps
# False
```

成都已经有数据，因此跳过。

检查北京时：

```python
"北京" in question
# True

"北京" not in temps
# True
```

北京仍然缺少数据，于是模拟模型返回：

```python
[
    {
        "type": "function_call",
        "call_id": "call_B",
        "name": "get_forecast",
        "arguments": '{"city": "北京", "days": 2}'
    }
]
```

我们可以把前两次调用中的判断条件并排比较。

| 判断条件 | 第一轮 | 第二轮 |
|---|---|---|
| 用户是否要求查询成都 | 是 | 是 |
| 是否已经获得成都天气 | 否 | 是 |
| 用户是否要求查询北京 | 是 | 是 |
| 是否已经获得北京天气 | 否 | 否 |
| 最终选择的动作 | 查询成都 | 查询北京 |

**第一次工具执行获得的反馈，改变了第二次调用时的判断结果。**

程序接下来执行北京天气查询。

```python
get_forecast(city="北京", days=2)
```

获得：

```python
{
    "city": "北京",
    "high_c": [13, 16]
}
```

再次更新上下文。

```python
context.extend(output)
context.extend(results)
```

此时的上下文中已经包含五个元素。

```text
context
├── [0] 用户问题
├── [1] function_call         call_A  查询成都
├── [2] function_call_output  call_A  成都 [18, 21]
├── [3] function_call         call_B  查询北京
└── [4] function_call_output  call_B  北京 [13, 16]
```

第二轮结束。

注意，虽然现在两座城市的天气数据都已经获得，程序还没有生成最终回答。

#### 第三轮：模型根据已有结果生成回答

第三次进入循环。

```python
attempts += 1

# attempts = 3
```

模型读取整个上下文，提取两份天气数据。

```python
temps = {
    "成都": 21,
    "北京": 16
}
```

再次检查城市。

```python
"成都" not in temps
# False

"北京" not in temps
# False
```

由于需要查询的城市都已经获得天气数据，模拟模型不会再生成新的工具请求。

接下来计算温差。

```python
difference = 21 - 16

# 5
```

最终返回：

```python
[
    {
        "type": "message",
        "text": "成都明天最高温 21℃，北京 16℃，成都比北京高 5℃"
    }
]
```

循环程序提取工具调用请求。

```python
calls = [
    item
    for item in output
    if item["type"] == "function_call"
]
```

得到：

```python
calls = []
```

于是，程序进入下面的分支。

```python
if not calls:
    return "text", output[0]["text"], trace
```

`return` 直接结束整个 `run_loop()` 函数，程序不再进入第四轮。

最终输出：

```text
停止原因： text
最终回答： 成都明天最高温 21℃，北京 16℃，成都比北京高 5℃
模型请求次数： 3
```

### 6.3.8 从整体上观察三轮执行中的状态变化

刚才我们详细跟踪了三轮循环。

现在将整个过程放到同一张图中，重点观察每一轮模型调用之前，上下文中已经具备哪些信息。

```mermaid
flowchart TD
    A["初始上下文<br/>用户问题"] --> B["第 1 轮模型调用"]

    B --> C["请求查询成都"]
    C --> D["工具返回成都天气<br/>18℃、21℃"]

    D --> E["上下文更新为 3 项<br/>用户问题 + 成都请求与结果"]

    E --> F["第 2 轮模型调用"]
    F --> G["请求查询北京"]
    G --> H["工具返回北京天气<br/>13℃、16℃"]

    H --> I["上下文更新为 5 项<br/>增加北京请求与结果"]

    I --> J["第 3 轮模型调用"]
    J --> K["返回文本<br/>成都比北京高 5℃"]
    K --> L([本次循环结束])

    classDef request fill:#EAF2FF,stroke:#4776AA,color:#17385C
    classDef feedback fill:#DBF5EB,stroke:#238064,color:#124D40
    classDef state fill:#FFF2D5,stroke:#B57819,color:#694007

    class B,F,J request
    class D,H feedback
    class A,E,I state
```

我们还可以使用一张表，观察每轮调用模型之前的数据变化。

| 运行状态 | 第 1 轮 | 第 2 轮 | 第 3 轮 |
|---|---|---|---|
| 输入项数量 | 1 | 3 | 5 |
| 已获得成都温度 | — | 21℃ | 21℃ |
| 已获得北京温度 | — | — | 16℃ |
| 模型动作 | 查询成都 | 查询北京 | 生成回答 |
| 本轮工具执行次数 | 1 | 1 | 0 |
| 累计模型请求次数 | 1 | 2 | 3 |
| 是否继续循环 | 是 | 是 | 否 |

观察上表，你会发现一件很有意思的事情。

在整个执行过程中，`run_loop()` 的代码从来没有发生变化。

它也没有写下面这样的业务判断。

```python
if 第一轮:
    查询成都()

elif 第二轮:
    查询北京()

elif 第三轮:
    比较天气()
```

循环控制程序只关心当前收到了什么类型的输出，以及接下来是否需要执行工具。

具体查询哪个城市，由传入的 `model` 函数根据上下文决定。

在本节的本地示例中，这部分选择逻辑由我们编写的 `replay()` 模拟。接入真实语言模型后，模型可以根据用户问题、工具定义和历史反馈生成不同的调用请求。

这就是程序控制逻辑与模型决策逻辑之间的职责分工。

---

### 6.3.9 为什么要保存每一轮的执行记录？

假设你的 Agent 在运行过程中出现了这样一个问题。

```text
第1轮：查询成都
第2轮：查询成都
第3轮：查询成都
第4轮：查询成都
第5轮：查询成都
```

最终程序因为达到最大调用次数而退出。

你会如何定位问题？

可能的原因有很多。

- 模型没有收到上一轮的查询结果。
- 天气工具执行失败。
- 工具结果与调用 ID 关联错误。
- 模型已经获得成都的数据，却仍然重复提出相同请求。
- 程序每轮重新初始化了上下文。

如果我们只保存最后一次模型响应，就很难确定问题最早发生在哪一步。

这也是在 `run_loop()` 中创建 `trace` 的原因。

回到我们的代码。

```python
event = {
    "round": attempts,
    "input": context.copy()
}

trace.append(event)
```

每次调用模型之前，程序都会创建一条新的执行记录。

模型返回后：

```python
event["output"] = output
```

工具执行完成后：

```python
event["results"] = results
```

我们可以通过下面的代码查看本次任务的执行过程。

```python
for event in trace:

    print(f"第 {event['round']} 轮")

    print("输入项数量：", len(event["input"]))

    print("模型输出类型：", [
        item["type"]
        for item in event["output"]
    ])

    print("工具结果数量：", len(event.get("results", [])))

    print("--------------------")
```

输出：

```text
第 1 轮
输入项数量： 1
模型输出类型： ['function_call']
工具结果数量： 1
--------------------
第 2 轮
输入项数量： 3
模型输出类型： ['function_call']
工具结果数量： 1
--------------------
第 3 轮
输入项数量： 5
模型输出类型： ['message']
工具结果数量： 0
--------------------
```

这些记录可以帮助我们还原每一个关键判断发生时的实际条件。

#### 为什么这里使用 context.copy()？

这是一个非常容易被忽略的 Python 实现细节。

假设我们将原来的代码：

```python
event = {
    "round": attempts,
    "input": context.copy()
}
```

改成：

```python
event = {
    "round": attempts,
    "input": context
}
```

这两段代码看起来非常相似。

但第二种写法会让多条执行记录引用同一个列表对象。

我们用一个更小的例子验证。

```python
context = ["用户问题"]

trace = []

# 保存第一次调用时的输入
trace.append(context)

# 修改上下文
context.append("成都查询请求")
context.append("成都查询结果")

# 保存第二次调用时的输入
trace.append(context)

print(trace[0])
print(trace[1])
```

输出：

```python
['用户问题', '成都查询请求', '成都查询结果']

['用户问题', '成都查询请求', '成都查询结果']
```

虽然第一次保存时，列表中只有一个元素，但是后来追加的数据也出现在了第一次的记录里。

原因是两条记录指向同一个列表。

```mermaid
flowchart LR
    A["trace 第 1 条记录"] --> C["同一个 context 列表"]
    B["trace 第 2 条记录"] --> C
    C --> D["用户问题<br/>成都查询请求<br/>成都查询结果"]

    style C fill:#FFF2D5,stroke:#B57819,color:#694007
```

现在改用 `copy()`。

```python
context = ["用户问题"]

trace = []

trace.append(context.copy())

context.append("成都查询请求")
context.append("成都查询结果")

trace.append(context.copy())

print(trace[0])
print(trace[1])
```

输出：

```python
['用户问题']

['用户问题', '成都查询请求', '成都查询结果']
```

这才是我们希望保存的历史记录。

```mermaid
flowchart LR
    A["trace 第 1 条记录"] --> C["列表副本 1"]
    B["trace 第 2 条记录"] --> D["列表副本 2"]

    C --> E["用户问题"]
    D --> F["用户问题<br/>成都查询请求<br/>成都查询结果"]

    style C fill:#EAF2FF,stroke:#4776AA,color:#17385C
    style D fill:#EAF2FF,stroke:#4776AA,color:#17385C
```

> [!WARNING]
> `list.copy()` 创建的是浅拷贝。它能够隔离后续对列表的追加操作，但列表内部的字典仍然共享引用。本节只追加新元素，不修改已有元素，因此浅拷贝足够。如果后续代码会修改历史字典内部的内容，还需要考虑深拷贝或不可变的数据结构。

### 6.3.10 如何验证工具反馈真的进入了下一轮？

现在，我们已经能够通过 `trace` 查看每一轮发生的事情了。

但如果只检查最终回答是否正确，仍然可能漏掉一些实现错误。

例如，模拟模型提前写好了三份固定答案，即使程序忘记传递工具结果，最后也有可能返回正确的温差。

因此，我们可以直接验证相邻两轮之间的数据关系。

在本节采用的完整历史追加策略下，应当满足：

```text
下一轮输入
    = 本轮输入
    + 本轮模型输出
    + 本轮工具执行结果
```

以第一轮和第二轮为例。

```python
expected_input = (
    trace[0]["input"]
    + trace[0]["output"]
    + trace[0]["results"]
)

actual_input = trace[1]["input"]

print(expected_input == actual_input)
```

输出：

```python
True
```

我们可以进一步将其封装成一个检查函数。

```python
def check_feedback(trace):

    # 依次取出相邻的两轮记录
    for prev, curr in zip(trace, trace[1:]):

        expected = (
            prev["input"]
            + prev["output"]
            + prev["results"]
        )

        # 检查上一轮的反馈是否完整进入下一轮
        assert curr["input"] == expected, (
            f"第 {curr['round']} 轮上下文不完整"
        )
```

调用：

```python
check_feedback(trace)
```

如果上下文完整，程序会正常执行结束。

#### 🧪 改变一个条件，观察错误如何暴露

现在我们人为删除第二轮输入中的成都天气结果。

```python
trace[1]["input"].pop()
```

删除之前：

```text
第2轮输入
├── 用户问题
├── 成都查询请求
└── 成都查询结果
```

删除之后：

```text
第2轮输入
├── 用户问题
└── 成都查询请求
```

再次执行：

```python
check_feedback(trace)
```

得到：

```text
AssertionError: 第 2 轮上下文不完整
```

这个检查直接指出了信息在哪两轮之间丢失。

如果将来 Agent 出现重复调用的问题，我们就可以先确认反馈是否已经传递，再进一步检查模型为什么继续提出相同的动作。

需要注意，这个断言适用于本节的完整历史追加方式。当我们以后引入历史摘要、上下文裁剪或者服务端状态管理时，检查方法也要根据实际的上下文构建策略进行调整。

---

### 6.3.11 同一个 Agent Loop 能否执行不同轮次的任务？

现在我们已经实现了循环、工具反馈和执行记录。

接下来保持 `run_loop()` 的代码完全不变，只改变用户输入。

```python
questions = [
    "你好",
    "成都明天的最高温是多少？",
    "比较成都和北京明天的最高温。"
]

for question in questions:

    reason, answer, trace = run_loop(
        question=question,
        model=replay
    )

    print("用户问题：", question)
    print("模型请求次数：", len(trace))
    print("每轮输入项数量：", [
        len(event["input"])
        for event in trace
    ])
    print("最终回答：", answer)

    print("--------------------")
```

运行结果：

```text
用户问题： 你好
模型请求次数： 1
每轮输入项数量： [1]
最终回答： 你好！
--------------------
用户问题： 成都明天的最高温是多少？
模型请求次数： 2
每轮输入项数量： [1, 3]
最终回答： 成都明天最高温 21℃
--------------------
用户问题： 比较成都和北京明天的最高温。
模型请求次数： 3
每轮输入项数量： [1, 3, 5]
最终回答： 成都明天最高温 21℃，北京 16℃，成都比北京高 5℃
--------------------
```

将这三条路径按照轮次排列。

| 用户任务 | 第 1 轮 | 第 2 轮 | 第 3 轮 |
|---|---|---|---|
| 你好 | 返回问候 | — | — |
| 查询成都 | 查询成都 | 返回天气 | — |
| 比较两城 | 查询成都 | 查询北京 | 返回比较结果 |

同一段循环控制代码已经能够处理执行长度不同的任务。

如果把真实模型接入到这个循环中，只要它的响应经过适当转换，符合循环控制程序所约定的输入输出结构，就可以继续复用这里的控制逻辑。

这也为下一章将模型调用层独立封装成组件提供了基础。

### 6.3.12 达到最大轮次时，任务执行到了哪里？

最后，我们再改变一个条件。

仍然查询成都和北京的最高温，但是将最大模型请求次数从 5 改为 2。

```python
reason, answer, trace = run_loop(
    question="比较成都和北京明天的最高温。",
    model=replay,
    max_calls=2
)

print(reason)
print(answer)
print(len(trace))
```

🧠 **先预测一下。**

当程序结束时，成都和北京的天气是否都已经查询成功？用户是否已经获得最终回答？

沿着循环条件重新推演。

| 判断时刻 | `attempts` | `max_calls` | 条件 | 执行动作 |
|---|---:|---:|---|---|
| 第一次进入循环前 | 0 | 2 | `0 < 2` | 调用模型，查询成都 |
| 第二次进入循环前 | 1 | 2 | `1 < 2` | 调用模型，查询北京 |
| 准备第三次调用前 | 2 | 2 | `2 < 2` 不成立 | 退出循环 |

程序执行到：

```python
return "limit", None, trace
```

实际输出：

```text
limit
None
2
```

但是，如果我们打开最后一次执行记录：

```python
print(trace[-1]["results"])
```

仍然可以看到北京的查询结果。

```python
[
    {
        "type": "function_call_output",
        "call_id": "call_B",
        "output": '{"ok": true, "data": {"city": "北京", "high_c": [13, 16]}}'
    }
]
```

这意味着，两座城市的天气都已经查询成功。

程序只是没有剩余的模型请求次数，让模型根据这些数据生成最终回答。

我们可以将两次运行的情况放在一起比较。

| 运行结果 | `max_calls=5` | `max_calls=2` |
|---|---|---|
| 成都天气 | 21℃ | 21℃ |
| 北京天气 | 16℃ | 16℃ |
| 工具实际执行次数 | 2 | 2 |
| 模型实际请求次数 | 3 | 2 |
| 是否获得模型最终回答 | 是 | 否 |
| 循环停止原因 | `text` | `limit` |

这个例子说明，Agent 的运行过程中至少存在三个需要分别判断的状态。

- **工具执行状态**：需要调用的工具是否执行成功？
- **模型响应状态**：模型是否已经给出了回答？
- **用户任务状态**：用户最初提出的目标是否已经实现？

在这个具体场景中，Python 程序已经具备计算温差所需要的全部数据。我们甚至可以直接通过程序计算并生成一份确定性的比较结果。

但是当前 `run_loop()` 的实现没有提供这种降级处理能力，因此它只能返回执行上限状态和已有的执行记录。

反过来，如果模型只获得成都的天气，就提前生成了一段看起来非常自然的回答呢？

```text
成都明天最高温为21℃，天气比较舒适。
```

按照当前的循环逻辑，程序同样会正常退出，并且返回：

```python
reason = "text"
```

这两种情况形成了一个非常有意思的对照。

| 场景 | 数据是否齐全 | 是否获得回答 | 用户的比较任务是否完成 |
|---|---|---|---|
| 查询两城后达到上限 | 是 | 否 | 否 |
| 只查询成都便提前回答 | 否 | 是 | 否 |
| 查询两城并正确比较 | 是 | 是 | 是 |

到这里，我们已经实现了一个能够根据工具反馈持续运行、记录执行过程并受到次数限制的最小 Agent Loop。

接下来还需要解决一个问题。

**程序已经能够判断什么时候退出循环，但它如何判断这次退出意味着任务真正完成了？**

这就需要我们在下一节中进一步设计 Agent State 和任务完成条件。
## 6.4 Agent 如何判断任务是否真正完成？

### 6.4.1 同一句回答，为什么一次通过、一次不通过？

> 成都明天最高温 21℃，北京 16℃，成都比北京高 5℃。

先遮住执行记录，只看这句话。两座城市都有温度，减法也对。现在打开记录，看它分别来自哪次运行。

| 记录 | 工具实际返回的明天最高温 | 最终回答 | 能否确认完成 |
|---|---|---|---|
| 甲 | 成都 21℃、北京 16℃ | 上面这句话 | 可以 |
| 乙 | 只有成都 21℃ | 完全相同 | 不可以，北京缺少依据 |
| 丙 | 成都 21℃、北京 16℃ | 没有，次数已用尽 | 不可以，还没有交付回答 |

乙最容易漏判。假如测试只比较最终字符串，甲和乙都会通过。我们要检查的用户任务包含“查询”和“比较”两个动作，程序需要拿出每座城市的查询依据。**猜对了北京的温度，不能补上缺失的查询结果。**

### 6.4.2 在状态里保存什么？

先把任务写清楚。固定今天为 2026 年 12 月 28 日，成都、北京使用相同的当地日期，温度统一为摄氏度。用户要比较明天两座城市的最高温。

```python
cities = ("成都", "北京")
highs = {}  # 只放已核实的目标日摄氏最高温
known = {}  # 暂存每座城市已确认的坐标
```

为什么不直接统计成功的工具调用次数？假设我们分别完成了成都定位和成都天气查询。两个工具都成功了，仍然没有北京的温度。用城市名做键，就可以直接计算缺少什么。

```python
highs["成都"] = 21
missing = [city for city in cities if city not in highs]
print(missing)  # ['北京']
```

下一轮北京查询超时，保持 `highs` 不变，把错误记入本次执行记录并回传。补查成功后再写入 `highs["北京"] = 16`。这样无需另外维护一张可能过时的缺失列表。

| 事件 | `known` 中的城市 | `highs` 中的温度 | 尚缺温度 |
|---|---|---|---|
| 初始化 | 无 | 无 | 成都、北京 |
| 成都定位成功 | 成都 | 无 | 成都、北京 |
| 成都预报成功 | 成都 | 成都 21℃ | 北京 |
| 北京预报超时 | 成都 | 成都 21℃ | 北京 |
| 北京按城市补查成功 | 成都 | 成都 21℃、北京 16℃ | 无 |

定位和按城市直接查询是两条不同的可选路径。最后一行即使没有北京坐标，按城市查询的工具仍能返回北京预报。

📌 **什么数据可以进入 `highs`？** 本例的固定工具保证从今天起按顺序返回摄氏最高温，所以必须有两项，取 `high_c[1]`。只查一天时，即使工具返回成功，也只能看到今天。若另一个工具显式返回日期与单位，还要检查它们等于目标日期和 `"C"`。

把每天的数据都放进同一个长期运行的字典时，只用城市名会让后一天的查询覆盖前一天。这里每次任务都新建字典，目标日和单位固定，因此可以只用城市名。在跨日期任务中，应把日期也纳入键，并保存单位或先完成换算。

### 6.4.3 把完成条件写成可以独立测试的函数

自然语言里“高五度”“相差 5℃”和“北京低 5℃”都有可能表达正确的比较结果。为了专注于控制逻辑，我们约定天气任务最终返回一段 JSON 文本，用 CH03 的方式把它解析为候选答案。先验证结构化字段，之后可以用固定模板展示给用户。

```python
answer = {
    "date": "2026-12-29",
    "unit": "C",
    "highs": {"成都": 21, "北京": 16},
    "delta": 5
}
```

其中 `delta` 的方向固定为第一座城市减第二座城市。交换目标顺序，差值应该变成 −5。若只有一座城市，答案不需要 `delta`。下面只处理已知的一座或两座不同城市。

```python
DAY = "2026-12-29"  # 本例固定今天为 12 月 28 日，两城均使用当地日期


def evaluate(cities, highs, answer):
    missing = [city for city in cities if city not in highs]
    if missing:
        return "missing_data"
    expected = {"date": DAY, "unit": "C",
                "highs": {city: highs[city] for city in cities}}
    if len(cities) == 2:
        # 差值保留正负号，顺序由任务目标指定
        expected["delta"] = highs[cities[0]] - highs[cities[1]]
    return "completed" if answer == expected else "wrong_answer"
```

函数先核实证据，再计算期望答案。按这份严格的课堂约定，多余或缺失字段都会导致不匹配。它没有尝试判断任意自然语言是否正确，也没有从模型回答中反向补写工具事实。

```python
cities = ("成都", "北京")
both = {"成都": 21, "北京": 16}

print(evaluate(cities, {"成都": 21}, answer))    # missing_data
print(evaluate(cities, both, answer))            # completed

today = {**answer, "highs": {"成都": 18, "北京": 13}}
print(evaluate(cities, both, today))             # wrong_answer
```

🧮 今天 18 减 13 等于 5，明天 21 减 16 也等于 5。第三次调用中，`delta` 和日期标签都对，两城的具体数值却错了。检查整个候选答案，才能发现这个错误。

### 6.4.4 缺少信息时，该问用户还是继续查？

对照下面两句请求。

> 查一下明天的最高温。

> 比较成都和北京明天的最高温。

第一句话如果没有可用历史或默认城市，程序连查询对象都无法确定。第二句已经说清楚了两座城市，北京超时属于工具执行失败。此时继续追问“你想查哪个城市？”不会带来新信息。

| 条件 | 本例的停止标识或动作 | 应向用户说明什么 |
|---|---|---|
| 普通问候得到文字 | `direct` | 直接展示 |
| 天气任务缺少城市 | `clarify` | 请求补充城市，等待回复 |
| 城市明确，工具暂时失败 | 保留成功项，允许有限补查 | 暂不把缺失值当作 0℃ |
| 证据不齐，模型已给答案 | `missing_data` | 说明查到的部分和仍缺的城市 |
| 数据齐全，回答与证据不符 | `wrong_answer` | 不发布错误比较 |
| 两地数据和回答都通过 | `completed` | 展示核实后的结果 |

为方便复现，我们把任务解析结果显式传给控制器。`cities=None` 表示普通问答，`cities=()` 表示天气任务缺少城市，非空元组给出查询目标。即使模型自行猜测城市并提出工具请求，控制器也要在执行前停下，向用户澄清。这个分类由上游提供。控制器无法仅凭一条 `message` 判断它究竟是追问还是最终答案。

前面列出的都是对任务信息的判断。即使任务还没完成，控制程序也可能被迫停止。下一节来处理这种情况。

## 6.5 如何防止 Agent 陷入无限循环？

### 6.5.1 把计数放在请求之前

假设现在最多允许两次模型请求，模型服务一直超时。下面这段简化代码会在第几次超时后退出？

```python
attempts = 0
while attempts < 2:
    try:
        output = model(context)
    except TimeoutError:
        continue
    attempts += 1
```

每次超时都会执行 `continue`，跳过最后一行。下一次判断时 `attempts` 仍然是 0。如果模型永远超时，这个循环不会因为次数达到 2 而退出。把计数提前到 `try` 之前，失败就不会绕开上限。

在后面的完整实现里，`trace` 每条对应一次请求尝试。我们在调用前追加记录，直接用 `len(trace)` 计数，避免两个计数器出现不同结果。

| 本次尝试 | 调用前已建立的记录数 | 请求结果 | 下一步 |
|---:|---:|---|---|
| 1 | 1 | 超时 | 还允许一次重试 |
| 2 | 2 | 再次超时 | 停止，不发第三次请求 |

`max_calls` 限制控制器发起的模型请求。若客户端内部还会自动重试，实际 HTTP 请求次数可能更多。本章离线模拟关闭客户端内部重试。一次模型请求仍可能要求执行多个工具，若要限制实际工具开销，还需另设工具预算。

### 6.5.2 重试时从哪里重新开始？

比较两次看起来相似的超时。

| 发生位置 | 程序已经拿到什么 | 下一次发给模型的内容 |
|---|---|---|
| 模型请求超时 | 没有新的模型输出 | 重用刚才的输入 |
| 北京天气工具超时 | 已有 `call_B` 和一份错误结果 | 追加整批调用记录、成功结果和超时结果 |

第一次模型已经请求了成都和北京，假设成都成功、北京超时。此时上下文有五项。如果第二次请求模型时又遇到网络超时，重试应从五项输入开始。回到最初的一条用户消息，会丢失成都的查询依据。再次执行整批工具，又可能重复查询成都。

本章把模型超时视作可重试错误，连续失败两次就停止。收到一次正常模型响应后，连续失败计数清零。工具超时则作为观察结果回传，允许模型在后续轮次提出补查。未知名称和错误参数需要先修正，原样重放通常不会改善结果。

### 6.5.3 不同的 call_id，可能是同一个动作

模型连续提出下面两条请求。

```python
a = {"call_id": "call_A", "name": "get_forecast",
     "arguments": '{"city":"成都","days":2}'}
c = {"call_id": "call_C", "name": "get_forecast",
     "arguments": '{"days":2, "city":"成都"}'}
```

直接比较 `call_id`，结果不同。直接比较 `arguments`，由于键序和空格变化，结果还是不同。我们希望回答的问题是，在这次固定天气任务中，再执行第二条请求能不能带来新的信息？

在参数已经通过 CH05 校验的前提下，可以先将参数解码，再按固定键序编码。

```python
def signature(call):
    params = json.loads(call["arguments"])
    return (call["name"], json.dumps(params, sort_keys=True, ensure_ascii=False))
```

```python
print(signature(a) == signature(c))  # True
print(signature(a))
# ('get_forecast', '{"city": "成都", "days": 2}')
```

`call_id` 管的是每一次协议配对，`signature` 用来比较动作。假设 A 已成功，再遇到 C，程序可以不执行函数，仍为 `call_C` 返回 `{"ok": false, "error": "duplicate"}`。如果 A 上次超时，程序还没取得结果，就应为有限重试留出机会。

> [!IMPORTANT]
> 只在本次固定日期、固定数据的只读任务中记录成功动作。查询实时价格、跨日刷新天气或执行写入操作时，参数相同并不保证可以复用上次结果。这里的判重规则也不能代替有副作用操作所需的幂等设计。

### 6.5.4 每轮都换参数，任务也可能毫无进展

用户想知道明天的最高温。先查询成都一天，再查询北京一天，两次都成功，两次都只拿到了今天的温度。动作不重复，但距离目标没有更近。

我们给进展一个可以检查的定义。对于这组固定任务，有新的目标日温度，或者得到了后续查询所需的新坐标，都算进展。重复拿到相同数据、仅更换调用 ID、返回错误，均不算进展。仅记录目标城市的坐标。若任务根本不需要定位，应进一步收紧这个条件。

```python
before = (highs.copy(), known.copy())

# 处理本轮的整批调用，按结果更新 highs 和 known

if before == (highs, known):
    stalls += 1
else:
    stalls = 0
```

为什么等整批结束？假设成都已经查过，本轮先收到重复的成都请求 C，随后才是北京请求 B。如果看见 C 就退出，北京永远没有机会执行。

| 本轮请求 | 实际执行 | 本轮结束后已知高温 | 连续无进展批数 |
|---|---|---|---:|
| A 成都 | 成都 | 成都 21℃ | 0 |
| C 重复成都 | 无 | 成都 21℃ | 1 |
| D 重复成都，B 北京 | 北京 | 成都 21℃、北京 16℃ | 0 |

🧪 把最后一行的 B 删除。此时整批没有新增事实，计数从 1 变成 2。如果阈值为 2，程序在第三批结束后停止，保留成都温度。把阈值降到 1，第二批就会停止，上一张表中的北京请求也失去了机会。

**全局请求上限、连续模型失败次数、连续无进展批数分别回答三个问题。** 还允许发几次请求？服务是否持续不可用？已经执行的动作是否推进了任务？本章默认最多 5 次模型请求、连续 2 次模型失败时停止、连续 2 批没有进展时停止。它们都是便于观察边界的教学取值。

### 6.5.5 最后一次请求也要处理完

以 `max_calls=2` 为例。第二次调用前先计次，计数变成 2，这一轮已经被允许发出。收到结果后应先处理它。

- 第二次返回合格答案，直接判定 `completed`。
- 第二次只请求工具，处理完这批工具后再检查能否发起第三次请求。若没有触发其他停止条件，返回 `limit`。
- 第二次恰好是连续第二次模型超时，当场返回 `retry_exhausted`。

上限检查放在下一次请求开始之前，能避免白白丢掉最后一次已返回的答案。耗尽重试和无进展阈值则在对应事件发生时立即处理。多条限制恰好同时满足时，这个先后顺序决定日志中的停止原因。

## 6.6 综合实践：实现一个具备自主决策与受控退出能力的 Agent

### 6.6.1 把最小循环改成可以诊断的循环

6.3 的 `run_loop` 可以告诉我们模型何时给出了文字。现在要求它进一步解释，结果是否足够、为什么没有继续、失败之前已经查到了什么。

先沿主路径读图。特别留意模型超时和工具超时分别从哪里回到循环开头。

```mermaid
flowchart TD
    A([接收任务]) --> B{还有请求次数吗}
    B -->|否| C([达到上限])
    B -->|是| D[记录本轮输入并计次]
    D --> E{模型请求结果}
    E -->|超时| F{连续失败两次吗}
    F -->|是| G([重试耗尽])
    F -->|否，原输入重试| B
    E -->|文本| H[按任务类型核对答案或澄清]
    H --> I([返回判定与已有事实])
    E -->|拒绝、中断或空输出| J([停止并保留原因])
    E -->|工具调用| U{天气任务缺少城市吗}
    U -->|是，暂停执行并澄清| I
    U -->|否| K{本批标识有效吗}
    K -->|否| J
    K -->|是| L[执行或拦截每项，保留成功和错误]
    L --> M[追加原始输出和对应结果]
    M --> N{连续无进展达到阈值吗}
    N -->|是| O([停止无效循环])
    N -->|否，携带反馈| B
    classDef guard fill:#FFF2D5,stroke:#B57819,color:#694007
    classDef halt fill:#FDE8E8,stroke:#B94444,color:#7F2020
    class B,E,F,U,K,N guard
    class C,G,J,O halt
```

控制器需要一个能返回两份数据的 `model(context)`。第一份是便于保存的完整输出项，第二份是给程序判断分支用的分类结果。沿用 CH05 的读取器时，两者可以这样获得。

```python
def model(context):
    response = client.responses.create(model=MODEL, input=context, tools=tools)
    output = [item.model_dump(exclude_unset=True) for item in response.output]
    return output, parse_response(response)
```

这段代码只展示接口衔接。实际客户端需要把可重试的超时异常转换为下面控制器约定的 `TimeoutError`。离线重放时，普通问候返回文本，天气答案使用 6.4 的 JSON 约定。真实模型若要遵守同一约定，还需要明确的输出约束和校验。

### 6.6.2 处理一条动作，分清请求、执行和进展

接下来使用 6.4 的 `DAY`、`evaluate`、6.5 的 `signature`，以及 CH05 的注册表、参数校验、执行和配对函数。保留两种天气工具。`get_forecast` 按城市返回两天数组，`get_weather` 按已确认的坐标返回一条带日期的温度。后者只用于演示先定位再查询的依赖。

| 从 CH05 复用的接口 | 本节使用的约定 |
|---|---|
| `registry.get(name)`、`parse_args(entry, raw)` | 按名称查允许的工具，返回参数和错误码 |
| `execute_tool(call)` | 返回含 `ok` 的数据或错误，按 CH05 规则再次校验 |
| `failure(code)` | 构造 `{"ok": False, "error": code}` |
| `validate_ids(calls)`、`check_pairs(calls, results)` | 执行前拒绝缺失与重复 ID，发送前核实逐项配对 |
| `make_tool_output(key, result)` | 按原始 ID 和序列化结果构造反馈 |

先补齐坐标工具。这里固定目标日为 6.4 定义的 `DAY`，所以调用时只传经纬度，省去 6.2 中独立的时间查询与日期参数。沿用 CH05 的 `location_tool`、`get_location` 与 `check_city`。定位若已注册就直接复用。

```python
def get_weather(latitude, longitude):
    # 只接受已查询到的样例坐标，返回指定教学日期的预报。
    city, temp = {(39.90, 116.41): ("北京", 16), (30.67, 104.06): ("成都", 21)}[latitude, longitude]
    return {"city": city, "date": DAY, "unit": "C", "high": temp}


weather_tool = {
    "type": "function", "name": "get_weather", "strict": True,
    "description": "按坐标查询固定样例日期的最高温。",
    "parameters": {"type": "object", "properties": {
        "latitude": {"type": "number"}, "longitude": {"type": "number"}},
        "required": ["latitude", "longitude"], "additionalProperties": False}
}
if "get_location" not in registry:
    register(registry, location_tool, get_location, check_city)
register(registry, weather_tool, get_weather, lambda params: None)
```

例如，北京定位结果提供 39.90、116.41。把两个值分别放入下一轮的 `latitude`、`longitude`，便可查到目标日北京的 16℃。坐标在字典里没有匹配项时，沿用 CH05 的查找错误处理。

`dispatch` 返回两个值。一份是要反馈给模型的结果，另一份是布尔值 `ran`，标明是否真正进入工具函数。这里用它统计执行次数。下面的样例只注册这三个已知工具，返回值遵循约定的结构。

```python
def dispatch(call, cities, highs, known, seen):
    name = call["name"]
    entry = registry.get(name)
    if not entry:
        return failure("unknown_tool"), False
    params, error = parse_args(entry, call["arguments"])
    if error:
        return failure(error), False

    key = signature(call)
    if key in seen:
        return failure("duplicate"), False
    if name == "get_weather":
        coords = (params["latitude"], params["longitude"])
        if coords not in known.values():
            return failure("need_location"), False

    result = execute_tool(call)
    if result["ok"]:
        seen.add(key)
        data = result["data"]
        city = data["city"]
        if city in (cities or []):
            if name == "get_location":
                known[city] = (data["latitude"], data["longitude"])
            elif name == "get_forecast" and len(data["high_c"]) == 2:
                highs[city] = data["high_c"][1]
            elif name == "get_weather" and data["date"] == DAY and data["unit"] == "C":
                highs[city] = data["high"]
    return result, True
```

例如第一次查询成都成功，`seen` 中加入这次动作的签名，`highs` 写入 21。另一个 ID 再请求同样的查询，函数返回 `duplicate` 和 `False`。控制器仍然为这个新 ID 生成反馈，但不会增加实际工具执行次数。

若北京超时，返回的是 `timeout` 和 `True`。工具确实执行过，却没有成功，因此北京的签名暂时不会加入 `seen`。后续仍允许补查。

这里的依赖检查会读取 `known`。如果要严格要求先从上一轮反馈取得坐标再发起天气请求，还应使用本批开始前的坐标快照。下例按实际执行到该项时的已知信息检查，不能证明模型在提出同批请求时见过前一项结果。练习中把依赖动作分到不同轮，并检查第二轮参数的来源。

### 6.6.3 让所有出口都能说明原因

`stop` 是在 `run` 内部定义的函数。它直接读取本次运行的局部变量，因此无论从哪个分支退出，都能带上尝试次数、已有温度、上下文与日志。这里的 `context` 保留生成下一次请求所需的历史，最后一次回答记录在 `trace` 和返回值中。

```python
def run(question, cities, model, max_calls=5, stall_limit=2):
    context = [{"role": "user", "content": question}]
    trace, highs, known, seen = [], {}, {}, set()
    failures = stalls = executions = 0

    def stop(reason, text=None):
        if trace:
            trace[-1]["stop"] = reason
        return {"reason": reason, "text": text, "highs": highs,
                "attempts": len(trace), "executions": executions,
                "trace": trace, "context": context}

    while len(trace) < max_calls:
        event = {"round": len(trace) + 1, "input": context.copy(), "actions": []}
        trace.append(event)  # 发起模型请求之前就计入一次
        try:
            output, parsed = model(context.copy())
        except TimeoutError:
            failures += 1
            event["event"] = "model_timeout"
            if failures >= 2:
                return stop("retry_exhausted")
            continue

        failures = 0
        event.update(event=parsed["kind"], output=output)
        if cities == () and parsed["kind"] in ("text", "tool_calls"):
            # 上游确认缺少目标城市，即使模型猜了城市也不执行
            return stop("clarify", "请提供要查询的城市。")
        if parsed["kind"] == "text":
            text = parsed["text"]
            if cities is None:
                return stop("direct", text)
            try:
                answer = json.loads(text)
            except ValueError:
                return stop("wrong_answer")
            verdict = evaluate(cities, highs, answer)
            return stop(verdict, text if verdict == "completed" else None)
        if parsed["kind"] != "tool_calls":
            return stop(parsed["kind"])

        calls = parsed["tool_calls"]
        try:
            validate_ids(calls)
        except ValueError:
            return stop("invalid_ids")

        before = (highs.copy(), known.copy())
        results = []
        for call in calls:
            result, ran = dispatch(call, cities, highs, known, seen)
            executions += int(ran)
            event["actions"].append((call["call_id"], ran, result))
            results.append(make_tool_output(call["call_id"], result))
        check_pairs(calls, results)
        context.extend(output)
        context.extend(results)
        stalls = stalls + 1 if before == (highs, known) else 0
        event.update(results=results, highs=highs.copy(), known=known.copy(), stalls=stalls)
        if stalls >= stall_limit:
            return stop("no_progress")
    return stop("limit")
```

🔍 顺着一个超时分支看。第 2 次请求先向 `trace` 写入一条记录，随后才执行 `model`。如果此时超时，程序设置 `event["event"]` 后执行 `continue`。本轮没有新的 `output` 和 `results`，也不会再次进入 `dispatch`。因此下一次请求会用相同的上下文，尝试次数则多 1。

再看执行成功的分支。如果只有一个工具请求，`context.extend(output)` 和 `context.extend(results)` 可能各追加一项。如果本轮还有推理项或说明文字，第一行会追加多项。判断上下文是否完整时要比较实际内容，不要假设每一轮固定增加两项。

### 6.6.4 亲手重放一次工具超时和一次模型超时

保留 CH05 已注册的 `get_forecast` 和上一节定义的控制器。下面给出一条只需预报工具就能运行的路径。先让北京的第一次执行超时，第二次恢复。成都始终使用原来的固定数据。

```python
import json

original = registry["get_forecast"]["fn"]
failed = set()

def forecast_once(city, days):
    if city == "北京" and city not in failed:
        failed.add(city)
        raise TimeoutError
    return original(city, days)

def request(key, city):
    return {"type": "function_call", "name": "get_forecast",
            "call_id": key, "arguments": json.dumps({"city": city, "days": 2})}

A = request("call_A", "成都")
B = request("call_B", "北京")
E = request("call_E", "北京")
sent = []

def preset(context):
    sent.append(context.copy())
    n = len(sent)
    if n == 2:
        raise TimeoutError
    if n in (1, 3):
        batch = [A, B] if n == 1 else [E]
        return batch, {"kind": "tool_calls", "tool_calls": batch}

    text = json.dumps({"date": DAY, "unit": "C",
                       "highs": {"成都": 21, "北京": 16}, "delta": 5})
    return [{"type": "message", "text": text}], {"kind": "text", "text": text}

registry["get_forecast"]["fn"] = forecast_once
try:
    result = run("比较成都和北京明天的最高温。", ("成都", "北京"), preset)
finally:
    registry["get_forecast"]["fn"] = original

print(result["reason"], result["attempts"], result["executions"])
print([len(items) for items in sent])
```

这里选择的是一条固定路径。模型侧第几次返回什么已经预设，工具函数和控制器则实际执行。重复运行前重新初始化 `failed` 和 `sent`。

```text
completed 4 3
[1, 5, 5, 7]
```

🧮 从第一项开始复算。

| 模型尝试 | 输入项数 | 本次发生的事 | 累计工具执行 | 已确认的明日温度 |
|---|---:|---|---:|---|
| 1 | 1 | A 成功，B 超时 | 2 | 成都 21℃ |
| 2 | 5 | 模型请求超时 | 2 | 成都 21℃ |
| 3 | 5 | E 补查北京成功 | 3 | 成都 21℃、北京 16℃ |
| 4 | 7 | 返回正确比较，停止 | 3 | 两地数据不变 |

初始 1 条用户消息，第一批追加 2 条调用和 2 条结果，所以第二次输入有 5 项。模型超时没有新增输出，第三次仍有 5 项。补查北京新增 1 条请求和 1 条结果，第四次就有 7 项。

### 6.6.5 怎样证明模型重试时没有丢掉工具反馈？

即使把 `preset` 里的上下文读取全部删掉，预置的最后一条回答仍然是正确的。为了检验数据有没有真正进入下一次请求，直接核对模拟模型收到的输入。

```python
def verify_feedback(trace, sent):
    assert len(trace) == len(sent)
    for i, event in enumerate(trace):
        assert sent[i] == event["input"]
        if i == 0:
            continue
        prev = trace[i - 1]
        expected = sent[i - 1] + prev.get("output", []) + prev.get("results", [])
        assert sent[i] == expected, f"第 {i + 1} 次输入不完整"

verify_feedback(result["trace"], sent)
assert sent[1] == sent[2]
assert sent[1][-1]["call_id"] == "call_B"
assert json.loads(sent[1][-1]["output"])["error"] == "timeout"
assert sent[3][-1]["call_id"] == "call_E"
```

6.3 的检查假设每个非末轮都有工具结果。现在模型请求也可能超时，所以对不存在的输出与结果使用空列表。程序仍需保留超时事件，才能区分“没有变化是因为正在重试”和“程序忘了追加结果”。

🧪 将 `sent` 中的每个列表复制一份，单独删掉第二次输入的最后一项。再次检查会先在 `sent[i] == event["input"]` 处失败。若同时从日志的输入快照删掉同一项，相邻轮次的比较仍能指出第 2 次输入不完整。

### 6.6.6 用十一种场景验收控制逻辑

把 A 和 B 作为两城的查询请求，C 表示换了 ID 的成都重复请求，E 表示北京补查。默认采用本章限制。最后两列分别统计实际发起的模型请求和真正进入本地工具的次数。

| 场景 | 预期停止原因或关键结果 | 模型 | 工具 |
|---|---|---:|---:|
| 问候 | direct | 1 | 0 |
| 单城 A 后回答 | completed | 2 | 1 |
| A、B 分两轮再回答 | completed | 3 | 2 |
| 先定位北京，再按坐标查明天，最后回答 | completed | 3 | 2 |
| 未提供城市 | clarify | 1 | 0 |
| A 后直接比较两城 | missing_data | 2 | 1 |
| 同批 A、B，北京超时后 E 成功，再回答 | completed | 3 | 3 |
| A 后连续两批重复成都 | no_progress | 3 | 1 |
| 连续两次模型超时 | retry_exhausted | 2 | 0 |
| 上限为 1，首轮请求 A、B | limit，保留两地数据 | 1 | 2 |
| 北京超时，模型超时，补查，再回答 | completed | 4 | 3 |

最后换一个条件，试着独立判断。仍按混合故障的顺序运行，把 `max_calls` 从 5 改成 3。第三次模型尝试会提出补查，工具成功后两城数据都在，程序却没有机会再请求回答。此时应返回 `limit`，保留两份事实。反过来，只要第四次请求被允许并返回合格答案，即使这是最后一次机会，仍然可以判定 `completed`。

现在拿到一次失败记录，可以先找出最后一个有依据的事实，再检查它有没有进入下一次请求，最后核对程序在哪个判断处分支。这样就能分清工具没有取得数据、上下文漏传和模型提前作答。下一章会把目前集中在同一个程序里的模型调用、上下文、工具、状态和控制职责分开，让真实服务与固定样本共用同一套控制逻辑。