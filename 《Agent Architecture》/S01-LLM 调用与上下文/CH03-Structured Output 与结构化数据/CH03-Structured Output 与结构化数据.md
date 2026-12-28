---
title: "Structured Output 与结构化数据"
chapter: "CH03"
stage: "S01"
importance: "重要"
mastery: "应用"
mastery_goal: "设计天气请求的 JSON Schema 并用它校验模型输出，提取城市、日期和任务类型，识别格式合规但信息不足的请求。"
created_at: "2026-12-27T18:38:00+08:00"
updated_at: "2026-12-27T18:46:52+08:00"
research_refs:
  R006: 1
---
# CH03 Structured Output 与结构化数据

在 CH02，用户问“那北京呢？”，我们学会了把前文交给模型。假设这次模型完全理解了用户的意思，回复“好的，你想知道明天成都和北京的天气”。

如果下一步要让 Python 程序分别处理两座城市，它从哪里拿到第一个城市？又怎么知道用户要查哪一天？

🎯 本章要把一句话变成一份**可以检查、可以交给下一步处理的需求**。等你完成这一章，面对一份看似正确的结果，你还能够判断应该接着处理、请用户补充，还是回头检查提取过程。

## 3.1 为什么需要结构化输出？

### 3.1.1 同一个意思，程序读起来有多大差别？

先把 CH01 的调用细节放在一边。假设三次调用都成功，用户问的也都是同一句话。

> 帮我查询成都和北京明天的天气。

我们收到三份不同的回答。

```text
① 查询城市：成都、北京
   查询日期：明天

② 用户希望查询成都和北京明天的天气。

③ 查询日期：明天
   查询城市：成都、北京
```

你可以很快指出这三份回答里的城市和日期。我们试着教 Python 读第一份。

```python
def extract_lines(text):
    lines = text.splitlines()
    cities = lines[0].split("：", 1)[1].split("、")
    date_text = lines[1].split("：", 1)[1]
    return cities, date_text

text = "查询城市：成都、北京\n查询日期：明天"
print(extract_lines(text))
```

先按换行符把文本拆成两行。第一行按照中文冒号拆一次，取下标 1，得到“成都、北京”。再按顿号分割，就拿到了两个城市。第二行只需要取冒号右边的“明天”。

```text
(['成都', '北京'], '明天')
```

🔍 现在保持程序不变，只替换回答。

| 输入 | 第一行按冒号切分后 | 程序的结果 |
|---|---|---|
| ① 城市在前 | `["查询城市", "成都、北京"]` | 两座城市和日期均正确 |
| ② 一句自然语言 | `["用户希望查询成都和北京明天的天气。"]` | 访问下标 1 触发 IndexError |
| ③ 日期在前 | `["查询日期", "明天"]` | 城市变成 `["明天"]`，日期变成 `"成都、北京"` |

第三种情况更难排查。程序完整地执行了，城市变量也是列表，日期变量也是字符串。如果只在外面加一个 `try/except`，这次错误就会原样传给后面的程序。

### 3.1.2 改用正则表达式能解决吗？

第三份回答的问题是行的顺序变了。那就按标签找内容，允许城市出现在任意一行。

```python
import re

def read_cities(text):
    match = re.search(r"查询城市[：:]([^\n]+)", text)
    if match is None:
        return None
    return match.group(1).strip().split("、")
```

`[：:]` 允许中文或英文冒号，括号中捕获冒号之后、换行之前的内容。现在第一份和第三份都能读到城市，第二份依然没有“查询城市”这个标签。

如果文本来自固定格式的报表，按标签解析很合适。这里的输出由模型生成，还可能出现“目的地”“成都和北京”“成都，北京”等写法。继续给正则表达式增加分支，程序就得逐个处理这些表达差异。

换个角度。程序真正需要的只有几个确定的值，完全可以先把要读取的字段约定好。

```json
{
  "cities": ["成都", "北京"],
  "date_text": "明天",
  "task": "weather_query"
}
```

此时城市有自己的名字 `cities`，城市之间有明确的元素边界。即使 `date_text` 排在最前面，按键读取仍然可以拿到同一份列表。

### 3.1.3 先想清楚需要提取什么

| 原话 | 程序准备保留的值 | 后续用途 |
|---|---|---|
| 成都和北京 | `["成都", "北京"]` | 知道有几座城市，逐个处理 |
| 明天 | `"明天"` | 保留用户的相对日期，避免提前猜测具体年月日 |
| 帮我查询……天气 | `"weather_query"` | 判断是否进入天气需求处理流程 |

“明天”到底是哪一天，还需要参考时间和时区。本章保留原话。用户没有提供温度，我们也没有接入天气服务，因此这里不会出现气温或降雨量。这里的“结构化”描述的是我们想拿到的数据形状。至于怎样让模型按这个形状生成数据，先等我们弄清楚程序收到的究竟是什么。

## 3.2 从 JSON 到 Python 数据对象

### 3.2.1 屏幕上看起来像字典，就能按键读取吗？

CH01 的 `LLMClient` 会把正常回复放在 `result.text`。假设模型这次已经完全按要求回答。为了重复观察，我们把这段回复保存在一个字符串里。

```python
import json

response_text = '{"cities":["成都","北京"],"date_text":"明天","task":"weather_query"}'
print(response_text)
print(type(response_text))
print(response_text[0])
```

```text
{"cities":["成都","北京"],"date_text":"明天","task":"weather_query"}
<class 'str'>
{
```

最后一行只有一个左大括号。此时 `response_text[0]` 取的是第一个字符。调用 `response_text["cities"]` 会触发 TypeError，因为 Python 还在按照字符串的规则处理下标。

```python
data = json.loads(response_text)
print(type(data))
print(data["cities"])
print(data["cities"][0])
```

```text
<class 'dict'>
['成都', '北京']
成都
```

`json.loads` 先把整段 JSON 文本读成 Python 对象。这里最外层是一对大括号，所以得到字典。再取 `cities`，得到列表。最后取下标 0，才得到“成都”。

```mermaid
flowchart LR
    A[模型回复正文 str] -->|json.loads| B[天气请求 dict]
    B -->|取 cities| C[城市列表 list]
    C -->|取下标 0| D[成都 str]
```

### 3.2.2 同一份数据往返一次

假设用户暂时没有给出日期。下面再加几个演示字段，用来观察不同类型如何转换。这些演示字段不属于天气请求。

```python
sample = {
    "cities": ["成都", "北京"],
    "date_text": None,
    "confirmed": False,
    "count": 2,
    "example": 12.5
}
wire = json.dumps(sample, ensure_ascii=False)
print(wire)
restored = json.loads(wire)
assert restored == sample
```

```json
{"cities": ["成都", "北京"], "date_text": null, "confirmed": false, "count": 2, "example": 12.5}
```

在 Python 里我们写的是 `None` 和 `False`，变成 JSON 文本以后写作 `null` 和 `false`。这里的 `ensure_ascii=False` 让打印出来的中文更易读。默认的 Unicode 转义也能还原原文。

| JSON 中的形式 | Python 默认解析结果 | 本例 |
|---|---|---|
| 对象 | dict | 整份数据 |
| 数组 | list | 城市列表 |
| 字符串 | str | 成都 |
| 数字 | int 或 float | 2、12.5 |
| 布尔值 | bool | False |
| null | None | 尚未指定日期 |

`dumps` 的方向是从 Python 对象到 JSON 文本，`loads` 则把文本读回来。调用 SDK 时，如果参数要求一个对象，直接传字典即可。把字典提前 `dumps` 一次交给本该接收对象的位置，SDK 再做序列化时就可能把它当成一段带转义引号的字符串。

### 3.2.3 别把 HTTP 响应和回复正文混在一起

你可能还记得 CH01 里的 `response.output_text`。既然 SDK 已经解析了 HTTP 响应，为什么还要解析 JSON？

看看一份只保留关键字段的模拟响应。

```json
{
  "status": "completed",
  "output": [{
    "type": "message",
    "role": "assistant",
    "content": [{
      "type": "output_text",
      "text": "{\"cities\":[\"成都\",\"北京\"],\"date_text\":\"明天\",\"task\":\"weather_query\"}"
    }]
  }]
}
```

最外层有 `status` 和 `output`，它们属于模型服务的响应。里面的 `text` 是字符串，这段字符串恰好又写了一份 JSON。外层的反斜杠用于表示字符串内部的引号。SDK 读完外层，你拿到的正文里就只剩正常的引号了。

本章采用 `responses.create` 和手动解析，先沿用 CH01 的状态检查，再把得到的正文交给 `json.loads`。如果换成直接返回已解析对象的接口，需要先看清返回类型，避免把同一层解析两遍。

### 3.2.4 四份回复，哪些会触发解析错误？

下面只观察 `cities`，暂时省略日期和任务。

```python
samples = [
    '{"cities":["成都","北京"]}',
    '```json\n{"cities":["成都","北京"]}\n```',
    '{"cities":["成都","北京",]}',
    '{"cities":"成都、北京"}'
]

for text in samples:
    try:
        value = json.loads(text)
    except json.JSONDecodeError as error:
        print("解析失败", error.lineno, error.colno, error.msg)
        continue
    print("解析成功", type(value["cities"]).__name__)
```

| 样本 | 解析结果 | 程序读到了什么 |
|---|---|---|
| 第一份 | 成功 | 城市列表 |
| 第二份 | 失败 | 正文开头含有 Markdown 代码围栏 |
| 第三份 | 失败 | 数组最后一个逗号后缺少元素 |
| 第四份 | 成功 | 一段字符串 |

第二份回答在聊天窗口里可能特别好看，因为界面把围栏里的内容渲染成了代码。解析器收到的却是包括围栏在内的全部字符。第三份的问题出在数组本身。两种错误都发生在提取字段之前。

第四份顺利解析了，程序却仍然拿不到预期的列表。接下来，我们把字段要求写成一份可以执行检查的规则。

## 3.3 JSON Schema 是如何约束数据结构的？

在上一节中，我们已经学习了如何使用 `json.loads()` 将大模型返回的 JSON 字符串转换成 Python 数据对象。

现在，假设我们正在开发一个天气查询助手。

用户输入：

> 帮我查询成都和北京明天的天气。

我们希望大模型能够提取其中的关键信息，返回下面的数据。

```json
{
  "cities": ["成都", "北京"],
  "date_text": "明天",
  "task": "weather_query"
}
```

Python 程序接收到这份数据之后，就可以非常方便地获取城市、日期和任务类型。

```python
import json

data = json.loads(response_text)

cities = data["cities"]
date_text = data["date_text"]
task = data["task"]

print(cities)
print(date_text)
print(task)
```

输出结果：

```text
['成都', '北京']
明天
weather_query
```

看起来，我们已经解决了自然语言到结构化数据的转换问题。

但是，这里隐藏着一个非常重要的前提。

**大模型每次返回的数据，都能满足我们的程序要求吗？**

---

### 3.3.1 合法的 JSON 为什么仍然可能无法使用？

我们来看下面几种大模型可能返回的结果。

> 📌 本节各反例彼此独立。逐段执行时，请先将对应的 JSON 文本赋给 `response_text`，再执行 `data = json.loads(response_text)`。否则上一段正确的数据会一直留在变量里。只列出单个字段的代码块是 Schema 片段，使用时要放回对应的对象中。

#### 第一种情况：城市字段类型发生变化

```json
{
  "cities": "成都、北京",
  "date_text": "明天",
  "task": "weather_query"
}
```

这是一份合法的 JSON。

但是，我们期望 `cities` 是一个数组，大模型却返回了一个字符串。

假设后续程序需要遍历所有城市。

```python
for city in data["cities"]:
    print(city)
```

我们期望得到：

```text
成都
北京
```

实际却会得到：

```text
成
都
、
北
京
```

为什么？

因为 Python 中的字符串也是可迭代对象。对字符串执行 `for` 循环时，它会逐个字符进行遍历。

⚠️ 更值得注意的是，这段代码甚至不会抛出异常。

如果后面接入了真实的天气查询函数，程序可能会尝试分别查询「成」「都」「、」「北」「京」的天气。

#### 第二种情况：缺少字段

```json
{
  "cities": ["成都", "北京"],
  "task": "weather_query"
}
```

当程序执行：

```python
date_text = data["date_text"]
```

就会抛出异常。

```text
KeyError: 'date_text'
```

#### 第三种情况：字段名称发生变化

```json
{
  "city_list": ["成都", "北京"],
  "date_text": "明天",
  "task": "weather_query"
}
```

对人类来说，`city_list` 和 `cities` 都很容易理解。

但是，程序中使用的是：

```python
cities = data["cities"]
```

因此，这次依然会出现 `KeyError`。

#### 第四种情况：任务类型超出程序支持的范围

```json
{
  "cities": ["成都", "北京"],
  "date_text": "明天",
  "task": "search_weather"
}
```

假设程序是这样处理不同任务的。

```python
if data["task"] == "weather_query":
    print("进入天气查询流程")

elif data["task"] == "other":
    print("进入其他任务流程")

elif data["task"] == "unclear":
    print("需要进一步确认用户意图")
```

由于 `search_weather` 不属于任何一个已定义的任务类型，程序将无法进入预期的处理分支。

#### 🔍 这几个问题有什么共同点？

| 返回结果 | JSON 语法是否合法 | 能否满足程序要求 |
|---|---|---|
| `cities` 是字符串 | ✅ | ❌ |
| 缺少 `date_text` | ✅ | ❌ |
| `cities` 变成 `city_list` | ✅ | ❌ |
| `task` 返回 `search_weather` | ✅ | ❌ |
| 所有字段符合约定 | ✅ | ✅ |

这五份数据都可以被 `json.loads()` 正常解析。

因为 `json.loads()` 负责检查和解析 JSON 语法，它并不知道我们的天气查询程序需要什么样的数据结构。

我们还需要一种机制，能够明确描述：

- 数据中应该包含哪些字段？
- 每个字段应该是什么类型？
- 哪些字段必须存在？
- 哪些字段只能从指定范围中取值？
- 是否允许出现额外字段？

这就是 JSON Schema 要解决的问题。

---

### 3.3.2 什么是 JSON Schema？

JSON Schema 是一种用于描述和校验 JSON 数据结构的规范。

我们可以使用它定义一份数据需要满足的规则，然后让校验程序根据这些规则检查实际数据。

先看一个非常简单的例子。

#### 实际数据

```json
{
  "city": "成都"
}
```

#### 描述这份数据的 JSON Schema

```json
{
  "type": "object",
  "properties": {
    "city": {
      "type": "string"
    }
  },
  "required": ["city"]
}
```

仔细观察这两份 JSON。第一份描述的是具体数据，第二份描述的是数据应该遵守的规则。

| 对比项 | JSON 数据 | JSON Schema |
|---|---|---|
| 表达的内容 | 实际的业务数据 | 数据结构及约束 |
| 示例 | 城市是成都 | 城市必须是字符串 |
| 是否包含具体业务值 | 通常包含 | 通常描述允许的值和结构 |
| 在本例中的来源 | 大模型生成 | 开发者设计 |
| 在程序中的用途 | 提供业务输入 | 检查业务输入是否符合约定 |

校验过程如下。

```mermaid
flowchart TD
    A[开发者定义 JSON Schema] --> C[JSON Schema 校验器]
    B[大模型返回 JSON 数据] --> D[解析 JSON]
    D --> C
    C --> E{是否满足所有约束}
    E -->|是| F[进入业务校验]
    E -->|否| G[返回具体的结构错误]
```

这里有三个参与者。

- **JSON 数据**，等待检查的数据。
- **JSON Schema**，开发者定义的检查规则。
- **Validator（校验器）**，负责执行检查的程序。

JSON Schema 本身也是一份 JSON 文档。

它描述规则，具体执行校验的工作由校验器完成。

接下来，我们从零开始，为天气查询需求设计一份完整的 JSON Schema。

---

### 3.3.3 type：如何约束数据类型？

我们先回到期望得到的数据。

```json
{
  "cities": ["成都", "北京"],
  "date_text": "明天",
  "task": "weather_query"
}
```

设计 JSON Schema 时，可以先从最外层的数据结构开始考虑。

这份数据最外层使用的是一对大括号 `{}`，其中包含多个键值对。

它属于 JSON 中的对象类型。

因此，我们可以写下第一条约束。

```json
{
  "type": "object"
}
```

这里的 `type` 用于指定被校验数据的数据类型。

JSON Schema 常用的数据类型如下。

| JSON Schema 类型 | 含义 | JSON 示例 | 对应的常见 Python 类型 |
|---|---|---|---|
| `object` | 对象 | `{"city": "成都"}` | `dict` |
| `array` | 数组 | `["成都", "北京"]` | `list` |
| `string` | 字符串 | `"成都"` | `str` |
| `integer` | 整数 | `12` | `int` |
| `number` | 数值 | `12.5` | `int`、`float` |
| `boolean` | 布尔值 | `true` | `bool` |
| `null` | 空值 | `null` | `NoneType` |

现在，我们只定义了最外层类型。

```json
{
  "type": "object"
}
```

下面这些数据能否通过校验？

| 待校验数据 | 校验结果 | 原因 |
|---|---|---|
| `{"cities": ["成都"]}` | ✅ | 属于对象 |
| `{"name": "张三"}` | ✅ | 属于对象 |
| `{}` | ✅ | 空对象也是对象 |
| `["成都", "北京"]` | ❌ | 属于数组 |
| `"成都"` | ❌ | 属于字符串 |
| `123` | ❌ | 属于数值 |

你会发现，即使传入下面这份与天气查询毫无关系的数据：

```json
{
  "name": "张三"
}
```

依然可以通过校验。

因为我们目前只告诉校验器，最外层必须是一个对象，还没有规定对象内部应该包含什么字段。

接下来就需要使用 `properties`。

---

### 3.3.4 properties：如何定义对象中的字段？

我们希望天气查询需求包含三个字段。

| 字段名称 | 数据类型 | 业务含义 |
|---|---|---|
| `cities` | array | 需要查询的城市列表 |
| `date_text` | string | 用户描述的查询日期 |
| `task` | string | 用户希望执行的任务类型 |

为了便于逐步理解，暂时假设用户一定会提供日期。

我们在原来的 Schema 中增加 `properties`。

```json
{
  "type": "object",
  "properties": {
    "cities": {
      "type": "array"
    },
    "date_text": {
      "type": "string"
    },
    "task": {
      "type": "string"
    }
  }
}
```

`properties` 本身是一个对象。

它的每个键对应一个字段名称，每个值则是描述这个字段的 Schema。

例如：

```json
"date_text": {
  "type": "string"
}
```

表示当数据中出现 `date_text` 字段时，它的值必须是字符串。

#### 看看校验器如何检查数据

假设输入：

```json
{
  "cities": ["成都", "北京"],
  "date_text": 20261228,
  "task": "weather_query"
}
```

校验器会根据 Schema 中的字段规则进行检查。

| 检查对象 | 期望类型 | 实际类型 | 结果 |
|---|---|---|---|
| 最外层数据 | object | object | ✅ |
| `cities` | array | array | ✅ |
| `date_text` | string | integer | ❌ |
| `task` | string | string | ✅ |

由于 `date_text` 的实际值是一个数字，整份数据无法通过校验。

#### 🧠 如果传入一个空对象呢？

```json
{}
```

按照目前的 Schema，这个空对象能够通过校验吗？

答案是：

**可以。**

这是初学 JSON Schema 时非常容易产生误解的地方。

`properties` 定义了字段出现时应该满足哪些约束，但它并没有要求这些字段必须出现。

如果要强制字段存在，还需要使用后面将要学习的 `required`。

---

### 3.3.5 items：如何约束数组中的每一个元素？

我们已经规定：

```json
"cities": {
  "type": "array"
}
```

那么，下面四个数组能否通过当前的类型校验？

```json
["成都", "北京"]
```

```json
[123, 456]
```

```json
["成都", 123, true]
```

```json
[
  {"name": "成都"},
  {"name": "北京"}
]
```

答案是全部可以，因为它们都属于数组。但是，我们希望数组中的每一个元素都是表示城市名称的字符串。因此，需要进一步定义数组元素的类型。

```json
"cities": {
  "type": "array",
  "items": {
    "type": "string"
  }
}
```

现在，我们对 `cities` 字段施加了两层约束。

```mermaid
flowchart TD
    A[cities 字段] --> B{是否为数组}
    B -->|否| C[类型错误]
    B -->|是| D[检查数组中的每一个元素]
    D --> E{所有元素是否均为字符串}
    E -->|否| F[元素类型错误]
    E -->|是| G[通过当前约束]
```

假设模型返回：

```json
{
  "cities": ["成都", 42, "北京"]
}
```

校验时可以将它理解为以下过程。

| 检查位置 | 实际数据 | 期望类型 | 结果 |
|---|---|---|---|
| `cities` | `["成都", 42, "北京"]` | array | ✅ |
| `cities[0]` | `"成都"` | string | ✅ |
| `cities[1]` | `42` | string | ❌ |
| `cities[2]` | `"北京"` | string | ✅ |

程序不仅可以知道 `cities` 字段有问题，还可以定位到下标为 1 的元素。

#### 如果城市数组为空呢？

```json
{
  "cities": []
}
```

在目前的约束下，它仍然可以通过。因为：

- `[]` 是一个数组。
- 数组中不存在违反字符串类型要求的元素。

标准 JSON Schema 可以通过 `minItems` 约束最少元素数量。

```json
"cities": {
  "type": "array",
  "items": {
    "type": "string"
  },
  "minItems": 1
}
```

这样空数组就无法通过校验。不过，我们暂时不添加这个约束。

考虑下面这个用户请求：

> 帮我查一下明天的天气。

用户已经明确了任务和日期，但没有提供城市。在没有其他上下文的情况下，我们希望大模型能够如实表达城市信息缺失。

```json
{
  "cities": [],
  "date_text": "明天",
  "task": "weather_query"
}
```

这样，后续程序才能发现缺少城市，并向用户追问。

> 💡 **Schema 的设计需要考虑信息不完整时，应该如何表达这种状态。**
>
> 如果数据结构只能表示信息完整的情况，模型在面对不完整输入时，就缺少一种合适的表达方式。

---

### 3.3.6 required：如何要求字段必须存在？

上一小节我们已经知道，即使声明了 `properties`，空对象依然可能通过校验。

现在增加 `required`。

```json
{
  "type": "object",
  "properties": {
    "cities": {
      "type": "array",
      "items": {
        "type": "string"
      }
    },
    "date_text": {
      "type": "string"
    },
    "task": {
      "type": "string"
    }
  },
  "required": [
    "cities",
    "date_text",
    "task"
  ]
}
```

`required` 是一个数组，数组中填写必须出现的字段名称。现在，我们已经要求模型返回的对象必须包含三个字段。看看下面的数据。

```json
{
  "cities": ["成都", "北京"],
  "task": "weather_query"
}
```

校验器在检查 `required` 时会发现：

| 必填字段 | 是否存在 |
|---|---|
| `cities` | ✅ |
| `date_text` | ❌ |
| `task` | ✅ |

因此，校验失败。通过这个约束，我们可以避免后续程序因为缺少字段而直接出现 `KeyError`。但是，这里又出现了一个新的问题。

#### 用户没有提供日期，应该怎么办？

例如：

> 帮我查询成都和北京的天气。

用户没有说明查询哪一天。此时，模型应该如何填写 `date_text`？我们来看看几种可能的方案。

| 处理方式 | 返回结果 | 当前 Schema 是否通过 | 存在的问题 |
|---|---|---|---|
| 省略字段 | 不返回 `date_text` | ❌ | 违反必填规则 |
| 返回空值 | `"date_text": null` | ❌ | 当前只允许字符串 |
| 返回空字符串 | `"date_text": ""` | ✅ | 需要额外识别空字符串 |
| 自行填写明天 | `"date_text": "明天"` | ✅ | 缺少用户输入依据 |

我们希望同时满足两个要求。

1. 程序每次都可以读取 `date_text` 这个字段。
2. 用户没有提供日期时，模型可以明确表示日期未知。

为此，我们需要允许同一个字段具有不同的数据类型。

---

### 3.3.7 anyOf：字段必须存在，但值可以为空

JSON Schema 提供了 `anyOf` 关键字。

它允许我们为同一个数据定义多个候选约束，只要至少满足其中一个，就可以通过这部分校验。

对于日期字段，我们希望允许两种情况。

- 用户提供了日期，使用字符串。
- 用户没有提供日期，使用 `null`。

可以这样定义：

```json
"date_text": {
  "anyOf": [
    {
      "type": "string"
    },
    {
      "type": "null"
    }
  ]
}
```

同时，继续保留：

```json
"required": [
  "cities",
  "date_text",
  "task"
]
```

这两个约束并不矛盾。

我们可以将它们理解成两个不同的检查过程。

```mermaid
flowchart TD
    A[检查 date_text] --> B{字段是否存在}
    B -->|否| C[违反 required]
    B -->|是| D{值是否为字符串}
    D -->|是| E[结构校验通过]
    D -->|否| F{值是否为 null}
    F -->|是| E
    F -->|否| G[不满足 anyOf]
```

#### 对照不同的输入结果

| 输入情况 | required | anyOf | 最终结构校验 |
|---|---|---|---|
| 缺少 `date_text` | ❌ | 不适用 | ❌ |
| `"date_text": "明天"` | ✅ | ✅ | ✅ |
| `"date_text": "2026-12-28"` | ✅ | ✅ | ✅ |
| `"date_text": null` | ✅ | ✅ | ✅ |
| `"date_text": ""` | ✅ | ✅ | ✅ |
| `"date_text": 123` | ✅ | ❌ | ❌ |
| `"date_text": true` | ✅ | ❌ | ❌ |

现在，用户没有提供日期时，就可以返回：

```json
{
  "cities": ["成都", "北京"],
  "date_text": null,
  "task": "weather_query"
}
```

Python 解析后得到：

```python
{
    "cities": ["成都", "北京"],
    "date_text": None,
    "task": "weather_query"
}
```

程序可以直接判断：

```python
if data["date_text"] is None:
    print("请问您想查询哪一天的天气？")
```

这里假设我们已经确认用户确实没有提供日期，之前的对话中也没有可沿用的日期。

#### 🔍 字段不存在和字段值为 null 有什么区别？

这是本节非常重要的一个知识点。

```python
data1 = {}

data2 = {
    "date_text": None
}
```

分别执行：

```python
print("date_text" in data1)
print("date_text" in data2)
```

输出：

```text
False
True
```

继续执行：

```python
print(data1.get("date_text"))
print(data2.get("date_text"))
```

输出：

```text
None
None
```

你会发现，如果只使用 `.get()` 判断字段值，就可能丢失这两种情况之间的区别。

而在我们的业务设计中，它们分别代表不同的问题。

| 数据状态 | 在当前约定中的含义 | 程序应如何处理 |
|---|---|---|
| 字段不存在 | 输出没有满足结构约定 | 检查输出格式与提取过程 |
| 字段存在，值为 `null` | 模型表示日期未知 | 结合原话判断是否需要追问 |
| 字段存在，值为字符串 | 模型提取到了一个候选日期 | 继续检查内容是否有效 |

**`required` 解决字段是否存在的问题，`type` 和 `anyOf` 解决字段允许保存什么值的问题。**

---

### 3.3.8 enum：如何限制字段的取值范围？

我们希望天气助手能够识别三种任务类型。

| 任务类型 | 含义 | 用户输入示例 |
|---|---|---|
| `weather_query` | 查询天气 | 帮我查成都明天的天气 |
| `other` | 明确属于其他任务 | 帮我写一首诗 |
| `unclear` | 暂时无法判断意图 | 帮我看看 |

如果只使用：

```json
"task": {
  "type": "string"
}
```

下面这些数据都可以通过校验。

```json
"weather_query"
```

```json
"search_weather"
```

```json
"查询天气"
```

```json
"weather"
```

虽然这些字符串可能表达相似的意思，但是对于程序来说，它们是完全不同的值。

为了让程序能够稳定地根据任务类型进入对应的处理分支，可以使用 `enum`。

```json
"task": {
  "type": "string",
  "enum": [
    "weather_query",
    "other",
    "unclear"
  ]
}
```

`enum` 表示枚举，规定字段只能从给定的候选值中选择。

现在，校验结果如下。

| `task` 的值 | 类型校验 | 枚举校验 | 最终结果 |
|---|---|---|---|
| `"weather_query"` | ✅ | ✅ | ✅ |
| `"other"` | ✅ | ✅ | ✅ |
| `"unclear"` | ✅ | ✅ | ✅ |
| `"search_weather"` | ✅ | ❌ | ❌ |
| `"查询天气"` | ✅ | ❌ | ❌ |
| `"WEATHER_QUERY"` | ✅ | ❌ | ❌ |

有了这个约束，后续程序就可以根据约定的任务类型进行处理。

```python
if data["task"] == "weather_query":
    print("进入天气需求校验")

elif data["task"] == "other":
    print("进入其他任务处理")

elif data["task"] == "unclear":
    print("请用户进一步说明需求")
```

#### 为什么要设计 other 和 unclear？

假设我们只允许一种任务类型。

```json
"task": {
  "type": "string",
  "enum": ["weather_query"]
}
```

现在用户输入：

> 帮我写一首关于成都的诗。

这个请求虽然提到了成都，但是与查询天气没有关系。

如果要求模型必须返回符合上述 Schema 的对象，那么 `task` 就只能填写 `weather_query`。

模型没有其他符合约束的任务类型可以选择。

所以，我们可以为非天气请求提供一种合理的表达方式。

```json
{
  "cities": [],
  "date_text": null,
  "task": "other"
}
```

这里约定非天气任务不提取天气查询参数。

这也说明了，设计 Schema 时，需要考虑程序实际会收到哪些类型的输入，以及这些输入应该如何进入后续处理流程。

---

### 3.3.9 additionalProperties：如何禁止出现额外字段？

现在，假设大模型返回了下面的数据。

```json
{
  "cities": ["成都", "北京"],
  "date_text": "明天",
  "task": "weather_query",
  "temperature": 25
}
```

前三个字段都满足要求。

但是，它额外返回了一个 `temperature` 字段。

用户要求查询天气，我们当前的模型还没有调用任何天气服务，因此这个温度缺少可靠依据。

按照目前的 Schema，这份数据能否通过校验？

答案是可以。

在标准 JSON Schema 中，如果没有额外限制，对象默认允许包含未在 `properties` 中声明的字段。

我们可以使用：

```json
"additionalProperties": false
```

明确关闭这个能力。

例如：

```json
{
  "type": "object",
  "properties": {
    "city": {
      "type": "string"
    }
  },
  "required": ["city"],
  "additionalProperties": false
}
```

此时，校验结果如下。

| 输入数据 | 结果 |
|---|---|
| `{"city": "成都"}` | ✅ |
| `{"city": "成都", "temperature": 25}` | ❌ |
| `{"city": "成都", "name": "成都"}` | ❌ |
| `{}` | ❌ |

第一行通过。中间两行分别多了 temperature 和 name，违反额外字段约束。最后一行没有多余字段，却缺少必填的 city。

这里需要特别注意三个关键字之间的区别。

| 关键字 | 负责控制什么 |
|---|---|
| `properties` | 已声明字段出现时需要满足的规则 |
| `required` | 哪些字段必须存在 |
| `additionalProperties` | 如何处理未声明的额外字段 |

这三个关键字相互配合，才能完整地约束对象结构。

---

### 3.3.10 设计完整的天气请求 JSON Schema

现在，我们已经学习了设计天气请求所需的核心关键字。

先整理一下业务需求。

| 字段 | 是否必填 | 允许的数据类型 | 其他约束 |
|---|---|---|---|
| `cities` | 是 | array | 每个元素都是字符串，允许空数组 |
| `date_text` | 是 | string 或 null | 没有日期时使用 null |
| `task` | 是 | string | 只能从三种任务类型中选择 |

另外，我们要求：

- 最外层数据必须是对象。
- 不允许出现额外字段。
- 一份天气请求中的所有城市共用同一个查询日期。

🧠 可以先遮住下面的答案，按表格自己写一份。写完试着解释，如果删掉 required，哪个错误会被漏掉？

根据这些要求，我们可以设计出下面这份完整的 JSON Schema。

```json
{
  "type": "object",
  "properties": {
    "cities": {
      "type": "array",
      "items": {
        "type": "string"
      }
    },
    "date_text": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ]
    },
    "task": {
      "type": "string",
      "enum": [
        "weather_query",
        "other",
        "unclear"
      ]
    }
  },
  "required": [
    "cities",
    "date_text",
    "task"
  ],
  "additionalProperties": false
}
```

我们可以从整体上观察这份 Schema 的结构。

```mermaid
flowchart TD
    A[天气请求对象] --> B[cities]
    A --> C[date_text]
    A --> D[task]

    B --> B1[array 数组]
    B1 --> B2[items 为 string]

    C --> C1[anyOf]
    C1 --> C2[string]
    C1 --> C3[null]

    D --> D1[string]
    D1 --> D2[enum]
    D2 --> D3[weather_query]
    D2 --> D4[other]
    D2 --> D5[unclear]

    A --> E[required 三个字段必须存在]
    A --> F[禁止额外字段]
```

其中，城市共用一个日期是我们这份数据结构的表达前提。Schema 中只有一个 `date_text` 字段，无法分别记录每座城市对应的日期。

例如：

> 帮我查成都明天、北京后天的天气。

如果模型返回：

```json
{
  "cities": ["成都", "北京"],
  "date_text": "明天",
  "task": "weather_query"
}
```

它能够通过结构校验，却丢失了北京应该查询后天这一信息。

这种情况需要在后续业务校验中识别，再拆分为两份需求，或者重新设计能够表达城市与日期对应关系的数据结构。

---

### 3.3.11 使用 Python 实际执行 JSON Schema 校验

到目前为止，我们已经定义了一份完整的 JSON Schema。

接下来，还有一个非常重要的问题。

**Python 程序如何根据这份 Schema 判断模型返回的数据是否合格？**

我们可以使用 Python 的 `jsonschema` 库完成这项工作。

#### 第一步：准备 Schema

假设我们已经将上一小节的完整 Schema 保存为 Python 字典。

为了便于直接运行，这里给出对应的 Python 写法。

```python
weather_schema = {
    "type": "object",

    "properties": {
        "cities": {
            "type": "array",
            "items": {
                "type": "string"
            }
        },

        "date_text": {
            "anyOf": [
                {"type": "string"},
                {"type": "null"}
            ]
        },

        "task": {
            "type": "string",
            "enum": [
                "weather_query",
                "other",
                "unclear"
            ]
        }
    },

    "required": [
        "cities",
        "date_text",
        "task"
    ],

    "additionalProperties": False
}
```

注意最后一行。

JSON 中的布尔值是：

```json
false
```

Python 中对应的是：

```python
False
```

#### 第二步：创建校验器

```python
from jsonschema import Draft202012Validator

# 先检查 Schema 本身是否符合规范
Draft202012Validator.check_schema(weather_schema)

# 再创建用于检查实际数据的校验器
validator = Draft202012Validator(weather_schema)
```

这里的 `Draft202012Validator` 表示使用 JSON Schema Draft 2020-12 版本的规则进行校验。

为什么要先检查 Schema 本身？

因为开发者在编写 Schema 时也可能犯错。

例如：

```json
{
  "type": "str"
}
```

Python 中的字符串类型叫作 `str`，但 JSON Schema 中对应的类型名称是 `string`。

这份 Schema 自身就存在错误。

所以，我们需要区分两种检查。

| 检查方法 | 检查对象 |
|---|---|
| `check_schema()` | 开发者编写的 Schema |
| `validator.iter_errors()` | 等待校验的实际数据 |

#### 第三步：校验一份正常的数据

```python
data = {
    "cities": ["成都", "北京"],
    "date_text": "明天",
    "task": "weather_query"
}

errors = list(validator.iter_errors(data))

if not errors:
    print("校验通过")
else:
    for error in errors:
        print(error.message)
```

运行结果：

```text
校验通过
```

`iter_errors()` 会逐个产生校验过程中发现的错误。

这里使用 `list()` 将它们收集起来，方便观察和后续处理。

#### 第四步：故意制造一个错误

我们将北京替换为一个数字。

```python
data = {
    "cities": ["成都", 42],
    "date_text": "明天",
    "task": "weather_query"
}
```

然后执行：

```python
errors = list(validator.iter_errors(data))

for error in errors:
    print("错误位置：", error.json_path)
    print("违反规则：", error.validator)
    print("错误原因：", error.message)
```

实际运行结果：

```text
错误位置： $.cities[1]
违反规则： type
错误原因： 42 is not of type 'string'
```

我们来拆解这个结果。

```text
$.cities[1]
│   │    │
│   │    └── 数组下标为 1 的元素
│   └─────── cities 字段
└─────────── 最外层 JSON 数据
```

通过这三个属性，我们可以知道：

- 哪个位置发生了错误。
- 违反了哪一条 Schema 规则。
- 实际的数据为什么无法通过校验。

这对于后续开发 Agent 非常有价值。

当模型返回的数据存在问题时，我们可以准确地定位失败字段，并根据错误类型决定下一步如何处理。

---

### 3.3.12 实验：改变不同字段，观察校验结果

现在，我们使用同一份 Schema，对多组数据进行校验。

基准数据如下。

```python
data = {
    "cities": ["成都", "北京"],
    "date_text": "明天",
    "task": "weather_query"
}
```

每次只改变一个条件，观察校验结果。

以下结果已使用 `jsonschema 4.26.0` 实际运行验证。

| 编号 | 改变的条件 | 校验结果 | 违反的规则 |
|---|---|---|---|
| 01 | 保持原始数据 | ✅ | — |
| 02 | 删除 `date_text` 字段 | ❌ | `required` |
| 03 | `date_text` 改为 `null` | ✅ | — |
| 04 | `date_text` 改为空字符串 | ✅ | — |
| 05 | `date_text` 改为数字 `3` | ❌ | `anyOf` |
| 06 | `cities` 改为 `"成都"` | ❌ | `type` |
| 07 | `cities` 改为 `["成都", 42]` | ❌ | `type` |
| 08 | `cities` 改为 `[]` | ✅ | — |
| 09 | `task` 改为 `"query"` | ❌ | `enum` |
| 10 | 增加 `temp` 字段 | ❌ | `additionalProperties` |
| 11 | 北京替换为上海 | ✅ | — |

这里有三个非常值得我们关注的结果。

#### 结果一：空数组可以通过校验

```json
{
  "cities": [],
  "date_text": "明天",
  "task": "weather_query"
}
```

因为我们允许城市未知。

但是，如果实际业务要求明确查询城市，那么程序还不能直接执行天气查询。

#### 结果二：空字符串可以通过校验

```json
{
  "cities": ["成都", "北京"],
  "date_text": "",
  "task": "weather_query"
}
```

空字符串仍然属于字符串类型。

如果我们希望禁止空字符串，可以在字符串约束中增加 `minLength` 等规则，或者在业务校验中处理空白内容。

#### 结果三：错误的城市也可以通过校验

用户输入：

> 帮我查询成都和北京明天的天气。

大模型返回：

```json
{
  "cities": ["成都", "上海"],
  "date_text": "明天",
  "task": "weather_query"
}
```

校验结果：

```text
校验通过
```

为什么？

我们逐项检查。

| Schema 规则 | 实际数据 | 结果 |
|---|---|---|
| 最外层必须是对象 | object | ✅ |
| `cities` 必须是数组 | array | ✅ |
| 数组元素必须是字符串 | 成都、上海 | ✅ |
| `date_text` 必须是字符串或 null | 明天 | ✅ |
| `task` 必须属于指定枚举 | weather_query | ✅ |
| 三个字段必须存在 | 全部存在 | ✅ |
| 不允许额外字段 | 没有额外字段 | ✅ |

所有结构约束都得到了满足。

但是，我们定义的 Schema 中并没有一条规则要求模型必须准确提取用户原话中的城市。

这也就引出了结构化数据处理中非常重要的三个层次。

---

### 3.3.13 JSON 语法、结构校验与业务校验

假设我们已经从大模型获得了一段完整的文本回复。

在将这段数据交给后续业务程序之前，可以分三个层次进行检查。

```mermaid
flowchart TD
    A[大模型返回文本] --> B{JSON 语法是否合法}

    B -->|否| C[JSON 解析错误]
    B -->|是| D{是否符合 JSON Schema}

    D -->|否| E[数据结构错误]
    D -->|是| F{是否满足业务要求}

    F -->|信息不足| G[向用户追问]
    F -->|提取错误| H[回查原话与历史]
    F -->|满足要求| I[交给后续程序处理]
```

| 校验层次 | 核心问题 | 典型错误 | 实现方式 |
|---|---|---|---|
| JSON 语法校验 | 数据能否被解析？ | 缺少括号、引号错误 | `json.loads()` |
| Schema 结构校验 | 数据是否符合约定的结构？ | 类型错误、字段缺失 | `jsonschema` |
| 业务校验 | 数据是否足以完成用户的真实需求？ | 城市错误、日期缺失、任务识别错误 | 业务规则、上下文核对等 |

例如：

```json
{
  "cities": ["成都", "上海"],
  "date_text": "明天",
  "task": "weather_query"
}
```

对于用户要求查询成都和北京明天天气的场景：

- JSON 语法校验通过。
- JSON Schema 结构校验通过。
- 业务校验失败。

📌 **结构正确，只能说明数据满足了我们定义的结构约束。数据是否完整、是否准确、是否符合用户意图，还需要进一步判断。**

这也是后面 3.6 节要深入解决的问题。

---

### 3.3.14 JSON Schema 在大模型调用中扮演什么角色？

到这里，我们已经知道如何编写 JSON Schema，以及如何使用 Python 校验模型返回的数据。

但是，可能还有一个疑问。

既然我们已经知道期望的数据结构，能不能在调用大模型之前，就把这份 Schema 提供给模型服务，让它按照这个结构生成数据？

答案是可以的。

在支持 Structured Outputs 的模型服务中，同一份符合其支持范围的 Schema 可以发挥两个作用。

#### 作用一：在模型生成阶段约束输出

```mermaid
flowchart LR
    A[用户输入] --> C[模型服务]
    B[JSON Schema] --> C
    C --> D[符合结构约束的输出]
```

开发者将 Schema 随请求一起发送给模型服务，模型服务在生成阶段应用相应的结构约束。

#### 作用二：在应用程序中校验返回的数据

```mermaid
flowchart LR
    A[模型返回的数据] --> C[本地校验器]
    B[JSON Schema] --> C
    C --> D[校验结果]
```

开发者使用校验器检查实际获得的数据是否符合约定。

两者结合起来，整个处理过程如下。

```mermaid
flowchart TD
    A[开发者定义 JSON Schema]

    B[用户输入] --> C[构造模型请求]
    A --> C

    C --> D[模型服务生成结构化回复]

    D --> E[检查响应状态]
    E -->|正常完整回复| F[解析 JSON]
    E -->|拒绝或中断| G[异常处理]

    F --> H[本地结构校验]
    A --> H

    H -->|通过| I[业务校验]
    H -->|失败| J[处理结构错误]
```

需要注意，模型服务通常只支持 JSON Schema 的部分规范，并且可能对字段必填、额外属性等提出特定要求。

本节使用的是本地标准 JSON Schema 校验器。下一节，我们会具体看 OpenAI Responses API 如何接收这份 Schema，以及 `strict` 参数究竟发挥了什么作用。

---

### 本节小结

本节我们从一个天气查询需求出发，完整设计了一份 JSON Schema。

最核心的七个关键字如下。

| 关键字 | 解决的问题 |
|---|---|
| `type` | 数据是什么类型？ |
| `properties` | 对象中的字段应该满足什么规则？ |
| `items` | 数组中的元素应该满足什么规则？ |
| `required` | 哪些字段必须存在？ |
| `anyOf` | 数据可以满足哪些候选约束之一？ |
| `enum` | 数据只能从哪些值中选择？ |
| `additionalProperties` | 如何处理未声明的额外字段？ |

如果你已经能够独立设计和理解这七个关键字，那么就具备了学习 Structured Output 和后续 Function Calling 所需的 Schema 基础。

## 3.4 如何让大模型按照指定格式输出？

### 3.4.1 明明写好了 Schema，为什么请求里找不到它？

想象你已经在 Python 中定义好 `weather_schema`，还成功创建了 `validator`。现在调用 CH01 的 `llm.ask("帮我查询成都和北京明天的天气")`。模型服务能看见你刚刚定义的字段吗？

回想 CH02。只要本次请求没有引用那份数据，Python 进程中多了一个变量，模型输入并不会自动发生变化。CH01 的 `ask` 只发送了模型名、输入和输出上限。本地的 `validator` 甚至可以在完全没有网络的情况下工作。

接下来固定用户输入和提取要求，只改变请求中用来指定输出格式的部分。这里沿用 OpenAI Responses API，`client` 是已配置的 SDK 客户端，`model` 代表支持相应功能的模型名。

```python
rule = (
    "只提取用户当前的需求，返回一个 JSON 对象，不回答天气。"
    "cities 按用户表达顺序列出仍要查询的城市，未知用空数组。"
    "date_text 保留原话中的共同日期，未知用 null。"
    "task 只选 weather_query、other 或 unclear。"
    "其他任务和意图不明时返回空城市与 null 日期。"
    "结合仍适用的前文，遵循用户最新更正，不猜测。"
)
question = "帮我查询成都和北京明天的天气"
messages = [{"role": "user", "content": question}]
```

### 3.4.2 方式一，在 Prompt 里直接说明要求

```python
response = client.responses.create(
    model=model, instructions=rule, input=messages
)
```

看一下发出的请求。这里把长指令缩写，实际发送的是上面的全文。

```json
{
  "model": "demo",
  "instructions": "只提取用户当前的需求，返回一个 JSON 对象……",
  "input": [{"role": "user", "content": "帮我查询成都和北京明天的天气"}]
}
```

模型能够从指令中读到三个字段的含义，也可能生成符合预期的对象。但请求里没有单独声明输出格式。假如模型在正文开头多写一句“提取结果如下”，3.2 的 `json.loads` 就会从第一个汉字开始报错。

如果将整份 Schema 转成字符串放进 Prompt 呢？模型会多一段可以参考的文字。此时仍要检查请求里是否使用了专门的格式参数，才能确定服务端有没有启用对应的约束。

### 3.4.3 方式二，启用 JSON Mode

下面只增加一个参数。

```python
response = client.responses.create(
    model=model, instructions=rule, input=messages,
    text={"format": {"type": "json_object"}}
)
```

在 SDK 序列化出的 HTTP 请求体中，多出来的部分是：

```json
{
  "text": {
    "format": {
      "type": "json_object"
    }
  }
}
```

这里要同时做两件事。用 `text.format.type` 指定 JSON 模式，并在消息或指令里明确要求生成 JSON。前面那句“返回一个 JSON 对象”就是为此保留的。没有清楚说明时，可能遇到请求被拒或生成大量空白等问题。

现在假设正常生成了一份完整的 JSON。

```json
{
  "city_list": ["成都", "北京"],
  "date_text": "明天",
  "task": "weather_query"
}
```

这份数据满足 JSON 格式，但应用下一步使用的是 `data["cities"]`。JSON Mode 没有收到字段约束，所以它解决不了这个名称差异。拿 3.3 的校验器检查，会同时得到两个线索：缺少必填字段 `cities`，又多出了未声明的 `city_list`。

### 3.4.4 方式三，把同一份 Schema 交给模型服务

在 3.3.11 中，`weather_schema` 已经是一个 Python 字典。这里直接复用它。

```python
def request_args(model, messages, mode="strict"):
    args = {"model": model, "instructions": rule, "input": messages}
    if mode == "prompt":
        return args
    if mode == "json":
        fmt = {"type": "json_object"}
    elif mode == "strict":
        fmt = {
            "type": "json_schema",
            "name": "weather_request",
            "strict": True,
            "schema": weather_schema
        }
    else:
        raise ValueError("未知的输出模式")
    args["text"] = {"format": fmt}
    return args
```

实际调用时执行：

```python
args = request_args(model, messages)
response = client.responses.create(**args)
```

`**args` 将字典中的键值对展开成关键字参数。顺着字典往下找，`args["text"]["format"]["schema"]["properties"]["cities"]["items"]` 就是 `{"type": "string"}`。模型服务收到的请求中，已经有了“城市列表的每个元素都必须是字符串”这条约束。

| 字段 | 这次传入什么 | 决定什么 |
|---|---|---|
| `text.format.type` | `json_schema` | 按指定的 Schema 约束回复 |
| `text.format.name` | `weather_request` | 给这份输出格式起名，不会执行同名函数 |
| `text.format.schema` | 3.3 的字典 | 哪些结构和取值符合要求 |
| `text.format.strict` | `True` | 要求严格遵守服务支持的 Schema 约束 |

这里的 `strict` 作用于服务端生成。Python 本地依旧用 `Draft202012Validator` 校验同一份定义，无须给它传这个开关。

### 3.4.5 对照三个请求，哪些错误能提前避免？

假设使用支持相应能力的模型，请求获得接受，模型正常生成完整正文，且没有拒绝。下表中的“可能”表示这种错误不在该模式的保证范围内，并不代表它每次都会发生。

| 潜在输出 | 只写 Prompt | JSON Mode | 严格结构化输出 |
|---|---|---|---|
| 在对象外加 Markdown 围栏 | 可能 | 不符合 JSON 模式 | 不符合要求 |
| 把 cities 写成 city_list | 可能 | 可能 | 违反必填和额外字段规则 |
| 把日期写成数字 3 | 可能 | 可能 | 违反 anyOf |
| 将北京换成上海 | 可能 | 可能 | 仍可满足 Schema |
| 已有明确日期却返回 null | 可能 | 可能 | 仍可满足 Schema |

对照最后两行就知道为什么仍然需要 `rule`。Schema 允许任意字符串作为城市，模型还需要从用户原话里判断该填哪个字符串。把天气助手改成查询机票时，即使城市字段完全相同，任务含义也已经变了。

还有一个限制。标准 JSON Schema 的规则比具体模型服务支持的范围更广。以本章使用的严格结构化输出为例，根节点使用对象，所有声明的字段都放进 `required`，对象禁止额外字段。日期未知就保留键并允许 `null`。3.3.4 里仅声明 properties 的中间版本适合讲解本地规则，不能直接当作最终请求格式。

如果服务拒绝了不支持的 Schema，先检查发出的请求和错误详情。模型还没有正常生成业务数据，让用户改写“明天”解决不了这个问题。接口细节可查阅 [OpenAI Structured Outputs 指南](https://developers.openai.com/api/docs/guides/structured-outputs)。

## 3.5 如何解析和校验大模型的返回结果？

### 3.5.1 一段不完整的 JSON，应该先改哪里？

假设你拿到两份响应，二者的正文看起来一模一样。

```text
{"cities":["成都","北京"],"date_text":
```

| 响应 | 服务状态 | 其他信息 | 优先检查 |
|---|---|---|---|
| A | incomplete | 原因是 max_output_tokens | 输出上限和实际用量 |
| B | completed | 普通文本，未使用严格格式 | 原始正文及格式配置 |

如果第一步对两段文字都调用 `json.loads`，都会得到解析错误。可 A 已经有更具体的信息，告诉我们生成在中途停了。此时擅自补上 `null}` 虽然能让文本通过解析，却把“还没有生成完”错误地改成了“日期未知”。

再看第三种情况。服务状态是 `completed`，内容块类型却是 `refusal`。这次调用已经结束，但模型给出的是拒绝信息。把拒绝内容当成天气数据解析，得到的错误会掩盖实际原因。

因此我们继续使用 CH01 的 `classify`。它先判断响应状态和内容块，返回带 `status`、`text` 和 `detail` 的 `Result`。只有状态为 `ok`，才进入本章新增的处理。

### 3.5.2 让返回值告诉调用方停在哪一步

先约定结果的两个部分。第一项是状态，第二项随状态携带可用数据或出错依据。这里直接用 Python 元组，便于观察。

```python
def parse_result(result):
    if result.status != "ok":
        return result.status, result.detail

    try:
        data = json.loads(result.text)
    except json.JSONDecodeError as error:
        return "invalid_json", {
            "line": error.lineno,
            "column": error.colno,
            "message": error.msg
        }

    errors = list(validator.iter_errors(data))
    if errors:
        return "invalid_schema", [
            {"path": e.json_path, "rule": e.validator, "message": e.message}
            for e in errors
        ]

    return "candidate", data
```

`candidate` 表示候选数据。到这一步，后面的程序可以读取三个字段，尚未判断内容是否真的符合用户意图。

为什么不把错误都合并成 `False`？假设同一套程序连续收到两次失败。一次需要开发者修正字段，一次需要处理连接超时。如果只保留布尔值，调用方连该查哪层记录都不知道。

### 3.5.3 一次定位多个错误

下面模拟 CH01 已经获得一段普通正文。可以复用 CH01 的 `Result`，也可以直接使用具有相同三个属性的简单对象。

```python
from types import SimpleNamespace

sample = {
    "cities": ["成都", 42],
    "task": "query",
    "temp": 25
}
result = SimpleNamespace(status="ok", text=json.dumps(sample), detail="")
status, details = parse_result(result)
print(status)
for item in details:
    print(item["path"], item["rule"], item["message"])
```

这份数据的 JSON 语法完全正确。本地校验会给出四个问题，下面按检查对象整理，代码不依赖错误返回的先后顺序。

| 路径 | 违反的规则 | 如何读这条错误 |
|---|---|---|
| `$.cities[1]` | type | 第二个元素是数字 42 |
| `$.task` | enum | query 不在允许列表中 |
| `$` | required | 根对象缺少 date_text |
| `$` | additionalProperties | 根对象出现多余的 temp |

为什么缺少日期时，错误位置没有写成 `$.date_text`？这个字段根本不存在。违反 `required` 的是包含它的那个对象，所以路径指向根。要知道少了哪个键，还得看错误详情。如果需要在代码中取出全部缺失键，可以比较 `set(weather_schema["required"]) - set(sample)`，得到 `{"date_text"}`。这一步假设 `sample` 已确定是字典。

🧪 只修复城市列表，其他内容保持不变。错误会从四个减少到三个。再把 `date_text` 加回来，值设为 `None`，必填错误就会消失。最后把任务改成 `weather_query` 并移除 `temp`，状态会变成 `candidate`。此时日期依旧未知。

### 3.5.4 把调用异常和正文解析接起来

CH01 的 `ask` 没有 `text.format` 参数。本章保留它的分类方式，使用 3.4.4 的 `request_args` 单独构造请求。以下代码假设已经导入 `openai` 和 CH01 的 `classify`。

```python
def extract(client, model, messages):
    args = request_args(model, messages)
    try:
        response = client.responses.create(**args)
    except openai.APITimeoutError:
        return "timeout", "远端结果未知"
    except openai.APIConnectionError:
        return "connection_error", "未建立正常连接"
    except openai.APIStatusError as error:
        return "http_error", error.status_code

    return parse_result(classify(response))
```

超时也属于连接类异常，所以优先捕获特定的超时类型。若遇到 HTTP 400，程序至少能报告状态码。进一步诊断时，应查服务返回的具体错误，不能单凭 400 推断一定是 Schema 写错了。

```mermaid
flowchart TD
    A[构造请求] --> B{是否收到正常响应对象}
    B -->|调用异常| C[返回超时、连接或 HTTP 错误]
    B -->|收到| D{CH01 分类为 ok}
    D -->|否| E[保留拒绝、中断等原状态]
    D -->|是| F{JSON 能否解析}
    F -->|否| G[定位行列]
    F -->|是| H{结构是否通过}
    H -->|否| I[返回路径和约束]
    H -->|是| J[交给业务校验]
```

面对严格模式的异常样本，我们有意给本地代码输入错类型和残缺文本，检查它在这些条件下会怎么做。这些是故障模拟，不能由此推断线上服务会在严格、完整、未拒绝的正常响应中产生同样的错误。

## 3.6 格式正确，为什么仍然可能是错误的数据？

### 3.6.1 三次都返回 null，哪一次应该追问用户？

假设三个会话最后都返回了同一份候选数据。

```json
{
  "cities": ["成都", "北京"],
  "date_text": null,
  "task": "weather_query"
}
```

如果现在直接写 `if data["date_text"] is None:`，每位用户都会听到“请问要查哪一天？”我们先把他们的话找回来。

| 会话 | 用户明确说过什么 | 本次实际发给模型的内容 | 应该先做什么 |
|---|---|---|---|
| A | “查成都和北京的天气” | 只有这一句，没有前文 | 追问日期 |
| B | “查成都和北京明天的天气” | 完整原句 | 回查模型漏提的“明天” |
| C | 上轮说“明天”，本轮说“改查成都和北京” | 只发了本轮，关联历史也为空 | 检查 CH02 的历史选择与传递 |

A 的日期在用户提供的信息里就不存在。B 的日期在请求里，到了回复才消失。C 的日期保存在会话里，却没有进入这次请求。它们的区别只靠 `null` 无法判断。

**先找到信息第一次缺失的位置。** 如果应用手上已经有答案，没必要让用户重新提供。如果无法确认前文是否仍适用，例如中间已经换了话题或跨过午夜，就需要重新确认。

### 3.6.2 为什么不能只检查城市名称是否出现过？

> 用户：帮我查询成都和北京明天的天气。
>
> 助手：已记录成都和北京，日期是明天。
>
> 用户：北京不查了，改成南京。

模型返回 `["成都", "北京", "南京"]`。把所有用户输入合并，再逐个检查城市名称。

```python
source = "帮我查询成都和北京明天的天气。北京不查了，改成南京。"
print(all(city in source for city in ["成都", "北京", "南京"]))
```

结果是 `True`。北京确实出现过，而且出现了两次。第二次出现却是为了取消它。

把这次更正拆开处理，先保留上一轮的顺序，再把用户取消的那一项替换掉。

```python
previous = ["成都", "北京"]
current = ["南京" if city == "北京" else city for city in previous]
print(current)  # ['成都', '南京']
print(previous) # ['成都', '北京']
```

这里希望保留原记录，便于追溯用户为什么改变了计划。新的候选需求可以变化，原始对话不要跟着一起改。

| 最新表达 | 沿用的部分 | 改动的部分 | 当前城市 |
|---|---|---|---|
| 那上海呢？ | 日期、查询天气的意图 | 另问一座城市 | 上海 |
| 再加上海 | 日期、原有两城 | 追加一座城市 | 成都、北京、上海 |
| 北京不查了，改成南京 | 成都、日期 | 北京替换为南京 | 成都、南京 |

三行都从原来的成都和北京出发，分别代表独立分支。本例约定“那上海呢？”单独追问上海。若对话里正在做多城汇总，用户也可能是想把上海加进去。没有把握时可以问“只查上海，还是把上海加到原来的列表里？”

### 3.6.3 用户说了两个日期，一个字段怎样保存？

把输入换成“帮我查成都明天、北京后天的天气”。

| 城市 | 日期 |
|---|---|
| 成都 | 明天 |
| 北京 | 后天 |

若将 `cities` 写成 `["成都", "北京"]`，`date_text` 填“明天”，北京的日期就错了。把日期写成字符串“明天、后天”虽然也能通过 Schema，后面的程序仍不知道哪座城市对应哪一天。即使约定按顺序配对，也改变了“所有城市共用一个日期”的原约定。

本章选择停在交接之前，保存原话和两组对应关系。若后续按单日接口处理，需要分别交出下面两份需求。

```json
[
  {"cities": ["成都"], "date_text": "明天", "task": "weather_query"},
  {"cities": ["北京"], "date_text": "后天", "task": "weather_query"}
]
```

这里的数组是为了展示两份独立数据。分别取出每个对象，都能使用原来的校验器。直接把整段数组交给原校验器会失败，因为根节点要求对象。若产品经常遇到跨日期查询，可以重新设计包含多组城市与日期的结构。

### 3.6.4 怎样把判断写成可以复查的 Python 代码？

先区分两个来源。`data` 来自模型。`evidence` 表示从用户原话、已确认的会话状态或人工标注中可以独立确定的条件。在练习中我们先手写一份，下一节再从有限的句式推导它。

```python
evidence = {
    "cities": ["成都", "北京"],
    "date_text": "明天",
    "task": "weather_query"
}
```

如果把 `data` 自己复制一遍当作 `evidence`，任何错城都会通过。我们需要让两个来源有机会互相矛盾。

下面约定每个判断都返回一个状态和对应的内容。`None` 作为整个 evidence 时表示无法独立核实这句话。已知需求对象中的 `date_text=None` 则表示已经确认当前缺日期。两个 None 所在的层次不同。

```python
def decide(data, evidence):
    if evidence is None:
        return "confirm", "请确认当前需求，暂不交接。"
    if "pairs" in evidence:
        return "split", evidence["pairs"]

    # 先核对任务，防止把“写一首关于成都的诗”送进天气流程。
    if data["task"] != evidence["task"]:
        return "review", ["task"]
    if data["task"] == "other":
        return "other", "转到其他任务"
    if data["task"] == "unclear":
        return "ask", "你希望我帮你做什么？"

    # 先检查错提和漏提，再处理用户确实没说的部分。
    different = [key for key in ("cities", "date_text")
                 if data[key] != evidence[key]]
    if different:
        return "review", different

    missing = []
    if not data["cities"] or any(not c.strip() for c in data["cities"]):
        missing.append("城市")
    if not (data["date_text"] or "").strip():
        missing.append("日期")
    if missing:
        return "ask", "请补充查询" + "和".join(missing) + "。"
    return "ready", data
```

这里按提取约定要求城市顺序一致。若任务只看城市集合，业务可以另行决定是否忽略顺序和重复值。日期也按原文比较，“明天”和一个推算出的年月日暂不自动视为相等。

跟着一份错误数据走一遍。

```python
data = {"cities": ["成都", "上海"], "date_text": None, "task": "weather_query"}
print(decide(data, evidence))
```

1. 已有独立的核对依据，两城日期相同，不需要拆分。
2. 两边的任务都是 `weather_query`，继续核对城市与日期。
3. 上海与北京不一致，记录 `cities`。用户明确给出了“明天”，结果是 `None`，再记录 `date_text`。
4. 返回 `("review", ["cities", "date_text"])`。这里不向用户追问日期。

如果只把模型的日期改回“明天”，会剩下哪个错误？仍然是 `cities`。如果模型正确地提取了成都和北京，且用户从未说明日期，两个来源中的日期就都是 `None`。这时没有差异，才进入 `missing` 分支，请用户补充日期。

```mermaid
flowchart TD
    A[结构校验通过] --> B{能独立核对需求吗}
    B -->|不能| C[确认需求]
    B -->|能| D{多城日期不同吗}
    D -->|是| E[保留对应关系，分开处理]
    D -->|否| F{任务一致吗}
    F -->|否| G[回查提取过程]
    F -->|是| H{当前任务}
    H -->|其他| I[转交其他任务]
    H -->|不明| J[追问意图]
    H -->|天气| K{城市和日期与依据一致吗}
    K -->|否| G
    K -->|是| L{是否还缺条件}
    L -->|是| M[补问城市或日期]
    L -->|否| N[交出天气需求]
```

本例只检查需求是否与已有依据相符。即使结果是 `ready`，也不能由此证明某地实际会下雨。那需要后续取得天气数据。

## 3.7 综合实践：实现一个天气查询需求解析器

### 3.7.1 输入、依据和输出分别放在哪里？

现在把一个会话拆成三份资料。

| 数据 | 由谁维护 | 用途 |
|---|---|---|
| `history` | CH02 的会话管理程序 | 选出适合本轮发送的消息 |
| `previous` | 应用保留的上一次已确认需求 | 核对用户更正了哪一个条件 |
| `data` | 本次模型回复经解析和结构校验后得到 | 等待业务核对的候选需求 |

同一会话的前两份资料也可能不一样。历史被裁剪了，应用仍可能保存着已确认的日期。把它们分开，才能发现“日期明明知道，模型却没收到”的情况。切换会话时，两者都必须按同一个会话标识取回。

先限制问题规模。下面的程序只识别一组约定句式，允许改换城市和相对日期。它用于演示怎样把可独立核对的条件接入处理流程。实际用户可以用很多别的说法，识别不了时要停下来确认。测试样本中城市名来自一个小列表，这样不会把“成都附近”当成城市名。

```python
import re

def weather(cities, day):
    return {"cities": cities, "date_text": day, "task": "weather_query"}

def read_evidence(text, previous=None):
    text = text.strip().rstrip("。？?")
    city = r"(成都|北京|上海|南京|杭州|苏州)"
    day = r"(今天|明天|后天)"
    if text in {"帮我写一首诗", "帮我写一首关于成都的诗"}:
        return {"cities": [], "date_text": None, "task": "other"}
    if text == "帮我看看":
        return {"cities": [], "date_text": None, "task": "unclear"}

    # 先保留每座城市和日期的对应关系。
    pair = re.fullmatch(r"(?:帮我)?查(?:询)?" + city + day + "、" +
                        city + day + r"的天气", text)
    if pair:
        c1, d1, c2, d2 = pair.groups()
        if d1 != d2:
            return {"pairs": [(c1, d1), (c2, d2)]}
        return weather([c1, c2], d1)

    direct = re.fullmatch(r"(?:帮我)?查(?:询|一下)?" + city +
                          "(?:和" + city + ")?" + day + r"?的天气", text)
    if direct:
        c1, c2, d = direct.groups()
        return weather([c1, c2] if c2 else [c1], d)
    when = re.fullmatch(r"帮我查一下" + day + r"的天气", text)
    if when:
        return weather([], when.group(1))

    if not previous or previous["task"] != "weather_query":
        return None
    follow = re.fullmatch("那" + city + "呢", text)
    if follow:
        return weather([follow.group(1)], previous["date_text"])
    change = re.fullmatch(city + "不查了，改成" + city, text)
    if change:
        old, new = change.groups()
        if old in previous["cities"] and new not in previous["cities"]:
            cities = [new if c == old else c for c in previous["cities"]]
            return weather(cities, previous["date_text"])
    return None
```

这段代码较长，先抓住三处决定结果的地方。

**第一处，整句匹配。** `re.fullmatch` 要求整句话符合约定。`(?:...)` 只负责把表达式分组，`(...)` 则会保留捕获的内容。末尾的 `?` 可以让前面的组出现零次或一次。例如“帮我查询成都和北京明天的天气”命中 `direct` 时，三个捕获值是成都、北京、明天。“帮我查一下成都的天气”只捕获到成都，后两项是 `None`。

**第二处，更正和追问需要前文。** 当前句只说“那上海呢？”时，程序从 `previous` 取日期。如果没有可沿用的天气需求，它会返回 `None`，由后续程序要求确认。这里约定完整的新查询独立处理，只有明确的追问和更正沿用前文。应用若无法确认话题和日期仍有效，应当不传旧状态。

**第三处，未覆盖的表达不能自动通过。** 用户说“北京和成都之外再帮我看下附近”，程序不会因为看到了两个城市名就直接交接。这个小范围核对方法覆盖有限，无法充当通用的自然语言理解器。3.1 的正则表达式从模型自由生成的回复里取数据，这里用它从有限的用户句式中取得第二份依据。即使两次提取一致，它们仍可能共同误解用户。

### 3.7.2 串起一次请求

把前面拆开的几个函数接在一起。

```python
def handle(client, model, history, text, previous=None):
    evidence = read_evidence(text, previous)
    if evidence is not None and "pairs" in evidence:
        return "split", evidence["pairs"]

    user = {"role": "user", "content": text}
    messages = history + [user]
    status, value = extract(client, model, messages)
    if status != "candidate":
        return status, value
    return decide(value, evidence)
```

如果原话已经明确是一城一天、另一城另一天，程序在发送前就知道共同日期字段无法表达，直接返回 `split`。否则先把历史和新问题一起发给模型，再处理返回结果。`decide` 保留对 `pairs` 的判断，便于在已有候选数据时单独使用它。

这里还没有自动改动原来的历史。调用方决定哪条回复展示给用户、何时更新会话。一个状态为 `review` 的候选结果如果立即覆盖了原来的 `previous`，下一轮就可能拿错误答案作为比较依据。

### 3.7.3 重放一次真实的程序调用路径

接下来用 SDK 本地模拟传输完成两轮。需要准备的定义按顺序列在下面。CH01 的两个定义连同它们的导入一起使用。3.3 的错误数据示例、3.4 的真实请求示例均不必运行。

| 来源 | 取用的定义 |
|---|---|
| CH01 第 1.6 节 | `Result`、`classify` 及其导入，本例用不到原来的 ask |
| 3.3.11 | `weather_schema`、`Draft202012Validator`、`validator` |
| 3.4.1、3.4.4 | `rule`、`request_args` |
| 3.5.2、3.5.4 | `parse_result`、`extract` |
| 3.6.4、3.7.1、3.7.2 | `decide`、`weather`、`read_evidence`、`handle` 及 `import re` |

先给本地模拟服务两份待返回的正文。第一份用于首问，第二份用于更正。为了观察真实发出的内容，仍像 CH02 那样，在传输层读取请求体。

```python
import json
import httpx
import openai

sent = []
answers = [
    weather(["成都", "北京"], "明天"),
    weather(["成都", "南京"], "明天")
]

def receive(request):
    index = len(sent)
    sent.append(json.loads(request.content))
    text = json.dumps(answers[index], ensure_ascii=False)
    block = {"type": "output_text", "text": text, "annotations": []}
    item = {"type": "message", "role": "assistant", "id": f"msg_{index}",
            "status": "completed", "content": [block]}
    return httpx.Response(200, json={
        "id": f"resp_{index}", "status": "completed", "output": [item]
    })
```

现在开始对话。这里假设用户已确认第一轮的需求摘要，而且两轮处在同一话题、同一参考日期内。

```python
transport = httpx.MockTransport(receive)
with openai.OpenAI(api_key="demo", max_retries=0,
                   http_client=httpx.Client(transport=transport)) as client:
    first = "帮我查询成都和北京明天的天气"
    state, value = handle(client, "demo", [], first)
    assert state == "ready"
    previous = value
    history = [
        {"role": "user", "content": first},
        {"role": "assistant", "content": "已记录成都和北京，日期是明天。"}
    ]
    state, value = handle(client, "demo", history, "北京不查了，改成南京。", previous)
    print(state, value)

assert [len(body["input"]) for body in sent] == [1, 3]
assert sent[1]["text"]["format"]["schema"] == weather_schema
assert previous["cities"] == ["成都", "北京"]
assert state == "ready" and value == weather(["成都", "南京"], "明天")
```

第一轮保存的是需求摘要。第二轮请求有三条消息，分别是首问、用户已看到的摘要、最新的更正。助手摘要来自应用对首轮结果的展示。第二轮仍然发送同一份 Schema，上一次的城市列表保持原样。

```text
ready {'cities': ['成都', '南京'], 'date_text': '明天', 'task': 'weather_query'}
```

如果只把第二份模拟回复改成 `weather(["成都", "北京"], "明天")`，重新清空 `sent` 并重跑，原来的最后一条成功断言应该失败。因为城市没有按用户要求更新。将最后一条断言换成 `assert (state, value) == ("review", ["cities"])` 就能检查这个错误分支。

### 3.7.4 怎样从结果判断下一步？

下面每一行都是独立测试。凡是写着“沿用首轮”的行，都从原来的成都、北京、明天出发。

| 用户输入与条件 | 候选内容或已知情况 | 应当得到的状态 | 接下来怎么做 |
|---|---|---|---|
| 帮我查询成都和北京明天的天气 | 成都、北京，明天 | ready | 交出已核对的需求 |
| 帮我查一下成都的天气 | 成都，日期 null，无前文 | ask | 只问日期 |
| 帮我查一下明天的天气 | 空数组，明天 | ask | 只问城市 |
| 那上海呢？沿用首轮 | 上海，明天 | ready | 只交接上海 |
| 那上海呢？无前文 | 模型擅自补了明天 | confirm | 先确认任务和日期 |
| 北京不查了，改成南京。沿用首轮 | 成都、北京，明天 | review | 检查遗漏的更正 |
| 帮我写一首诗 | other | other | 不进入天气处理 |
| 帮我看看 | unclear | ask | 先询问具体意图 |
| 帮我查成都明天、北京后天的天气 | 两组日期 | split | 先保留配对，本次不请求单日期输出 |

还有一种重要情况。上一轮的 `previous` 保存完整，但 `history` 在发送前被剪空。此时 `read_evidence` 仍可推出日期，模型收到的却只有“那上海呢？”。如果它返回 `null`，`decide` 会报告日期差异。接下来要检查 `sent` 的内容。程序知道应该是哪天，不等于这次请求已经把日期传到了模型那里。

### 3.7.5 已经拿到了需求，为什么下一章还要学 Function Calling？

观察最后一次输出。它说的是“用户想查成都和南京明天的天气”。里面没有天气数据，也没有一个带调用 ID 的工具请求。

如果你要做一个需求确认页，这就足够了。程序可以让用户检查城市和日期，修改后再提交。若要让模型从应用提供的工具中选择合适的函数并给出调用参数，还需要认识另一种交互形式。

| 要解决的问题 | 模型交给应用的内容 | 应用接下来做什么 |
|---|---|---|
| 把本轮需求显示在确认页上 | 符合格式的回复正文 | 校验、展示或保存 |
| 请模型提出天气工具调用 | 函数名、参数和调用标识等 | 核对调用，再决定是否执行 |

两条路径都可以用 JSON Schema 描述数据。前者约束回复内容，后者可以约束函数参数。直接提供工具定义让模型提出调用也是可行的，无须先执行一轮本章的结构化提取。即使模型已经发出工具请求，天气也要等工具实际执行后才有结果。

到 CH04，我们会从一份模型响应里辨认出它究竟是在回答用户，还是在请求程序执行一个函数。

