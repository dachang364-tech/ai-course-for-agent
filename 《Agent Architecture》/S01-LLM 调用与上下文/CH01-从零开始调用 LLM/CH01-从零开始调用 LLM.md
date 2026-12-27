---
title: "从零开始调用 LLM"
chapter: "CH01"
stage: "S01"
importance: "核心"
mastery: "应用"
mastery_goal: "用 Python 封装一次模型调用，从请求和响应中指出输入、生成内容与用量，并区分正常返回、拒绝和请求失败。"
created_at: "2026-12-27T16:21:41+08:00"
updated_at: "2026-12-27T16:33:34+08:00"
research_refs:
  R004: 1
---
# CH01 从零开始调用 LLM

天气助手第一次收到两座城市的气温，成都 12℃，北京 8℃。它回答“成都更暖，高 4℃”。第二次数据改成成都 7℃，北京 13℃，界面上却还显示成都更暖。

先别急着换模型。程序可能一直在发送第一次的问题，也可能只收到了半段回答，界面还没更新。怎么区分？

🎯 **本章要做出一个能帮你定位问题的模型客户端。** 到最后，你可以拿出一次调用的记录，指出哪些数据发了出去、模型服务返回了什么、用了多少 Token，以及程序凭什么把结果交给用户。

[章节目录](章节目录.md) · [课后单选题](选择题.md)

## 1.1 大模型是如何被应用程序调用的？

### 从一段熟悉的 Python 开始

假设应用已经取得同一时刻、同一单位的两地气温。要回答“哪座城市更暖？相差几度？”，用普通 Python 就可以验证结果。

```python
def compare(cd, bj):
    if cd == bj:
        return "两地气温相同。"
    city = "成都" if cd > bj else "北京"
    return f"{city}更暖，高{abs(cd - bj)}℃。"

print(compare(12, 8))   # 成都更暖，高4℃。
print(compare(7, 13))   # 北京更暖，高6℃。
```

记住这两个结果，稍后可以用它们核对模型的回答。比较两个数字时，这段函数简单又可靠。用户如果改问“我晚上要在外面等车，哪个城市更需要多带件衣服？还缺哪些信息？”，程序还得理解新的意图，判断已有信息能支持什么建议。大语言模型（LLM）可以帮助我们处理这类自然语言任务。

本章先让模型做一件我们能直接核对的事。这样，程序、网络、模型中哪一步出了问题，就容易找到证据。

### 从内存里的数字到远端的模型

把输入组织成一段给模型看的文字，这段文字就是本例的 Prompt（提示内容）。

```python
cd, bj = 12, 8
question = "哪座城市更暖？相差几度？"
prompt = f"成都{cd}℃，北京{bj}℃。{question}"
print(prompt)
# 成都12℃，北京8℃。哪座城市更暖？相差几度？
```

服务商把访问模型的规则公开成 API（应用程序接口）。规则规定请求发往哪里、可以传什么参数、结果以什么结构返回。SDK（软件开发工具包）把这些规则封装为 Python 方法。安装 SDK 后，模型权重依然在服务商的服务器上。

沿下面的箭头看，跨过网络边界的究竟是什么？

```mermaid
sequenceDiagram
    participant A as 本地应用
    participant S as Python SDK
    participant P as 远端 API 服务
    participant M as 模型推理服务
    A->>S: 提交模型名、输入和输出上限
    S->>P: HTTPS 请求
    P->>M: 通过检查后提交推理任务
    M-->>P: 生成结果
    P-->>S: HTTP 响应
    S-->>A: Python 响应对象
```

图中远端是职责示意，省略了内部调度。**跨过网络的是请求中的数据。** 远端不能沿着变量名回到你的电脑里读取 `cd`。弄清这一点，就能理解为什么“程序查到了数据”和“模型获得了数据”需要分别验证。

## 1.2 第一次调用 LLM，拆解完整的请求过程

### 哪一行代码把问题发给了模型？

本地有两个变量。`question` 只有用户的问题，`prompt` 还包含两座城市的气温。决定模型能看到哪些数据的，是传给 `input` 的那个值。

下面用 OpenAI Python SDK 的 Responses API 举例。`OPENAI_API_KEY` 保存身份凭据，`OPENAI_MODEL` 是应用约定的模型名称配置。客户端从环境变量读取凭据。凭据不应出现在提示词或日志里。真实请求可能计费。

```python
import os
from openai import OpenAI

cd, bj = 12, 8
question = "哪座城市更暖？相差几度？"
prompt = f"成都{cd}℃，北京{bj}℃。{question}"

with OpenAI(base_url="https://api.openai.com/v1",
            timeout=30, max_retries=0) as client:
    response = client.responses.create(
        model=os.environ["OPENAI_MODEL"],
        input=prompt,
        max_output_tokens=128
    )
    print(response.output_text)
```

预期语义是“成都更暖，高 4℃”，措辞可能不同。`OpenAI()` 读取凭据并初始化客户端，`responses.create()` 才提交问题。`with` 结束后释放网络资源。关闭自动重试便于观察一次尝试，开启重试时，一次方法调用可能触发多次网络尝试。

### 追踪一条请求

下面是简化后的 HTTP 请求。模型名称和凭据用占位符表示。

```http
POST /v1/responses HTTP/1.1
Host: api.openai.com
Authorization: Bearer ***
Content-Type: application/json

{
  "model": "<模型名>",
  "input": "成都12℃，北京8℃。哪座城市更暖？相差几度？",
  "max_output_tokens": 128
}
```

请求发往 `https://api.openai.com/v1/responses`。第一行的 `POST` 表示提交数据，`Authorization` 用于身份认证，`Content-Type` 说明数据采用 JSON 格式。空行下面的三个字段正好对应 `create()` 的三个参数。

调用时还写了 `timeout=30` 和 `max_retries=0`。为什么在 JSON 里找不到它们？这两个值控制客户端怎样等待和重试，生成内容时用不到它们。

| 你写下的配置 | 在哪一步起作用 | 修改它会发生什么 |
|---|---|---|
| `base_url` | SDK 拼接资源路径 | 改变请求目的地 |
| `api_key` | 认证请求头 | 改变认证凭据，不应拼进 Prompt |
| `timeout`、`max_retries` | 客户端等待和重试 | 影响何时停止等待、是否再次尝试 |
| `model` | 请求体 | 指定模型，需检查参数支持情况 |
| `input` | 请求体 | 改变模型本轮获得的任务和资料 |
| `max_output_tokens` | 请求体 | 限制输出预算，不要求模型恰好用完 |
| `temperature` | 支持时可显式传入请求体 | 调整生成采样的随机性 |

### 为什么气温变了，发出去的问题却没变？

回到开头的故障。第二次调用前，应用确实把成都更新到了 7℃，北京更新到了 13℃。即使调试器显示 `prompt` 完全正确，下面的请求仍然缺少气温。

```python
question = "哪座城市更暖？相差几度？"
prompt = f"成都{cd}℃，北京{bj}℃。{question}"

# 这里传入的是原始问句，组装好的 prompt 没有被使用。
payload = {"model": os.environ["OPENAI_MODEL"], "input": question, "max_output_tokens": 128}
```

把 `"input": question` 改成 `"input": prompt`，再对照两组数据，差别就很清楚了。

| 传给 input 的值 | 第一组实际发送 | 第二组实际发送 |
|---|---|---|
| 完整输入 | 成都12℃，北京8℃。哪座城市更暖？相差几度？ | 成都7℃，北京13℃。哪座城市更暖？相差几度？ |
| 仅用户问题 | 哪座城市更暖？相差几度？ | 哪座城市更暖？相差几度？ |

第二行中，模型连需要比较哪两座城市都不知道。**排查输入问题时，先核对最终请求体里的 `input`。** 再低的采样温度也不能补回遗漏的数据。

### Temperature 改变了什么？

假定模型要补全“成都比北京更加……”，为简化计算只考虑“暖和、温暖、舒适”三个候选项。温度为 1 时，假设其概率分别为 0.7、0.2、0.1。把温度降到 0.5 后，哪一项的优势会扩大？

在标准温度采样中，把原始得分 $z_i$ 除以正数 $T$ 后再用 softmax 归一化。已知原概率 $p_i=e^{z_i}/\sum_j e^{z_j}$ 时，$p_i^{1/T}$ 与 $e^{z_i/T}$ 只差一个所有候选项共有的因子，归一化时会抵消。因此可以直接用原概率复算。

$$
p_i(T)=\frac{p_i^{1/T}}{\sum_j p_j^{1/T}}
$$

取 $T=0.5$，指数为 2。先平方得到 0.49、0.04、0.01，合计 0.54。第一项变为 $0.49/0.54≈90.74\%$。第一项与第二项的比值也从 3.5 增至 12.25。

```python
t = 0.5
weights = [p ** (1 / t) for p in (0.7, 0.2, 0.1)]
probs = [w / sum(weights) for w in weights]
```

把同一组概率分别代入三个温度值，观察第一项的变化。

| T | 暖和 | 温暖 | 舒适 |
|---|---:|---:|---:|
| 0.5 | 90.74% | 7.41% | 1.85% |
| 1.0 | 70.00% | 20.00% | 10.00% |
| 2.0 | 52.29% | 27.95% | 19.76% |

较低的温度让高概率项更占优势。若高概率项恰好是错误答案，降低温度也会让这个错误更容易被选中。该推演假设没有其他采样限制，不能据此推断真实服务的内部概率。真实模型可能限制此参数，首次调用可省略它。

现在回看 `max_output_tokens=128`。它控制生成预算。若只需要 20 个 Token 就完成，剩余预算无需用完。若需要 200 个，回答可能在半句中断。下一步就要从返回对象中区分“实际用了多少”和“到底有没有生成完”。

## 1.3 大模型返回了什么？解析响应与 Token 用量

### 同一次调用，三种观察方式

同一份回答可以从三个层面观察。HTTP 层告诉我们请求得到了怎样的响应，SDK 将响应体解析成 Python 对象，应用再从中取出要显示的文字。

假设这次请求返回 HTTP 200，下面是简化的响应体。用量采用便于计算的教学数字。

```json
{
  "id": "resp_demo",
  "object": "response",
  "status": "completed",
  "output": [
    {
      "id": "msg_demo",
      "role": "assistant",
      "type": "message",
      "status": "completed",
      "content": [
        {"type": "output_text", "text": "成都更暖，高4℃。", "annotations": []}
      ]
    }
  ],
  "usage": {"input_tokens": 120, "output_tokens": 30, "total_tokens": 150}
}
```

把 `response` 简记为 `r`，从最外层往里找那句话。

| Python 表达式 | 当前拿到什么 | 此时能知道什么 |
|---|---|---|
| `r.id` | `resp_demo` | 这份响应的标识 |
| `r.status` | `completed` | 这次生成进入完成状态 |
| `r.output[0]` | `msg_demo` 对应的消息对象 | 样本中第一项为助手消息 |
| `r.output[0].content[0]` | 一个文本块 | 类型是 `output_text` |
| `r.output[0].content[0].text` | 成都更暖，高4℃。 | 该块里的文字 |
| `r.usage` | 计量对象 | 这次响应报告的 Token 用量 |

🔍 **原始 JSON 顶层找不到 `output_text`，为什么 Python 能读 `r.output_text`？**

它是 SDK 提供的便捷属性。以 OpenAI Python SDK 1.107.1 为例，下列代码展开了关键操作。

```python
texts = []
for item in r.output:
    if item.type == "message":
        for block in item.content:
            if block.type == "output_text":
                texts.append(block.text)
answer = "".join(texts)
assert answer == r.output_text
```

若两个块分别是“成都更暖，”和“高4℃。”，用固定下标只读第一块会丢掉温差。遍历后拼接才能得到整句。若唯一的块是 `refusal`，列表就是空的，拼接结果为 `""`。这个操作会丢掉拒绝原因，也没有检查响应状态。

### 为什么一句短回答会有三个用量数字？

模型接收和生成的是 Token 序列。分词器把文本转换成一串标识，同一个词可能对应多个 Token。中文字符数、Python 的 `len(text)` 和计费用量没有固定换算比例。

这里的 120、30 和 150 是为方便复算而设定的用量，不能从上面那句回答直接推出。

- `input_tokens = 120`，服务报告本次输入用了 120 个 Token。
- `output_tokens = 30`，服务报告输出用了 30 个 Token。
- `total_tokens = 150`，本次合计 $120+30=150$。

假设某个支持推理的模型另行报告这 30 个输出 Token 中有 10 个推理 Token，那么总量仍是 150。再加 10 就重复计算了。也不能直接用看得见的字数倒推出推理用量。

### 上下文窗口、输出上限和账单各回答什么问题？

假设有一个教学模型，窗口最多容纳 256 个 Token，本次输入占 120 个，暂不考虑额外开销或自动截断。留给输出的空间是 $256-120=136$。我们还设置了 128 的输出上限，最多只能用到两者中较小的 128。

现在把输入扩展到 220，窗口只剩 36。即使请求里还写着 128，也无法把 128 个新 Token 全部放入这个窗口。具体服务可能拒绝超限请求，或按其配置截断。这里算的是容量约束，无法据此预测某次 API 会返回哪一种状态。

| 指标 | 回答的问题 | 第一次示例 |
|---|---|---|
| 上下文窗口 | 输入和生成合计能容纳多少？ | 假定 256 |
| 输出上限 | 这次允许生成多少？ | 设置 128 |
| 实际用量 | 这次报告用了多少？ | 输入 120、输出 30 |

### 🧮 同样是 150 个 Token，费用一定相同吗？

假设无缓存、无额外费项，每百万输入 Token 收 2 美元，每百万输出 Token 收 8 美元。设输入量为 $I$、输出量为 $O$，金额单位为美元。

$$
C=\frac{2I+8O}{1\,000\,000}
$$

1. 输入部分为 $120×2/1\,000\,000=0.00024$ 美元。
2. 输出部分为 $30×8/1\,000\,000=0.00024$ 美元。
3. 合计为 $0.00048$ 美元。

如果总量仍是 150，改为输入 90、输出 60，费用变为 $(180+480)/1\,000\,000=0.00066$ 美元。总量没变，较贵的输出多了 30 个。

如果保持输入 120 不变，只把输出从 30 增至 60，费用就从 0.00048 变为 0.00072 美元。多出的 30 个输出 Token 单独贡献 0.00024 美元。

真实估算要看模型、价格档位、缓存用量和其他费项。没有拿到 `usage` 时，应记录“未知”，不能把它当作零消耗。

## 1.4 如何判断一次 LLM 调用是否成功？

### 两个会骗过简单判断的样本

假设天气助手采用了这样一条规则。

```python
if response.output_text:
    show_answer(response.output_text)
```

现在让程序分别收到以下两份数据。左边是响应状态，右边是消息中的内容块。

| 状态 | 内容块 | `output_text` | 上述程序的表现 |
|---|---|---|---|
| `completed` | `refusal`，带拒绝说明 | 空字符串 | 没有展示任何原因 |
| `incomplete` | `output_text`，内容是“成都” | 成都 | 把半句当成答案 |

第一种情况下，模型给出了明确的拒绝，SDK 聚合文本时跳过了拒绝块。第二种情况下，输出预算耗尽前已经生成了两个字，SDK 如实保留了它们。两次错误都发生在应用解释返回值的环节。

### 分三层判断，前一层决定下一层能看什么

```mermaid
flowchart TD
    A[发起调用] --> B{拿到响应对象？}
    B -->|捕获请求异常| C[区分认证、超时和其他请求错误]
    B -->|是| D{整体状态}
    D -->|incomplete| E[保留部分文本和原因]
    D -->|failed| F[记录生成失败]
    D -->|其他未完成状态| G[暂不交付]
    D -->|completed| H{含拒绝块？}
    H -->|有| I[返回拒绝说明]
    H -->|无| J{有可用文本？}
    J -->|无| K[标记无文本]
    J -->|有| L[返回候选回答]
```

**第一层看请求。** 例如认证失败，SDK 抛出 `AuthenticationError`。此时赋值语句没有正常结束，程序不能继续假设 `response` 已经存在。读超时则说明客户端没有按时得到结果，无法判断远端是否已经处理请求。

**第二层看整体状态。** HTTP 200 只说明 HTTP 请求得到了成功响应。若对象的 `status` 是 `incomplete`，检查 `incomplete_details.reason`。本例为 `max_output_tokens`，可以缩短回答要求或在允许范围内增加预算。其他原因需要按实际字段处理。

**第三层看内容。** 本章只交付纯文本。我们的客户端遇到拒绝块就优先报告拒绝，即使旁边还有文本也不判为正常。若没有拒绝也没有可用文本，保留 `no_text` 供调用方检查。将来接入工具后，还要识别工具请求。

### 同一个问题，七种返回

假设用户每次都问两城温差。即使输入完全相同，程序也可能需要给出不同的处理结果。中间一列是天气助手自己定义的状态名。

| 观察到的情况 | 返回状态 | 应用可以采取的动作 |
|---|---|---|
| 完整文本 | `ok` | 交给业务层核对城市和温差 |
| 已完成，含拒绝块 | `refused` | 说明拒绝原因 |
| 仅生成“成都” | `incomplete` | 保留草稿，检查截断原因 |
| 完成但没有文本块 | `no_text` | 检查输出项类型 |
| 响应内报告生成失败 | `failed` | 查看错误代码 |
| HTTP 401 | `auth_error` | 检查凭据和项目配置 |
| 读取超时 | `timeout` | 提示结果未知，避免直接假定远端未执行 |

以生成中断为例，假设已经收到了“成都”两个字，服务还报告了用量和中断原因。一个有用的返回值可以保留这些信息。

```python
Result(
    status="incomplete",
    text="成都",
    usage={"input_tokens": 120, "output_tokens": 30, "total_tokens": 150},
    detail="max_output_tokens"
)
```

界面根据 `status` 暂缓展示，开发者根据 `detail` 排查原因，计费模块仍能读取 `usage`。如果客户端只返回“成都”，这三种判断都失去了依据。

即使状态为 `ok`，业务层也还有一步要做。成都 12℃、北京 8℃ 时，“北京高 4℃”是一句完整的话，但它把城市说反了。

## 1.5 Streaming 流式输出的工作原理

### 用户看到第一个字时，程序知道答案已经完成了吗？

非流式调用里，应用等待 `create()` 返回完整对象，再一次读取答案。流式调用里，程序可以边接收边显示。它的直接收益是让用户更早看到进展，整个任务的完成时间仍取决于模型和网络等因素。

在 Responses API 中，设置 `stream=True` 后，客户端可以在同一条 HTTP 响应中持续接收服务端发送事件（SSE）。服务端把事件名和数据写进响应流，以空行分隔事件。下面省略了标识符和序号。

```text
event: response.output_text.delta
data: {"type":"response.output_text.delta","delta":"成都"}

event: response.output_text.delta
data: {"type":"response.output_text.delta","delta":"更暖，高4℃。"}

```

SDK 将事件解析成 Python 对象。这里的 `delta` 是本次新增的文本片段，一次增量可能包含多个字符，不能用事件个数估算 Token 数。

### 从第一个片段到完整答案

假设两次请求的预览都显示了“成都更暖，高4℃。”。第一次收到了整体完成事件，第二次在文本块结束后断线。界面上看到的字一模一样，程序如何区分它们？

把显示中的内容放进 `preview`，把整体完成事件携带的响应放进 `final`。以下是客户端收到事件时的核心处理逻辑。

```python
preview, final = "", None
with client.responses.create(model=model, input=prompt, stream=True) as stream:
    for event in stream:
        if event.type == "response.output_text.delta":
            preview += event.delta
        elif event.type == "response.completed":
            final = event.response
```

沿第一条路径追踪，只有最后一步给 `final` 赋了值。

| 收到的事件 | 屏幕预览 | 能否把回答标为完成 |
|---|---|---|
| 第一个 `delta` | 成都 | 还在接收 |
| 第二个 `delta` | 成都更暖，高4℃。 | 文字看起来完整，仍需等待 |
| `response.output_text.done` | 成都更暖，高4℃。 | 只确认当前文本块结束 |
| `response.completed` | 成都更暖，高4℃。 | 对最终响应做内容判定，本例为 `ok` |

第二条路径在第三行之后结束。即使标点齐全、温差也正确，`final` 仍为 `None`。应用可以保留已有预览，但不能确认整次响应已经完成。

> [!IMPORTANT]
> **预览可以边收边显示，正式结果要有完成依据。** 不要把结束事件携带的完整文本再追加一次，否则会重复显示。若提前断流，保留预览并标记未确认。

除了正常完成和提前结束，服务还可能明确报告失败或未完成，真实网络中断也可能抛出异常。接入线上流时应单独处理这些信号。对只需要最终结果的后台任务，非流式客户端更容易实现和测试。

## 1.6 综合实践：从零封装一个 LLM Client

### 先决定业务代码需要什么

假设有两个页面都需要访问模型。气温比较页想判断温差，穿衣建议页想给出建议。它们要发送的文字不同，但认证、请求方法、异常分类和用量读取完全一样。

如果每个页面都只接收一个字符串，空字符串究竟表示拒绝、无文本还是超时？一旦这些信息被丢掉，页面就无法恢复它们。先定义一个能保留区别的结果对象，再写调用方法。

```python
from dataclasses import dataclass

@dataclass
class Result:
    status: str
    text: str = ""
    usage: dict | None = None
    detail: str = ""
```

`status` 是应用的判断，`text` 保存生成文字或残缺片段，`usage` 保存有依据的用量，`detail` 保存拒绝说明、异常提示或未完成原因。`None` 表示服务没有提供可用计量。

### 让调用和结果判定各自负责一件事

上一节的流式调用拿到 `final` 后，还要判断有没有拒绝块。普通调用也要做同样的判断。我们把这部分写成一个只接收响应对象的函数，两条路径就能共用它。

```python
def classify(r):
    usage = r.usage.model_dump(exclude_none=True) if r.usage else None
    # 残缺文本可以保留供诊断，不能按正常答案展示。
    if r.status == "incomplete":
        reason = getattr(r.incomplete_details, "reason", None)
        return Result("incomplete", r.output_text, usage, reason or "原因未知")
    if r.status == "failed":
        return Result("failed", usage=usage, detail=getattr(r.error, "code", None) or "未知")
    if r.status != "completed":
        return Result("unfinished", usage=usage, detail=str(r.status))

    # 本章约定，只要含拒绝块就优先报告拒绝。
    for item in r.output:
        if item.type == "message":
            for block in item.content:
                if block.type == "refusal":
                    return Result("refused", usage=usage, detail=block.refusal)
    if not r.output_text.strip():
        return Result("no_text", usage=usage)
    return Result("ok", r.output_text, usage)
```

这里的顺序很重要。判断 `incomplete` 必须早于读取正文，否则“成都”两个字就可能通过检查。判断 `refusal` 也必须早于判断空文本，否则会丢掉拒绝原因。

### 把一次调用封装成 ask

`classify` 只处理已经拿到的响应。如果在等待响应时就超时了，程序根本没有对象可以传给它。这类异常由发起请求的 `ask` 处理。

```python
import openai

class LLMClient:
    def __init__(self, client, model):
        self.client = client
        self.model = model

    def ask(self, prompt):
        try:
            r = self.client.responses.create(
                model=self.model, input=prompt, max_output_tokens=128
            )
        except openai.AuthenticationError:
            return Result("auth_error", detail="检查项目凭据")
        except openai.APITimeoutError:
            return Result("timeout", detail="远端结果未知")
        except openai.APIStatusError as exc:
            return Result("http_error", detail=str(exc.status_code))
        except openai.APIConnectionError:
            return Result("connection_error")
        return classify(r)
```

构造函数保存客户端和模型名，`ask` 每次接收新的问题。认证失败和超时放在更宽泛的异常之前，调用方就能分别决定是检查凭据，还是提示请求结果未知。

### 同一客户端，两个不同的问题

假设 `client` 已经完成初始化，`model` 保存模型名。应用每次都从当轮数据重新组装输入。

```python
llm = LLMClient(client, model)
for cd, bj in [(12, 8), (7, 13)]:
    prompt = f"成都{cd}℃，北京{bj}℃。哪座城市更暖？相差几度？"
    result = llm.ask(prompt)
    if result.status == "ok":
        print(result.text)
    else:
        print(result.status, result.detail)
```

两次调用复用了连接配置，但输入发生了变化。用 1.1 的比较函数可以独立算出预期结果。

| 成都 | 北京 | 正确的比较结果 |
|---:|---:|---|
| 12℃ | 8℃ | 成都高 4℃ |
| 7℃ | 13℃ | 北京高 6℃ |
| 9℃ | 9℃ | 气温相同 |

第三行揭示了另一个容易漏掉的条件。如果程序只写了“成都更暖”和“北京更暖”两个分支，即使温差算对了，也可能输出“北京更暖，高 0℃”。**核对回答时，城市、温差和相等条件都要符合输入。**

### 回到开头的故障

第二次还显示“成都更暖”时，可以根据观察结果决定下一步检查哪里。

| 观察到的证据 | 可以定位到的环节 |
|---|---|
| 第二次请求仍是 12℃ 和 8℃ | 回查数据刷新、Prompt 组装和传参 |
| 请求已变成 7℃ 和 13℃，响应只有“北京”，状态为未完成 | 检查截断原因及界面是否仍在显示旧结果 |
| 请求正确，完整响应却说成都更暖 | 用确定性比较函数核对生成结果，检查输入中是否有冲突信息 |
| 响应和 `Result` 都是北京，页面仍显示成都 | 检查页面取值、缓存及响应到达顺序 |

最后留意一个边界。刚才第二次输入重新写了两座城市和温度。如果用户接着只问“那我去更冷的那座城市该穿什么？”，本章的 `ask` 只会发送这句新问题。模型从哪里知道“那座城市”指的是谁？这就是 CH02 要解决的多轮上下文问题。

[打开五道单选题](选择题.md) · [返回课程大纲](../../S00-大纲/README.md#ch01)

### 延伸阅读

- [官方快速入门](https://developers.openai.com/api/docs/quickstart/) 与 [OpenAI Python SDK 1.107.1](https://github.com/openai/openai-python/tree/v1.107.1) 可用于核对客户端配置和响应处理。
- [上下文窗口](https://developers.openai.com/api/docs/guides/conversation-state/) 与 [价格表](https://developers.openai.com/api/docs/pricing/) 可用于核对模型限制和实际费率。
- [流式响应指南](https://developers.openai.com/api/docs/guides/streaming-responses/) 说明事件语义和响应完成条件。
