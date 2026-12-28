---
title: "Function Calling 的底层交互机制"
chapter: "CH04"
stage: "S02"
importance: "核心"
mastery: "应用"
mastery_goal: "为多个 Python 函数编写工具定义，从模型响应中提取每个调用的名称、参数和 ID，并判断程序接下来是否需要执行工具。"
created_at: "2026-12-28T01:31:32+08:00"
updated_at: "2026-12-28T01:36:46+08:00"
research_refs:
  R007: 1
---
# CH04 Function Calling 的底层交互机制

> 帮我查询成都和北京明天的天气。

上一章，我们已经能从这句话里提取两个城市和一个日期。如果你现在接手这段程序，你会把哪一行代码写在需求解析器后面？

## 4.1 为什么需要 Function Calling？

### 4.1.1 从上一章的返回值继续写

假设 CH03 的解析器得到了这份数据，原话和字段已经核对过了。

```python
request = {
    "cities": ["成都", "北京"],
    "date_text": "明天",
    "task": "weather_query"
}
```

手头的天气接口只接受经纬度。我们先写一个很自然的处理办法。假设开发者已经实现了一个按城市名查询位置的函数。

```python
if request["task"] == "weather_query":
    for city in request["cities"]:
        location = get_location(city=city)
```

第一次循环，`city` 是成都，第二次是北京。是谁决定先查位置？是写下这段 `if` 的开发者。模型只需要把用户需求提取正确。对于步骤固定的任务，这种做法简单，也方便测试。现在用户又问了一句：

> Asia/Shanghai 现在几点？

如果我们的程序还有一个查询当前时间的函数，这次只要把用户给出的时区传进去就可以了。继续沿用前面的办法，我们要扩充 `task` 枚举，给时区安排字段，再补一个分支。以后每加一种能力，开发者还要决定哪些输入走哪个分支。能不能把可用函数的用途和参数告诉模型，让它结合这次对话提出下一步要调用的函数？这就是 **Function Calling（函数调用）** 在这里解决的问题。

### 4.1.2 同一个问题，三种输出分别交给谁？

回到两城天气问题。下面是三种可能的输出，右栏写的是程序拿到它们后可以做的事。

| 输出方式 | 模型给出的内容（简写） | 程序下一步 |
|---|---|---|
| 普通文本 | “你想查成都和北京明天的天气。” | 显示给用户 |
| 结构化回复 | `cities=["成都","北京"]`，`date_text="明天"`，`task="weather_query"` | 读取需求，由业务代码安排查询 |
| 函数调用 | 请求 `get_location(city="成都")` 和 `get_location(city="北京")` | 逐条检查请求，再决定能否执行 |

第三行使用 Python 写法方便阅读，实际传输的是带有名称、参数和标识的结构化数据。三行里都没有明天的最高温度。即使模型直接写出一个温度，我们也不能凭这句话确认它查过预报。

💡 **CH03 的知识可以复用，CH03 的那次 API 请求可以省去。** 函数参数同样可以用 JSON Schema 描述。程序可以把原始问题和函数定义一起发给模型，直接收到调用请求。

### 4.1.3 Tool 和 Function 是什么关系？

在 Python 里，Function 是可以调用的函数。在模型接口中，Tool 是向模型开放的一种能力。应用可以用一个 Python 函数实现某项能力，再用一份描述把它作为函数工具提供给模型。服务商还可能提供其他类型的工具。本章只讨论由自己的程序执行的函数工具。以成都为例，沿着箭头看看数据是怎样到达另一方的。

```mermaid
sequenceDiagram
    participant U as 用户
    participant P as Python 应用
    participant M as 模型服务
    participant F as 定位函数
    U->>P: 帮我查成都明天的天气
    P->>M: 对话和可用函数的定义
    M-->>P: 请求 get_location，城市为成都
    Note over P: CH04 到这里，尚无坐标
    P->>P: 检查名称和参数
    P->>F: 调用本地函数
    F-->>P: 坐标和时区
    P->>M: 带上调用记录及对应结果
    M-->>P: 根据新信息提出下一步请求或回答
```

把程序停在图中的 CH04 分界处。本地函数的第一行代码都还没运行。模型能提出正确的函数名，是因为我们在发出请求时告诉了它有哪些选择。下一节就来准备这份数据。

## 4.2 如何让大模型知道有哪些工具？

### 4.2.1 从 Python 签名推导工具定义

先看我们准备开放的两个函数签名。这里省略实现，`...` 只占位。

```python
def get_location(city: str):
    """根据一个城市的名称查询经纬度和时区。"""
    ...

def get_current_time(timezone: str):
    """获取指定时区的当前日期和时间。"""
    ...
```

在同一份 Python 文件里定义这两个函数，再调用 `client.responses.create`，模型就能发现它们吗？看一下发出的 HTTP 请求就能判断。一个只含 `model` 和 `input` 的请求里，连 `get_location` 这个名字都没有。SDK 不会自动扫描本地定义的函数。

我们先把第一个函数转换成模型能读到的描述。对照签名 `get_location(city: str)`，函数叫 `get_location`，参数叫 `city`，类型是字符串，没有默认值。它一次接收一个城市，所以这里用 `string`。CH03 的 `cities` 数组描述的是整个需求，那一层可以有两个城市。

```python
location_tool = {
    "type": "function",
    "name": "get_location",
    "description": "按一个城市的名称查询经纬度和时区。每次只查一座城市。",
    "parameters": {
        "type": "object",
        "properties": {
            "city": {
                "type": "string",
                "description": "城市名称，例如成都"
            }
        },
        "required": ["city"],
        "additionalProperties": False
    },
    "strict": True
}
```

这里有三个 `type`，它们分别管哪一层？

| 位置 | 值 | 管什么 |
|---|---|---|
| `location_tool["type"]` | `function` | 这项工具采用函数调用协议 |
| `parameters["type"]` | `object` | 一次调用的全部参数组成一个对象 |
| `properties["city"]["type"]` | `string` | 对象里的城市名是一个字符串 |

为什么只有一个参数也要用对象？看一下 `{"city":"成都"}`。键名让程序知道“成都”应该交给哪个形参。以后增加参数，仍然可以通过键名对应，不必猜位置。

`description` 也有两处。外层描述说明什么时候选这个工具，内层描述说明选中它之后该填什么。只写“查询信息”虽然很短，却很难帮助模型区分查位置和查时间。

### 4.2.2 严格模式能挡住哪些错误？

在支持严格模式的模型和请求条件下，`strict=True` 让生成的函数参数遵守受支持的 Schema。这里将所有声明的属性列入 `required`，并用 `additionalProperties=False` 禁止额外键。我们用四组候选参数逐个核对。

| 候选参数 | 符合本例 Schema 吗 | 判断依据 |
|---|---|---|
| `{"city":"成都"}` | 是 | 一个必填字符串 |
| `{"city":["成都","北京"]}` | 否 | 数组不符合字符串类型 |
| `{"city":"成都","days":2}` | 否 | 多了未声明的键 |
| `{"city":"南京"}` | 是 | 南京也是字符串 |

最后一行很重要。假设原话只有成都和北京，南京依然可以通过结构检查。甚至空字符串也符合目前的类型约束。**结构合规、选对城市、已经查到结果，分别需要不同的证据。**

### 4.2.3 增加第二个工具，组装请求

```python
time_tool = {
    "type": "function",
    "name": "get_current_time",
    "description": "已知时区时，查询该时区的当前日期和时间。",
    "parameters": {
        "type": "object",
        "properties": {
            "timezone": {
                "type": "string",
                "description": "时区名称，例如 Asia/Shanghai"
            }
        },
        "required": ["timezone"],
        "additionalProperties": False
    },
    "strict": True
}

tools = [location_tool, time_tool]
```

把 CH02 的追问场景搬过来。假设用户第一次只说了成都，助手还在确认查询范围。

```python
messages = [
    {"role": "user", "content": "帮我查成都明天的天气。"},
    {"role": "assistant", "content": "还要比较其他城市吗？"},
    {"role": "user", "content": "北京也查一下。"}
]

payload = {
    "model": MODEL,
    "input": messages,
    "tools": tools,
    "tool_choice": "auto"
}
response = client.responses.create(**payload)
```

沿用 CH01 已配置的 `client` 和支持函数调用的模型名 `MODEL`。这里的 `**payload` 把字典的键值展开成 SDK 的关键字参数。SDK 再把请求数据编码为 JSON。对照 HTTP 请求体中的两个位置：

```python
import json
import httpx
from openai import OpenAI

# 用本地传输替代网络，只记录请求体，避免输出含凭据的请求头。
body = {}

def capture(request):
    body.update(json.loads(request.content))
    return httpx.Response(200, json={
        "id": "resp_mock", "object": "response",
        "status": "completed", "output": []
    })

with OpenAI(api_key="offline", base_url="https://offline.invalid/v1",
            http_client=httpx.Client(transport=httpx.MockTransport(capture))) as local:
    local.responses.create(**payload)

# body 表示将实际发出的请求体按 JSON 解码后的字典
print(body["input"][-1]["content"])
print([tool["name"] for tool in body["tools"]])
print(body["tools"][1]["parameters"]["required"])
```

```text
北京也查一下。
['get_location', 'get_current_time']
['timezone']
```

只保留最后一句，模型还看得到“北京”，却失去了“也”所承接的城市、日期和任务。保留历史但去掉 `tools`，模型可以理解问题，却没有收到这两个自定义函数的声明。**历史告诉模型用户在说什么，工具定义告诉它本轮可以请求哪些操作。**

现在只把 `input` 换成“Asia/Shanghai 现在几点？”。输入已经提供了时区，一个合理的请求就是 `get_current_time(timezone="Asia/Shanghai")`。它不需要等待定位结果。反过来，若时区必须由定位服务确认，第一轮拿到的定位请求本身并不包含服务返回的时区。

## 4.3 大模型如何选择调用哪个工具？

### 4.3.1 先预测一次，再改变一个条件

假设模型收到的就是上一节的两个工具。我们先站在程序设计者的角度推演合理选择。这里用可见的输入与定义解释判断依据，无法从一次响应还原模型内部的完整计算。

| 用户输入 | 已知信息 | 合理的下一步 |
|---|---|---|
| “时区是什么意思？” | 要解释概念 | 直接回答 |
| “查一下成都的经纬度。” | 城市名称 | 请求 `get_location` |
| “Asia/Shanghai 现在几点？” | 明确的时区 | 请求 `get_current_time` |
| “帮我查明天天气。” | 无历史、无默认城市 | 追问城市 |

为什么输入里出现“时区”有时需要工具，有时可以直接回答？第一行需要概念解释，第三行需要当前时刻。单靠关键词无法区分这两种意图。工具的名称、描述、可用参数和上下文共同为选择提供信息。

再看一个错误请求。用户问“成都现在几点？”，模型给出了 `get_current_time(timezone="成都")`。名称看起来合适，参数甚至是字符串，但这个时间工具要求时区名称。可以把参数描述细化为“使用 Asia/Shanghai 这样的时区名称，不能填城市名”，并在指令中要求缺少时区时先查询位置。描述帮助生成，程序仍需检查实际输入。

### 4.3.2 用 tool_choice 限制选择范围

有时应用已经掌握了足够的信息。例如用户点击了“查询位置”按钮，界面上也填好了成都。此时业务已经决定要查位置。如果还需要模型整理参数，可以把选择范围缩小到该函数。如果连参数都准备好了，应用也可以直接调用本地函数。

```python
forced = {"type": "function", "name": "get_location"}
payload["tool_choice"] = forced
```

`tool_choice` 决定允许模型提出哪些调用。另一个参数 `parallel_tool_calls` 决定是否允许同一轮提出多条调用。把它们放在同一张表里，就能推导数量边界。

| `tool_choice` | 允许同轮多次 | `parallel_tool_calls=False` |
|---|---|---|
| `"none"` | 0 | 0 |
| `"auto"` | 0、1 或多次 | 0 或 1 |
| `"required"` | 至少 1 次 | 恰好 1 次 |
| `forced` | 指定函数恰好 1 次 | 指定函数恰好 1 次 |

表中假设可用工具已声明，模型支持对应配置，服务正常完成生成。拒绝、中断和请求失败单独处理。具体接口约束可查 [OpenAI Function Calling 指南](https://developers.openai.com/api/docs/guides/function-calling/)。使用微调模型时还应留意指南中同轮多次调用对严格模式的限制。

🧮 **为什么第三行右侧恰好是一次？** `required` 给出下限，至少一次。关闭同轮多次调用给出上限，最多一次。两个条件都要满足，只剩一次。换成 `auto`，下限变为零，模型又可以先问一句“你想查哪个城市？”。

### 4.3.3 两个城市一定会收到两条调用吗？

固定用户问题和工具定义，只改变一个开关。下面两份请求都要求使用工具。

```python
base = {
    "model": MODEL,
    "input": "分别查询成都和北京的经纬度。",
    "tools": tools,
    "tool_choice": "required"
}

one = {**base, "parallel_tool_calls": False}
many = {**base, "parallel_tool_calls": True}
```

先考虑 `one`。定位工具每次接收一个城市，这一轮最多提出一次调用。如果只拿到成都请求，程序可以确认北京还没有对应的定位请求。单凭本轮无法完成两个独立的单城查询。

换成 `many`，模型可以在同一份响应中分别提出成都、北京两个请求。也可能只提出一次。即使收到了两次，也可能两次都填了成都。判断覆盖范围需要逐项读取参数。

再把工具设计改为 `get_locations(cities: list[str])`，一次请求可以同时带上两个城市。此时即使关闭同轮多次调用，也能用一条请求表达两地查询。代价是后续程序还要在一次批量结果中区分哪座城市成功、哪座失败。

📌 **城市数、模型响应中的调用数、Python 实际执行次数要分开看。** 开启多调用只放宽了模型输出的限制。应用收到请求后，可以依次处理，也可以在条件允许时并发处理。刚收到响应的那一刻，本地执行次数仍然是零。

如果缺少城市却强制选择定位函数，模型需要生成一个必填的 `city`，可它并没有足够信息填写。开放问答场景可以用 `auto`，并明确告诉模型“缺少城市且上下文无法补足时先追问”。最终走了哪一条路径，还要看模型实际返回了什么。

## 4.4 如何解析大模型返回的工具调用请求？

在 CH01 中，我们已经学会了调用大模型，并通过下面这行代码获取模型的回答。

```python
print(response.output_text)
```

假设现在我们给大模型提供了天气查询工具，然后向它提问：

> 帮我查询成都和北京明天的天气。

程序正常运行，API 请求成功，也没有抛出任何异常。但是，当我们打印 `response.output_text` 时，却得到了一个空字符串。

```python
""
```

大模型没有回答我们吗？实际上，大模型可能已经返回了两条非常重要的信息，只是我们读取响应的方式需要改变。

### 4.4.1 从完整的响应结构开始

假设我们已经在上一节定义好了 `get_location` 工具，它对应的 Python 函数如下。

```python
def get_location(city: str):
    """根据城市名称获取经纬度和时区"""
```

由于天气查询需要经纬度，大模型可以先请求查询两个城市的地理位置，我们向模型发送请求。

```python
response = client.responses.create(
    model=MODEL,
    input="帮我查询成都和北京明天的天气",
    tools=tools,
    tool_choice="auto"
)
```

这一次，先不要读取 `output_text`，我们直接打印完整响应。

```python
print(response.model_dump_json(indent=2))
```

下面是一份用于教学的模拟响应，省略了用量、模型配置等暂时不需要关注的字段。

```json
{
  "id": "resp_001",
  "object": "response",
  "status": "completed",
  "output": [
    {
      "type": "function_call",
      "id": "fc_001",
      "call_id": "call_A",
      "name": "get_location",
      "arguments": "{\"city\":\"成都\"}"
    },
    {
      "type": "function_call",
      "id": "fc_002",
      "call_id": "call_B",
      "name": "get_location",
      "arguments": "{\"city\":\"北京\"}"
    }
  ]
}
```

仔细观察 `output` 字段。它是一个数组，里面包含两个对象。两个对象的 `type` 都是 `function_call`，表示模型提出了两次函数调用请求。我们把这段 JSON 翻译成人能够直接理解的意思。

| 调用 | 函数名称 | 参数 | 调用 ID |
|---|---|---|---|
| 第一次 | `get_location` | 成都 | `call_A` |
| 第二次 | `get_location` | 北京 | `call_B` |

如果用 Python 表达模型希望我们做的事情，大致相当于：

```python
get_location(city="成都")
get_location(city="北京")
```

但请注意，**上面这两行 Python 代码目前还没有执行。**模型服务返回了描述这两次调用的数据，接下来需要我们的程序读取这些数据。

```mermaid
sequenceDiagram
    participant P as Python 程序
    participant M as 大模型服务
    participant F as 本地 Python 函数

    P->>M: 用户问题 + 工具定义
    M-->>P: 一个响应，包含两条 function_call

    Note over P: 读取函数名称、参数和调用 ID
    Note over P,F: 当前尚未执行任何函数

    P-->>F: 后续由程序决定是否执行
```

这就是 Function Calling 中非常重要的一次职责交接。

### 4.4.2 `output` 和 `output_text` 有什么区别？

回忆一下，之前我们让大模型回答普通问题。

> 什么是 Python？

模型可能返回这样的响应结构。

```json
{
  "status": "completed",
  "output": [
    {
      "type": "message",
      "role": "assistant",
      "content": [
        {
          "type": "output_text",
          "text": "Python 是一种高级编程语言。"
        }
      ]
    }
  ]
}
```

如果我们手动读取这段文字，需要经过好几层结构。

```python
response.output[0].content[0].text
```

为了方便开发者，OpenAI Python SDK 提供了一个快捷属性。

```python
response.output_text
```

它会从响应中提取并拼接文本内容。我们可以用一段简化的 Python 代码理解它的工作原理。

```python
def extract_output_text(response):
    texts = []

    for item in response.output:

        # 只处理消息类型
        if item.type == "message":

            for content in item.content:

                # 只提取文本内容
                if content.type == "output_text":
                    texts.append(content.text)

    return "".join(texts)
```

现在，把刚才成都和北京的响应代入这段代码。

第一条输出：

```python
item.type == "function_call"
```

不满足 `message` 的判断条件，跳过。

第二条输出：

```python
item.type == "function_call"
```

同样跳过。

最终：

```python
texts = []

return "".join(texts)
```

得到：

```python
""
```

现在我们就能解释本节开头的现象了。

**`output_text` 为空，只能说明没有提取到文本，无法说明模型没有返回其他内容。**

```mermaid
flowchart TD
    A[response] --> B[output 输出项列表]

    B --> C[message 消息]
    B --> D[function_call 函数调用]
    B --> E[reasoning 等其他输出项]

    C --> F[output_text 文本]
    C --> G[refusal 拒绝]

    F --> H[SDK 的 response.output_text]

    D --> I[函数名称]
    D --> J[函数参数]
    D --> K[调用 ID]
```

两者的区别可以归纳为：

| 属性 | 包含的内容 | 适用场景 |
|---|---|---|
| `response.output` | 响应中的各类输出项 | 需要识别工具调用、消息等不同类型时 |
| `response.output_text` | 从消息中提取的文本 | 只需要读取普通文本回答时 |

从这一章开始，我们编写 Agent 程序时，就需要养成检查完整 `output` 的习惯。

### 4.4.3 拆解一条 Function Call

我们单独取出成都的调用请求：

```json
{
  "type": "function_call",
  "id": "fc_001",
  "call_id": "call_A",
  "name": "get_location",
  "arguments": "{\"city\":\"成都\"}"
}
```

这里有五个字段。

| 字段 | 含义 | 示例 |
|---|---|---|
| `type` | 输出项的类型 | `function_call` |
| `id` | 当前输出项的唯一标识 | `fc_001` |
| `call_id` | 本次函数调用的关联标识 | `call_A` |
| `name` | 请求调用的函数名称 | `get_location` |
| `arguments` | JSON 字符串形式的函数参数 | `{"city":"成都"}` |

其中，最值得深入理解的是 `name`、`arguments` 和 `call_id`。

#### ① name：模型希望调用哪个函数？

假设我们在请求中提供了三个工具。

```python
tools = [
    {
        "type": "function",
        "name": "get_location",
        # 其他定义省略
    },
    {
        "type": "function",
        "name": "get_current_time",
    },
    {
        "type": "function",
        "name": "get_weather",
    }
]
```

现在模型返回：

```json
{
  "name": "get_location"
}
```

意味着它选择了我们提供的 `get_location` 工具。程序可以这样读取：

```python
item = response.output[0]

function_name = item.name

print(function_name)
print(type(function_name))
```

输出：

```text
get_location
<class 'str'>
```

这里有一个容易忽略的细节，Python 中的函数本身是一个对象。

```python
def get_location(city):
    return f"正在查询{city}"
```

下面两个变量有着完全不同的含义。

```python
a = get_location
b = "get_location"
```

```python
print(type(a))
print(type(b))
```

输出：

```text
<class 'function'>
<class 'str'>
```

因此：

```python
a("成都")  # 可以执行
b("成都")  # TypeError
```

模型返回的是字符串 `"get_location"`。我们的程序还需要根据这个字符串找到对应的 Python 函数对象。

```mermaid
flowchart LR
    A["模型返回字符串<br/>get_location"]
    B["程序查找已注册的函数"]
    C["Python 函数对象<br/>get_location"]
    D["执行函数"]

    A --> B --> C --> D
```

这里的查找机制，就是下一章将要学习的 **Tool Registry（工具注册表）**。

#### ② arguments：模型希望传入哪些参数？

再来看这个字段。

```text
"arguments": "{\"city\":\"成都\"}"
```

第一次看到它时，你可能会觉得很奇怪。为什么里面有这么多反斜杠？为什么不直接返回一个 JSON 对象？

```text
"arguments": {
  "city": "成都"
}
```

这涉及 Responses API 对函数调用参数的协议设计。`arguments` 字段采用 JSON 字符串承载参数，因此这里存在两层数据。

**第一层是整个 API 响应。**

```json
{
  "name": "get_location",
  "arguments": "{\"city\":\"成都\"}"
}
```

**第二层是函数参数本身。**

```json
{
  "city": "成都"
}
```

因为第二层 JSON 被放进了第一层 JSON 的字符串中，内部的双引号需要进行转义。

我们用 Python 验证一下。

```python
import json

# 原始 Python 字典
params = {
    "city": "成都"
}

# 将字典转换为 JSON 字符串
arguments = json.dumps(params, ensure_ascii=False)

print(arguments)
print(type(arguments))
```

输出：

```text
{"city": "成都"}
<class 'str'>
```

现在再把这个字符串放入一个响应对象中。

```python
item = {
    "name": "get_location",
    "arguments": arguments
}

print(json.dumps(item, ensure_ascii=False, indent=2))
```

输出：

```json
{
  "name": "get_location",
  "arguments": "{\"city\": \"成都\"}"
}
```

反斜杠就是这样出现的。当 SDK 已经解析了外层 HTTP 响应后，我们读取 `item.arguments`，得到的仍然是一个 Python 字符串。

因此，还需要使用上一章学过的 `json.loads()`。

```python
import json

item = response.output[0]

# 获取模型返回的原始参数
raw_arguments = item.arguments

print(raw_arguments)
print(type(raw_arguments))

# 解析参数
arguments = json.loads(raw_arguments)

print(arguments)
print(type(arguments))

# 获取具体字段
print(arguments["city"])
```

输出：

```text
{"city":"成都"}
<class 'str'>

{'city': '成都'}
<class 'dict'>

成都
```

整个转换过程如下。

```mermaid
flowchart TD
    A["HTTP 响应中的 JSON 数据"]
    B["SDK 解析外层 JSON"]
    C["item.arguments<br/>Python 字符串 str"]
    D["json.loads"]
    E["Python 字典 dict"]
    F["arguments 中的 city 字段<br/>成都"]

    A --> B --> C --> D --> E --> F
```

现在我们已经获得了函数名称和参数。

```python
function_name = "get_location"

arguments = {
    "city": "成都"
}
```

假设后续程序已经找到了正确的函数对象，并且完成了参数校验，就可以利用 Python 的关键字参数解包机制。

```python
get_location(**arguments)
```

它等价于：

```python
get_location(city="成都")
```

这就是模型生成的参数最终能够传递给 Python 函数的原因。

> ⚠️ **解析成功不代表参数可以直接执行。**
>
> 即使 `json.loads()` 成功，程序仍然需要检查函数名称、参数类型、必填字段以及业务有效性。这些检查将在 CH05 中实现。

#### ③ call_id：为什么每次调用都需要一个 ID？

假设用户只查询成都，模型返回：

```json
{
  "name": "get_location",
  "arguments": "{\"city\":\"成都\"}",
  "call_id": "call_A"
}
```

程序执行函数后，获取了成都的经纬度，此时只有一个请求和一个结果，两者之间的关系非常清楚。但如果用户同时查询成都和北京呢？

```json
[
  {
    "name": "get_location",
    "arguments": "{\"city\":\"成都\"}",
    "call_id": "call_A"
  },
  {
    "name": "get_location",
    "arguments": "{\"city\":\"北京\"}",
    "call_id": "call_B"
  }
]
```

两个请求的函数名称完全一样。假设程序并发执行这两个函数，北京的查询先完成，成都的查询后完成。

| 调用 ID | 城市 | 发起顺序 | 完成顺序 |
|---|---|---:|---:|
| `call_A` | 成都 | 1 | 2 |
| `call_B` | 北京 | 2 | 1 |

如果程序按照完成顺序，将第一个结果直接匹配给第一个请求，就会把北京的经纬度当成成都的经纬度。

而使用 `call_id`，就可以准确地建立对应关系。

```mermaid
sequenceDiagram
    participant M as 大模型
    participant P as Python 程序
    participant T as 地理位置工具

    M->>P: call_A 查询成都
    M->>P: call_B 查询北京

    P->>T: 查询成都
    P->>T: 查询北京

    T-->>P: 北京查询完成
    T-->>P: 成都查询完成

    Note over P: 根据原调用 ID 关联结果

    P->>M: call_B 北京的结果
    P->>M: call_A 成都的结果
```

下一章回传工具结果时，我们会构造类似下面的数据。

```json
{
  "type": "function_call_output",
  "call_id": "call_B",
  "output": "{\"latitude\":39.90,\"longitude\":116.41}"
}
```

模型服务就可以通过 `call_B` 确定，这条结果对应之前的北京查询请求。

这里的坐标为教学示例，仅用于说明关联关系。

#### 那么，id 和 call_id 为什么要同时存在？

回到完整响应。

```json
{
  "id": "resp_001",
  "output": [
    {
      "id": "fc_001",
      "type": "function_call",
      "call_id": "call_A",
      "name": "get_location"
    }
  ]
}
```

你会发现，实际上这里有三个 ID。

| 标识 | 标识的对象 | 主要用途 |
|---|---|---|
| `resp_001` | 整个模型响应 | 标识这一次响应 |
| `fc_001` | 响应中的一个输出项 | 标识这个 Function Call 输出项 |
| `call_A` | 一次函数调用 | 关联调用请求与工具执行结果 |

```mermaid
flowchart TD
    A["响应 resp_001"]

    A --> B["输出项 fc_001"]
    A --> C["输出项 fc_002"]

    B --> D["调用 call_A<br/>查询成都"]
    C --> E["调用 call_B<br/>查询北京"]

    D -.关联.-> F["工具结果 call_A"]
    E -.关联.-> G["工具结果 call_B"]
```

📌 **在 Responses API 中，回传函数执行结果时使用的是 `call_id`。**

不要将输出项的 `id` 填入 `call_id` 字段。

### 4.4.4 如何一次性提取所有函数调用？

现在，我们已经理解了一条 Function Call 中的主要字段，可以开始编写解析程序了。先实现一个最简单的版本。

```python
import json

for item in response.output:

    # 只处理函数调用
    if item.type == "function_call":

        name = item.name
        arguments = json.loads(item.arguments)
        call_id = item.call_id

        print("函数名称：", name)
        print("函数参数：", arguments)
        print("调用 ID：", call_id)
        print("--------------------")
```

对于成都和北京的模拟响应，输出为：

```text
函数名称： get_location
函数参数： {'city': '成都'}
调用 ID： call_A
--------------------
函数名称： get_location
函数参数： {'city': '北京'}
调用 ID： call_B
--------------------
```

为了方便后续处理，我们可以将这些调用请求保存到一个列表中。

```python
def extract_tool_calls(response):

    tool_calls = []

    for item in response.output:

        if item.type != "function_call":
            continue

        # 保存每一次独立的调用请求
        tool_calls.append({
            "name": item.name,
            "arguments": item.arguments,
            "call_id": item.call_id
        })

    return tool_calls
```

注意，这个版本暂时保留原始的 `arguments` 字符串，后续由工具执行层统一解析和校验。我们来跟踪一下这段代码的执行过程。

**第一步，初始化列表。**

```python
tool_calls = []
```

**第二步，读取成都的调用请求。**

```python
tool_calls = [
    {
        "name": "get_location",
        "arguments": '{"city":"成都"}',
        "call_id": "call_A"
    }
]
```

**第三步，读取北京的调用请求。**

```python
tool_calls = [
    {
        "name": "get_location",
        "arguments": '{"city":"成都"}',
        "call_id": "call_A"
    },
    {
        "name": "get_location",
        "arguments": '{"city":"北京"}',
        "call_id": "call_B"
    }
]
```

最终：

```python
print(len(tool_calls))
```

输出：

```text
2
```

#### ⚠️ 一个很容易犯的错误

有些开发者为了方便根据函数名称查找调用，会使用字典保存请求。

```python
tool_calls = {}

for item in response.output:

    if item.type == "function_call":

        tool_calls[item.name] = item.arguments
```

看起来很合理，但我们实际推演一下。处理成都后：

```python
{
    "get_location": '{"city":"成都"}'
}
```

处理北京后：

```python
{
    "get_location": '{"city":"北京"}'
}
```

成都的请求消失了。因为两次调用具有相同的函数名称，第二次赋值覆盖了第一次的内容。如果一定要使用字典，应当使用唯一的调用 ID 作为键。

```python
tool_calls[item.call_id] = {
    "name": item.name,
    "arguments": item.arguments
}
```

这也揭示了一个重要的设计原则。

**函数名称标识的是一种能力，调用 ID 标识的是一次具体的调用。**

同一个函数可以在同一轮模型响应中被请求多次。

### 4.4.5 如何判断接下来是否需要执行工具？

到目前为止，我们主要讨论了模型返回工具调用的情况。

但是，在实际使用过程中，模型还可能返回普通回答、要求用户补充信息，或者同时返回文字和工具调用。

先看几个例子。

#### 情况一：模型直接回答

用户：

> 你好。

模型响应：

```json
{
  "status": "completed",
  "output": [
    {
      "type": "message",
      "content": [
        {
          "type": "output_text",
          "text": "你好，有什么可以帮助你的？"
        }
      ]
    }
  ]
}
```

提取结果：

```python
response.output_text
# "你好，有什么可以帮助你的？"

extract_tool_calls(response)
# []
```

此时程序可以直接展示文本。

#### 情况二：模型请求调用工具

用户：

> 查询成都的地理位置。

模型响应：

```json
{
  "status": "completed",
  "output": [
    {
      "type": "function_call",
      "name": "get_location",
      "arguments": "{\"city\":\"成都\"}",
      "call_id": "call_A"
    }
  ]
}
```

提取结果：

```python
response.output_text
# ""

len(extract_tool_calls(response))
# 1
```

此时程序应当将调用请求交给工具执行层检查。

#### 情况三：模型需要用户补充信息

用户：

> 帮我查询明天的天气。

模型可能回答：

> 请问你想查询哪个城市的天气？

此时：

```python
response.output_text
# "请问你想查询哪个城市的天气？"

extract_tool_calls(response)
# []
```

它和普通文本回答在响应结构上可能完全相同。程序可以将这段文字展示给用户，但整个天气查询任务仍然没有完成。

#### 情况四：模型同时返回文本和工具调用

这是编写 Agent 时特别容易遗漏的一种情况。假设收到下面这份模拟响应。

```json
{
  "status": "completed",
  "output": [
    {
      "type": "message",
      "content": [
        {
          "type": "output_text",
          "text": "我先查询两个城市的地理位置。"
        }
      ]
    },
    {
      "type": "function_call",
      "name": "get_location",
      "arguments": "{\"city\":\"成都\"}",
      "call_id": "call_A"
    },
    {
      "type": "function_call",
      "name": "get_location",
      "arguments": "{\"city\":\"北京\"}",
      "call_id": "call_B"
    }
  ]
}
```

如果采用下面的处理逻辑：

```python
if response.output_text:
    return response.output_text

else:
    return extract_tool_calls(response)
```

会发生什么？程序读取到第一段文字：

```text
我先查询两个城市的地理位置。
```

随后直接执行 `return`，函数结束。

后面的两个工具调用请求就永远不会被处理。

从用户视角来看，Agent 告诉自己它要查询天气，然后就没有下文了。

这类问题在开发过程中很难通过普通文本日志发现，因为模型确实返回了文字，程序也没有抛出异常。

**真正的问题发生在响应分流逻辑中。**

我们需要先检查完整的输出，再决定接下来执行什么操作。

### 4.4.6 实现一个具备基本异常处理能力的响应读取器

结合 CH01 学过的响应状态与拒绝处理，我们可以得到下面的判断流程。

```mermaid
flowchart TD
    A[收到模型响应] --> B{响应是否 completed}

    B -->|否| C[暂停工具处理<br/>检查响应状态]
    B -->|是| D[遍历全部 output]

    D --> E[收集文本、拒绝信息和函数调用]

    E --> F{是否存在拒绝}
    F -->|是| G[处理拒绝]
    F -->|否| H{是否存在函数调用}

    H -->|是| I[保留文本和全部调用请求<br/>交给工具执行层检查]
    H -->|否| J{是否存在文本}

    J -->|是| K[展示回答或追问]
    J -->|否| L[处理无有效输出的情况]
```

下面是对应的 Python 实现。

```python
def parse_response(response):

    # 第一步：检查模型响应是否完整
    if response.status != "completed":
        return {
            "kind": "not_completed",
            "status": response.status
        }

    tool_calls = []
    texts = []
    refusals = []

    # 第二步：遍历所有输出项
    for item in response.output:

        # 收集函数调用请求
        if item.type == "function_call":

            tool_calls.append({
                "name": item.name,
                "arguments": item.arguments,
                "call_id": item.call_id
            })

        # 收集文本和拒绝信息
        elif item.type == "message":

            for part in item.content:

                if part.type == "output_text":
                    texts.append(part.text)

                elif part.type == "refusal":
                    refusals.append(part.refusal)

    # 第三步：合并文本
    text = "".join(texts)

    # 第四步：存在拒绝时暂停工具处理
    if refusals:
        return {
            "kind": "refusal",
            "refusals": refusals
        }

    # 第五步：存在工具调用请求
    if tool_calls:
        return {
            "kind": "tool_calls",
            "text": text,
            "tool_calls": tool_calls
        }

    # 第六步：只有普通文本
    if text.strip():
        return {
            "kind": "text",
            "text": text
        }

    # 第七步：没有可处理的内容
    return {
        "kind": "empty"
    }
```

这里的 `kind` 是我们自己设计的分类字段，方便上层程序使用。

遇到拒绝时暂停工具处理，也是这个教学程序采用的保守处理策略。

我们将刚才那份包含文字、成都调用和北京调用的模拟响应传入：

```python
result = parse_response(response)
```

得到：

```python
{
    "kind": "tool_calls",

    "text": "我先查询两个城市的地理位置。",

    "tool_calls": [
        {
            "name": "get_location",
            "arguments": '{"city":"成都"}',
            "call_id": "call_A"
        },
        {
            "name": "get_location",
            "arguments": '{"city":"北京"}',
            "call_id": "call_B"
        }
    ]
}
```

接下来，上层程序就可以依据 `kind` 做出判断。

```python
result = parse_response(response)

if result["kind"] == "tool_calls":

    for call in result["tool_calls"]:

        print("待处理工具：", call["name"])
        print("原始参数：", call["arguments"])
        print("调用 ID：", call["call_id"])

elif result["kind"] == "text":

    print(result["text"])

elif result["kind"] == "refusal":

    print("模型拒绝了请求")

elif result["kind"] == "not_completed":

    print("响应未正常完成")

else:

    print("没有可处理的输出")
```

此时，我们已经将模型服务返回的复杂响应，转换为程序能够直接判断和处理的数据结构。

至于如何根据 `name` 找到真正的 Python 函数，如何校验参数、执行函数、处理异常和回传结果，我们将在 CH05 中继续实现。

### 4.4.7 验证一下你的理解

假设现在有六次模型响应，忽略其他无关字段。其中 A 和 B 分别代表成都、北京的函数调用请求。

| 场景 | 响应状态 | `output` 内容 | 程序处理结果 |
|---|---|---|---|
| ① | completed | 普通文本 | `text` |
| ② | completed | A | `tool_calls`，1 条 |
| ③ | completed | A、B | `tool_calls`，2 条 |
| ④ | completed | 普通文本、A、B | `tool_calls`，2 条，保留文字 |
| ⑤ | completed | 拒绝消息 | `refusal` |
| ⑥ | incomplete | A | `not_completed`，暂停处理 |

重点看最后一种情况。虽然我们能够在响应中看到函数调用请求 A，但是整个响应处于 `incomplete` 状态。因此，按照当前程序的策略，我们不会直接将它交给工具执行层。这说明程序需要区分两个问题：

- 模型返回了哪些数据？
- 当前条件是否允许程序继续处理这些数据？

两者需要分别判断！！！

---

### 本节小结

经过这一节，我们可以把 Function Calling 的底层过程理解为一次结构化的数据交互。

```mermaid
flowchart LR
    A[大语言模型] -->|生成调用请求| B[结构化响应]
    B --> C[Python 响应读取器]
    C --> D[函数名称 name]
    C --> E[函数参数 arguments]
    C --> F[调用标识 call_id]

    D --> G[工具执行层]
    E --> G
    F --> G
```

请记住下面五点。

1. **`response.output`** 包含完整的输出项，需要逐项检查。
2. **`name`** 是函数名称字符串，需要程序找到对应的函数对象。
3. **`arguments`** 是 JSON 字符串，需要解析并校验。
4. **`call_id`** 用于关联每一次调用请求和对应的执行结果。
5. **一次模型响应可以包含零个、一个或多个函数调用请求。**

至此，我们已经能够从模型响应中准确识别它希望程序执行的动作。距离真正执行工具，只差下一章的工具系统了。

## 4.5 综合实践：实现一个工具调用请求读取器

### 4.5.1 把输入、工具和读取器接起来

先把 4.4 的混合样本变成能传给读取器的对象。若把展示用的 JSON 直接交给 `json.loads`，拿到的是字典，需要用 `data["status"]` 取值。我们的读取器用的是 SDK 对象的 `response.status`。可以用 Python 的 `SimpleNamespace` 在本地模拟这种属性访问，生成固定 ID，无须发出线上请求。

```python
import json
from types import SimpleNamespace as Item

def fixed_call(key, name, **params):
    return Item(type="function_call", id="fc_" + key,
                name=name, call_id="call_" + key,
                arguments=json.dumps(params, ensure_ascii=False, separators=(",", ":")))

A = fixed_call("A", "get_location", city="成都")
B = fixed_call("B", "get_location", city="北京")
part = Item(type="output_text", text="我先查询两个城市的地理位置。")
M = Item(type="message", content=[part])
mixed = Item(status="completed", output=[M, A, B])
assert len(parse_response(mixed)["tool_calls"]) == 2
```


假设你在调试一个天气助手。用户说“北京也查一下”，程序却只显示“我先查询两个城市的地理位置。” 你拿到的第一条线索只有这段文字。怎样判断北京是在发出请求时就丢了，还是在读取响应时才丢的？

我们给同一次交互保留三份数据。第一份是发出的请求参数，第二份是 SDK 返回的完整响应，第三份是 `parse_response` 整理后的结果。这样才能逐步定位信息在哪一步消失。

```python
def read_once(client, model, messages, tools):
    payload = {
        "model": model,
        "input": messages,
        "tools": tools,
        "instructions": (
            "查天气时先请求每座目标城市的位置。"
            "没有城市且不能从对话确定时，先询问用户。"
            "已给出时区且只问当前时间时，直接请求该时区的时间。"
        ),
        "tool_choice": "auto",
        "parallel_tool_calls": True
    }
    response = client.responses.create(**payload)
    result = parse_response(response)
    return payload, response, result
```

用 4.2 的 `messages` 和 `tools`，以及 4.4 的 `parse_response`。注意 4.4 演示名称时省略了部分字段，这里要传完整定义。若 CH01 中的客户端调用直接抛出异常，沿用 CH01 的异常处理，此时还没有响应可交给读取器。

```python
payload, response, result = read_once(client, MODEL, messages, tools)

# 先看实际交给客户端的消息
print([m["content"] for m in payload["input"]])

# 再看模型返回的条目，最后核对程序留下的调用
print([item.type for item in response.output])
for item in response.output:
    if item.type == "function_call":
        print("原始请求", item.call_id, item.name, item.arguments)
print(result["kind"])
for call in result.get("tool_calls", []):
    print(call["call_id"], call["name"], call["arguments"])
```

本地重放时，把上面第一行替换为 `payload, response = {"input": messages}, mixed` 和另起一行的 `result = parse_response(response)`。这样跳过 SDK 调用，只检查读取逻辑。预期记录如下。真实模型可能选择不同顺序或先问一句话。

```text
['帮我查成都明天的天气。', '还要比较其他城市吗？', '北京也查一下。']
['message', 'function_call', 'function_call']
原始请求 call_A get_location {"city":"成都"}
原始请求 call_B get_location {"city":"北京"}
tool_calls
call_A get_location {"city":"成都"}
call_B get_location {"city":"北京"}
```

第一行证明我们准备的输入里有两座城市。第二行证明响应中的文字后面还有两条请求。最后两行才能确认读取器分别保留了成都和北京。若怀疑 SDK 实际发送的内容和准备的参数不同，再对照 4.2 的 HTTP 请求体。

### 4.5.2 改变一处数据，定位一次故障

| 检查到的第一处差异 | 可以得出的结论 | 接下来检查哪里 |
|---|---|---|
| 输入只剩“北京也查一下” | 成都和日期没有随历史发出 | CH02 的历史选择 |
| 输入完整，原始输出只有成都 | 本轮没有北京请求 | 核对多调用开关、工具定义和实际参数 |
| 原始两条定位请求分别为成都、北京，读取后只剩北京 | 响应读取时丢了成都 | 查是否用函数名作唯一键 |
| 原始输出有文字和两条调用，结果只有文字 | 读取器漏掉了调用 | 查是否遇到正文就提前返回 |
| 两条都在，界面上还没有天气 | 当前只收到定位请求 | 接下来需要执行工具并回传 |

如果原始的两条定位请求填的都是北京，按名称保存仍会覆盖一条，但成都在模型输出时就已缺失。要判断丢的是哪座城市，必须比较两边的参数。

🧪 再把 A、B 的顺序调换。合理的结果应该先列 `call_B` 和北京，再列 `call_A` 和成都。若第一行依然被标为成都，检查代码是不是用数组下标推断了城市。

### 4.5.3 用固定响应检验分支

模型可能对同一个问题给出不同回复。要检验读取器，先固定返回值，单独改变一个条件。下表的“交接数”只计算允许送去后续检查的请求。

| 情境 | 固定返回内容 | kind | 交接数 |
|---|---|---|---:|
| 问候 | “你好” | text | 0 |
| 查成都 | A | tool_calls | 1 |
| 查两地 | B、A | tool_calls | 2 |
| 指定时区 | 请求时间，参数为 Asia/Shanghai | tool_calls | 1 |
| 缺少城市 | “想查哪个城市？” | text | 0 |
| 混合输出 | 说明文字、A、B | tool_calls | 2 |
| 拒绝 | 消息内容含 refusal | refusal | 0 |
| 生成中断 | incomplete，已有 A | not_completed | 0 |
| 无内容 | completed，空列表 | empty | 0 |

再构造一条防御性测试，先放 A，随后放一条拒绝消息。这个样本只用来测试程序逻辑。按 4.4 的策略，读取器即使已经收集到 A，也要在检查完整条响应后返回 `refusal`。这和遇到第一条函数请求就立刻开始执行有实质区别。

### 4.5.4 换一个函数，检验读取器能否复用

先遮住下面的参考实现。保留 `get_location(city: str)`，把时间工具换成按城市查询连续几天预报的新工具。

```python
def get_forecast(city: str, days: int):
    """查询一个城市从今天开始连续 days 天的预报。"""
    ...
```

任务是为“查询杭州从今天起两天的预报”准备一份含两个函数定义的 `tools`，再读出一条 `call_H` 请求。先想清楚，用户说的“两天”在参数里应当是字符串 `"2"` 还是数字 `2`？

**参考实现**

```python
forecast_tool = {
    "type": "function",
    "name": "get_forecast",
    "description": "按城市名查询从今天起连续若干天的预报。",
    "parameters": {
        "type": "object",
        "properties": {
            "city": {"type": "string", "description": "城市名称"},
            "days": {"type": "integer", "description": "含今天在内的天数"}
        },
        "required": ["city", "days"],
        "additionalProperties": False
    },
    "strict": True
}
practice_tools = [location_tool, forecast_tool]
```

这个练习假设新工具自己处理城市定位，所以它能直接接收城市。`days: int` 对应 JSON Schema 的 `integer`。漏掉 `days` 会违反必填约束，`"2"` 会违反类型约束。至于 `-2`，它是整数，却不符合预报天数的业务含义。

复用 4.5.1 的 `fixed_call`，先调换两座城市的顺序，再换成新的预报请求。两次使用同一个读取器。

```python
pair = Item(status="completed", output=[B, A])
assert [x["call_id"] for x in parse_response(pair)["tool_calls"]] == ["call_B", "call_A"]

H = fixed_call("H", "get_forecast", city="杭州", days=2)
response = Item(status="completed", output=[H])
result = parse_response(response)
assert result["kind"] == "tool_calls"
call, = result["tool_calls"]  # 解包时也检查恰好一条
assert call["name"] == "get_forecast"
assert call["call_id"] == "call_H"
assert json.loads(call["arguments"]) == {"city": "杭州", "days": 2}
```

固定样本里的 `call_H` 由我们指定。若改用真实模型，请给 `client.responses.create` 传入 `tools=practice_tools` 和杭州问题，去掉 4.5.1 中要求先定位的指令。保留实际返回的 ID，不能预设它叫 `call_H`。

为什么不用给读取器增加 `elif item.name == "get_forecast"`？它只需要读懂调用协议。不同函数的名称和参数会变，`function_call` 所提供的字段保持一致。下一章的程序才需要知道哪些名称已注册、每个名称对应哪个函数，以及参数能否交给它。

回到两城天气任务。现在如果你在日志里看到两条 `get_location`，能确定的是程序收到了两个定位请求。还要看到定位结果、目标日期和天气预报，才有依据比较最高温度。
