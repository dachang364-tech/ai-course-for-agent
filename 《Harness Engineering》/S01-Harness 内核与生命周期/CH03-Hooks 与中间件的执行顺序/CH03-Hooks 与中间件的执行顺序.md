---
title: "Hooks 与中间件的执行顺序"
chapter: "CH03"
stage: "S01"
importance: "重要"
mastery: "应用"
mastery_goal: "给模型和工具调用加入前后处理，验证拒绝、异常和取消时哪些处理仍会执行。"
created_at: "2026-12-29T14:48:00+08:00"
updated_at: "2026-12-29T14:59:31+08:00"
research_refs:
  R003: 1
---
# CH03 Hooks 与中间件的执行顺序

## 3.1 Hook 与 Middleware 是怎么产生的

CH02 的错日案例中，动作 `a2` 请求的是 1 月 15 日，工具却返回了 14 日的数据。现在重新模拟一次两城查询，仍把北京这次动作编号为 `a2`。为了单独观察执行顺序，本章把两城的请求和返回日期都设为 1 月 14 日。现在用户问，“刚才北京那次查询，天气服务真的收到请求了吗？”

你翻开日志，只找到一行。

```text
a2  请求查询北京天气
```

这行字写在哪里，决定了它能回答什么问题。如果它写在读取模型回复之后，我们只能证明模型提出过查询。即使写在工具函数第一行，也只能证明本地函数开始执行。要证明远端收到了请求，还需要能关联这次调用的服务端记录或确认。本章使用本地天气工具，先把问题限定为**本地工具到底执行了几次**。

### 3.1.1 一次工具请求里有几个值得观察的时刻

沿用上一章的控制器。为方便观察，只保留模型提出一次查询、控制器转交工具这段过程。这里先假设组件都正常返回。示例把 CH02 的 `action.action_id`、`action.request.city` 简写为 `action.id`、`action.city`，等待中的 `pending` 也采用这个简化结构。

```python
reply = model.respond(messages)
action = parse_action(reply)
observation = tool.execute(action)
```

如果希望知道模型和工具分别执行了几次，可以在两次调用前后各加一条记录。

```python
record("model_started")
reply = model.respond(messages)
record("model_succeeded")

action = parse_action(reply)
record("tool_started", action.id)
observation = tool.execute(action)
record("tool_succeeded", action.id)
```

这里约定模型成功表示收到了符合接口约定的回复。模型可能给出直接回答，也可能提出工具请求。只有后一种情况才会走到图中的工具分支。

```mermaid
flowchart TD
    M[调用模型] --> R[收到模型回复]
    R --> D{提出工具请求？}
    D -->|否| V[交给验证器]
    D -->|是| A[登记动作 a2]
    A --> P{授权通过？}
    P -->|否| N[记录拒绝]
    P -->|是| T[进入天气工具]
    T --> O[返回北京 8 ℃]
    classDef ask fill:#FFF2D5,stroke:#B57819,color:#694007
    classDef stop fill:#FDE8E8,stroke:#B94444,color:#7F2020
    classDef ok fill:#DBF5EB,stroke:#238064,color:#124D40
    class D,P ask
    class N stop
    class O ok
```

图中加入了一个新条件，工具执行前需要检查权限。从模型回复到工具入口，中间已经多了两个可能停止的地方。即使模型成功回复了一次，天气工具仍然可能执行零次。

如果接下来还要统计耗时、更新界面进度、汇总每个工具的调用次数，控制器里很快会出现多组类似的代码。更麻烦的是，模型和工具各有一套记录逻辑。比如只给工具新增了“拒绝”记录，模型入口也开始检查权限时，就得再改一次。

我们可以先把两件事分开。控制器知道**什么时候发生了什么**，日志和计数器各自知道**收到通知后要做什么**。

### 3.1.2 把观察动作挂到生命周期上

假设控制器在关键时刻调用一个函数。我们事先把需要执行的处理函数登记好，等那个时刻到来，再由控制器调用。这种预留给外部逻辑的接入点叫作 Hook，中文常叫`“钩子”`。登记进去的函数叫作`回调`。

下面的例子只给工具成功这个时刻登记两个回调。一个留下记录，一个累计成功次数。

```python
events = []
successes = []

def record_success(action_id):
    events.append(("tool_succeeded", action_id))

def count_success(action_id):
    successes.append(action_id)

hooks = {"tool_succeeded": [record_success, count_success]}

def emit(name, action_id):
    for callback in hooks.get(name, []):
        callback(action_id)
```

控制器核对动作标识和结果后，执行下面这行代码。

```python
emit("tool_succeeded", "a2")
```

顺着 `emit` 的循环走一遍。

| 当前执行位置 | events | successes |
|---|---|---|
| 调用前 | 空 | 空 |
| 第一个回调执行后 | [("tool_succeeded", "a2")] | 空 |
| 第二个回调执行后 | [("tool_succeeded", "a2")] | ["a2"] |

如果本次只想保留日志，从列表中移除 `count_success` 即可。控制器触发通知的位置保持不变。同样，也可以在模型成功时触发 `emit("model_succeeded", "m1")`，用另一个列表处理模型事件。

这里有个容易忽略的区别。CH02 的事件记录保存了过去发生的事实，Hook 则提供了执行代码的机会。只有登记了负责保存的回调，刚才的内存列表才会留下相应记录。

🧠 **先预测一下**。如果在工具执行前登记一个权限回调，让它返回 `False`，能否阻止工具执行？

```python
def check_permission(action_id):
    return False

hooks["tool_requested"] = [check_permission]
emit("tool_requested", "a2")
observation = tool.execute(action)
```

答案藏在这一行。

```python
callback(action_id)
```

回调确实返回了 `False`，但循环没有接收它，控制器也没有根据它做判断。只要回调正常结束，下一条语句仍会调用工具。

有些系统会定义能够否决操作的 Hook，要求调用方读取回调结果。遇到这样的系统，可以直接查两处代码。回调返回了什么？最终决定是否调用工具的地方如何使用这个值？本章的通知型 Hook 忽略返回值，并假设回调自身不抛错。若回调抛出异常，这个简单循环同样会中断。

### 3.1.3 把是否继续执行的决定交给中间件

现在我们想让权限检查直接决定是否执行天气工具。最简单的写法是把天气查询放进授权函数。

```python
def weather():
    print("查询北京天气")
    return 8

def authorized_weather(allowed):
    if not allowed:
        return "denied"
    return weather()
```

这次拒绝能够生效，因为所有经过这个函数的调用，都需要先通过 `if` 才能到达 `weather()`。

如果还想把同样的检查用于检索工具，可以让调用方把下一步要执行的函数传进来。

```python
def authorize(call_next, allowed):
    if not allowed:
        return "denied"

    result = call_next()
    print("授权层收到结果")
    return result

result = authorize(weather, allowed=True)
```

这种包裹一次调用、可以在调用前后处理数据并决定是否继续的组件，就是本章使用的 Middleware（中间件）。这里用字符串表示拒绝，先观察控制流。3.3 会把拒绝和成功改成可明确区分的结果。

| 要完成的任务 | 接入位置 | 决定结果的代码 |
|---|---|---|
| 每次模型回复后更新计数 | 成功 Hook | 由控制器发出通知 |
| 没有权限时阻止工具调用 | 授权中间件 | 拒绝时不调用下一层 |
| 测量授权和工具的总耗时 | 包住两者的计时中间件 | 在调用前后读取时间 |

现在我们既需要检查权限，又希望把权限检查所花的时间算进去。两个中间件都要在天气查询前后做事，该由谁先接手这次调用？

## 3.2 多层中间件的执行顺序

上一节，我们给天气查询工具增加了中间件。现在，假设这个工具有两个新的需求。

- **耗时统计**：记录一次天气查询花费了多长时间。
- **权限检查**：检查当前用户是否有权查询指定城市的天气。

我们分别实现了两个中间件。

| 中间件 | 调用前 | 调用后 |
|---|---|---|
| `timing` | 开始计时 | 结束计时，计算耗时 |
| `authorize` | 检查用户权限 | 记录授权请求的执行结果 |

控制器准备查询北京 1 月 14 日的天气，天气工具会返回 8 ℃。假设权限检查通过，两个中间件均正常执行。

现在有一个问题:如果先注册 `timing`，再注册 `authorize`，下面哪一种执行顺序是正确的？

| 步骤 | ❌顺序 A | ✅顺序 B |
|---|---|---|
| 1 | 开始计时 | 开始计时 |
| 2 | 检查权限 | 检查权限 |
| 3 | 查询天气 | 查询天气 |
| 4 | 结束计时 | 记录授权请求的执行结果 |
| 5 | 记录授权请求的执行结果 | 结束计时 |

两种顺序的前三步完全相同，区别出现在天气工具返回结果之后。

在本节采用的中间件实现中，正确答案是**顺序 B**。

为什么先进入的计时中间件，反而最后才执行完毕？

我们从最普通的 Python 函数调用开始看。

### 3.2.1 先看两个普通函数是怎么嵌套调用的

暂时不考虑中间件，我们直接写三个函数。

```python
def weather():
    print("查询北京天气")
    return 8


def authorize():
    print("授权通过")

    result = weather()

    print("授权层收到结果")
    return result


def timing():
    print("开始计时")

    result = authorize()

    print("结束计时")
    return result


temperature = timing()
print("气温：", temperature, "℃")
```

这里暂时把授权和计时简化为打印操作，方便观察执行顺序。

程序的输出如下。

```text
开始计时
授权通过
查询北京天气
授权层收到结果
结束计时
气温： 8 ℃
```

我们沿着代码执行一次。

**第一步，进入 `timing()`。**

```python
def timing():
    print("开始计时")
    result = authorize()
    print("结束计时")
    return result
```

程序打印“开始计时”，随后执行下面这行代码。

```python
result = authorize()
```

此时 `result` 还没有得到任何值。Python 需要先执行完 `authorize()`，才能完成这次赋值。

因此，`timing()` 后面的“结束计时”暂时不会执行。

**第二步，进入 `authorize()`。**

```python
def authorize():
    print("授权通过")
    result = weather()
    print("授权层收到结果")
    return result
```

授权通过后，程序又遇到了一次函数调用。

```python
result = weather()
```

同样，`authorize()` 需要等待 `weather()` 返回。

此时，有两个函数都还没有执行完。

- `timing()` 正在等待 `authorize()`。
- `authorize()` 正在等待 `weather()`。

**第三步，进入 `weather()`。**

```python
def weather():
    print("查询北京天气")
    return 8
```

天气工具完成查询，返回整数 `8`。

接下来，这个 `8` 应该交给谁？

直接调用 `weather()` 的是 `authorize()`，所以结果首先回到 `authorize()`。

```python
result = weather()        # result 得到 8
print("授权层收到结果")
return result             # 将 8 返回给 timing()
```

等 `authorize()` 执行完毕，`timing()` 才能继续执行。

```python
result = authorize()      # result 得到 8
print("结束计时")
return result             # 将 8 返回给调用方
```

把整个过程画成时序图，就能看到每一次调用和返回的对应关系。

```mermaid
sequenceDiagram
    participant C as 控制器
    participant T as timing
    participant A as authorize
    participant W as weather

    C->>T: 调用 timing()
    activate T
    Note over T: 开始计时

    T->>A: 调用 authorize()
    activate A
    Note over A: 授权通过

    A->>W: 调用 weather()
    activate W
    Note over W: 查询北京天气

    W-->>A: 返回 8
    deactivate W
    Note over A: 授权层收到结果

    A-->>T: 返回 8
    deactivate A
    Note over T: 结束计时

    T-->>C: 返回 8
    deactivate T
```

图中每一条向右的实线都发起了一次函数调用，每一条向左的虚线都把结果返回给直接调用它的函数。

💡 **先调用的函数，需要等待自己调用的函数执行完毕，才能继续执行剩余代码。**

这就是多层中间件执行顺序的基础。

### 3.2.2 为什么会有 `next()`？

上面的代码已经实现了我们需要的执行顺序，但它有一个明显的问题。仔细看计时函数。

```python
def timing():
    print("开始计时")
    result = authorize()
    print("结束计时")
    return result
```

这里直接写死了 `authorize()`。

如果明天需要统计模型调用的耗时，应该怎么办？我们当然可以再写一个函数。

```python
def model_timing():
    print("开始计时")
    result = model.respond()
    print("结束计时")
    return result
```

如果还要统计数据库查询、知识库检索和代码执行的耗时，就需要继续编写更多相似的函数。实际上，计时逻辑只关心三件事。

1. 什么时候开始。
2. 执行哪个操作。
3. 什么时候结束。

其中，只有第二件事会随着使用场景发生变化。

Python 允许我们把函数作为参数传递。因此，可以把这个会变化的部分提取出来。

```python
def timing(call_next):
    print("开始计时")

    result = call_next()

    print("结束计时")
    return result
```

现在，我们可以把天气查询函数传进去。

```python
temperature = timing(weather)
```

执行时，参数 `call_next` 指向的就是 `weather` 函数。因此，这行代码：

```python
result = call_next()
```

在这一次调用中，等价于：

```python
result = weather()
```

下一次，我们也可以传入另一个函数。

```python
response = timing(model.respond)
```

假设 `model.respond` 不需要额外参数，此时 `call_next()` 执行的就是模型调用。

| 调用方式 | `call_next` 指向 | 实际执行的操作 |
|---|---|---|
| `timing(weather)` | `weather` | 查询天气 |
| `timing(model.respond)` | `model.respond` | 调用模型 |
| `timing(search)` | `search` | 执行检索 |

这就是许多中间件框架中 `next()` 的基本含义。

**`next` 是当前中间件用来调用下一层处理逻辑的入口。**

不同框架可能将它命名为 `next`、`call_next`、`handler` 或 `proceed`。具体接口有所不同，但理解这类中间件时，首先要弄清楚当前拿到的函数究竟会执行什么。

> [!NOTE]
> 本节使用 `call_next` 作为参数名，避免与 Python 内置的 `next()` 函数混淆。这里的 `call_next` 是我们自己传入的可调用对象。

### 3.2.3 两个中间件是怎么连接起来的？

现在，我们把授权检查也改造成中间件。

```python
def authorize(call_next):
    print("授权通过")

    result = call_next()

    print("授权层收到结果")
    return result
```

计时中间件保持不变。

```python
def timing(call_next):
    print("开始计时")

    result = call_next()

    print("结束计时")
    return result
```

天气工具仍然负责返回查询结果。

```python
def weather():
    print("查询北京天气")
    return 8
```

三个函数都有了，但它们之间还没有建立调用关系，我们希望实现下面的结构。

```mermaid
flowchart LR
    C[控制器] --> T[计时中间件]
    T -->|call_next| A[授权中间件]
    A -->|call_next| W[天气工具]

    classDef normal fill:#EAF2FF,stroke:#4776AA,color:#17385C
    classDef auth fill:#FFF2D5,stroke:#B57819,color:#694007
    classDef tool fill:#DBF5EB,stroke:#238064,color:#124D40
    class C,T normal
    class A auth
    class W tool
```

先来看最里面的一层。授权通过之后，需要执行天气工具，因此可以这样写：

```python
authorize(weather)
```

接下来，我们希望计时中间件能够执行整个授权过程，一个容易想到的写法是：

```python
timing(authorize(weather))
```

这段代码有问题。Python 在调用 `timing()` 之前，需要先计算它的参数。因此，实际发生的事情是：

```python
# 第一步，立即执行授权检查和天气查询
result = authorize(weather)

# 第二步，将返回值 8 传给 timing
timing(result)
```

于是 `timing()` 内部的 `call_next` 得到的是整数 `8`。

```python
result = call_next()
```

相当于尝试执行：

```python
result = 8()
```

最终会出现错误。

```text
TypeError: 'int' object is not callable
```

⚠️ **我们需要传递的是一个稍后可以执行的函数，而这里提前执行了函数，把执行结果传了进去。**

要解决这个问题，可以增加一个函数。

```python
def authorized_weather():
    return authorize(weather)
```

然后将它交给计时中间件。

```python
temperature = timing(authorized_weather)
```

注意，传入的是 `authorized_weather`，后面没有括号。此时，两个中间件里的 `call_next` 分别指向不同的函数。

| 所在位置 | `call_next` 实际指向 | 调用后会发生什么 |
|---|---|---|
| `timing` 内部 | `authorized_weather` | 执行授权检查及后续操作 |
| `authorize` 内部 | `weather` | 查询北京天气 |

同样一行 `call_next()`，放在不同的中间件里，就会进入不同的下一层。如果熟悉 Python 的匿名函数，也可以将上面的写法简化成：

```python
temperature = timing(
    lambda: authorize(weather)
)
```

这里的 `lambda` 创建了一个函数。只有当 `timing` 内部执行 `call_next()` 时，授权检查才真正开始。

### 3.2.4 手写一个最小中间件执行器

现在只有两个中间件，手动连接它们还比较简单。假设后续又增加了日志记录、请求校验和缓存查询，代码就可能变成这样。

```python
result = timing(
    lambda: logging_middleware(
        lambda: authorize(
            lambda: validate(
                lambda: cache(weather)
            )
        )
    )
)
```

每增加一个中间件，都需要修改这段嵌套代码。作为 Harness 的开发者，我们更希望通过一个列表声明执行顺序。

```python
middlewares = [
    timing,
    authorize,
]
```

再由 Harness 自动把这些中间件和天气工具连接起来。

```python
query = compose(middlewares, weather)

temperature = query()
```

这里需要解决的核心问题是，如何让 `compose()` 自动生成前面手写的嵌套调用关系。

#### 第一步，把一个中间件和下一层绑定起来

我们先写一个辅助函数。

```python
def bind(layer, inner):

    def run():
        return layer(inner)

    return run
```

这个函数接收两个参数。

- `layer` 是当前要增加的中间件。
- `inner` 是当前中间件内部需要执行的函数。

假设我们这样调用：

```python
query = bind(authorize, weather)
```

将两个参数代入 `bind()`，可以把返回的函数理解为：

```python
def run():
    return authorize(weather)
```

此时，`query` 指向这个新生成的 `run` 函数。

只有执行下面这行代码，授权检查和天气查询才真正发生。

```python
query()
```

📌 这里有两个不同的阶段。

| 阶段 | 代码 | 是否执行天气查询 |
|---|---|---|
| 组装阶段 | `query = bind(authorize, weather)` | 否 |
| 执行阶段 | `query()` | 是 |

虽然 `bind()` 已经执行结束，但它返回的 `run()` 仍然记得创建时传入的 `layer` 和 `inner`。

这种函数能够保留外部作用域中变量的机制，在 Python 中称为**闭包（Closure）**。

#### 第二步，再增加一个外层中间件

我们已经有了包含授权检查的天气查询函数。

```python
query = bind(authorize, weather)
```

现在，在外面增加计时中间件。

```python
query = bind(timing, query)
```

为了看清楚这两次绑定分别产生了什么，可以给它们使用不同的变量名。

```python
authorized_query = bind(authorize, weather)

timed_query = bind(timing, authorized_query)
```

将它们展开之后，等价于下面的函数关系。

```python
def authorized_query():
    return authorize(weather)


def timed_query():
    return timing(authorized_query)
```

最终执行：

```python
timed_query()
```

程序就会依次进入计时中间件、授权中间件和天气工具。

#### 第三步，通过循环完成全部组装

刚才声明的中间件列表是：

```python
middlewares = [timing, authorize]
```

但实际组装时，我们先绑定了 `authorize`，然后才绑定 `timing`。

为什么组装顺序与列表顺序相反？

因为每执行一次 `bind()`，都会在已有函数的**外面增加一层**。

我们需要让 `timing` 位于最外面，就必须最后再把它包进去。

```mermaid
flowchart TD
    A[初始函数<br/>weather] -->|绑定 authorize| B[第一层组装<br/>authorize 包裹 weather]
    B -->|绑定 timing| C[第二层组装<br/>timing 包裹 authorize 和 weather]
    C --> D[得到完整的查询入口 query]

    classDef normal fill:#EAF2FF,stroke:#4776AA,color:#17385C
    classDef done fill:#DBF5EB,stroke:#238064,color:#124D40
    class A,B,C normal
    class D done
```

于是，我们可以使用 `reversed()` 逆序遍历中间件列表。

```python
def compose(layers, tool):

    def bind(layer, inner):
        def run():
            return layer(inner)

        return run

    # 最开始，只有真正需要执行的工具
    current = tool

    # 从最内层开始，逐层向外包裹
    for layer in reversed(layers):
        current = bind(layer, current)

    return current
```

我们用具体数据推演这个循环。

```python
query = compose(
    [timing, authorize],
    weather
)
```

| 组装步骤 | 当前处理的 `layer` | `current` 所代表的操作 |
|---|---|---|
| 初始化 | 无 | 查询天气 |
| 第一次循环 | `authorize` | 授权检查 → 查询天气 |
| 第二次循环 | `timing` | 计时 → 授权检查 → 查询天气 |

循环执行结束后，`compose()` 返回最外层的函数。

此时仍然没有查询天气。

直到控制器执行：

```python
temperature = query()
```

整个调用过程才真正开始。

💡 **组装时从内向外构造函数，执行时从外向内进入函数。**

这两个顺序很容易混淆。

| 阶段 | 操作顺序 |
|---|---|
| 注册顺序 | `timing` → `authorize` |
| 组装顺序 | `authorize` → `timing` |
| 前置处理 | `timing` → `authorize` |
| 后置处理 | `authorize` → `timing` |

现在我们已经能够解释，为什么注册顺序和前置处理顺序相同，而后置处理顺序恰好相反。

### 3.2.5 为什么这种结构叫洋葱模型？

把刚才的一次完整调用画成嵌套结构，就能看到这个名称的由来。

```mermaid
flowchart TD
    subgraph T["第一层 · 计时中间件"]
        direction TB
        T1[开始计时]
        subgraph A["第二层 · 授权中间件"]
            direction TB
            A1[检查权限]
            W[执行天气工具]
            A2[记录执行结果]
            A1 --> W
            W -->|返回 8 ℃| A2
        end
        T2[结束计时]
        T1 --> A1
        A2 --> T2
    end

    C[控制器发起查询] --> T1
    T2 --> R[控制器收到 8 ℃]

    style T fill:#EAF2FF,stroke:#4776AA,color:#17385C
    style A fill:#FFF2D5,stroke:#B57819,color:#694007
    style W fill:#DBF5EB,stroke:#238064,color:#124D40
    style R fill:#DBF5EB,stroke:#238064,color:#124D40
```

天气工具位于最里面，授权中间件包裹着天气工具，计时中间件又包裹着整个授权过程。

请求逐层进入，结果逐层返回。这种一层包裹一层的结构，通常称为**洋葱模型（Onion Model）**。

为了记住这个执行规律，可以把任意一层中间件简化成三行代码。

```python
def middleware(call_next):
    before()
    result = call_next()
    after()
    return result
```

这里最关键的是中间那一行。

```python
result = call_next()
```

它将中间件分成了两个部分。

- 上面的代码在进入下一层之前执行。
- 下面的代码在下一层正常返回之后执行。

假设有三个中间件 A、B、C，注册顺序为 `[A, B, C]`，并且每一层都调用一次下一层。

那么完整的正常执行过程就是：

```text
A 前置处理
    B 前置处理
        C 前置处理
            执行目标函数
        C 后置处理
    B 后置处理
A 后置处理
```

缩进表示函数调用的嵌套深度。

<u>这个顺序成立的前提是，每一层都继续调用下一层，并且下一层正常返回。</u>

如果中间某一层拒绝继续调用，或者工具执行期间抛出异常，部分代码就可能不会执行。我们将在后面两节分别讨论。

### 3.2.6 交换中间件顺序，会改变什么？

到这里，我们已经知道如何组织多个中间件。

接下来考虑一个实际的工程问题。

如果把计时中间件和授权中间件的位置交换，它们最终查询到的天气都是 8 ℃，那么顺序还重要吗？

假设一次天气查询包含以下操作。为了方便计算，使用固定的模拟耗时。

| 操作 | 模拟耗时 |
|---|---:|
| 查询用户权限 | 20 ms |
| 调用天气服务 | 100 ms |
| 记录授权请求的执行结果 | 5 ms |

暂时忽略计时操作本身的开销。

#### 方案一：计时中间件放在最外层

```python
query = compose(
    [timing, authorize],
    weather
)
```

沿时间线推演一次调用。

| 时刻 | 执行操作 | 计时状态 |
|---:|---|---|
| 0 ms | 开始计时 | 计时中 |
| 0～20 ms | 查询用户权限 | 计时中 |
| 20～120 ms | 调用天气服务 | 计时中 |
| 120～125 ms | 记录授权请求的执行结果 | 计时中 |
| 125 ms | 结束计时 | 已结束 |

这一次，计时中间件记录的耗时为：

$$
20+100+5=125\ \text{ms}
$$

它统计了整个受控查询过程的耗时。

#### 方案二：授权中间件放在最外层

交换两个中间件的位置。

```python
query = compose(
    [authorize, timing],
    weather
)
```

其他条件全部保持不变。

| 时刻 | 执行操作 | 计时状态 |
|---:|---|---|
| 0～20 ms | 查询用户权限 | 尚未开始 |
| 20 ms | 开始计时 | 计时中 |
| 20～120 ms | 调用天气服务 | 计时中 |
| 120 ms | 结束计时 | 已结束 |
| 120～125 ms | 记录授权请求的执行结果 | 已结束 |

这一次，计时中间件记录的耗时为：

$$
120-20=100\ \text{ms}
$$

把两种方案放在一起比较。

| 对比项 | 计时在外层 | 计时在内层 |
|---|---:|---:|
| 查询结果 | 8 ℃ | 8 ℃ |
| 整个调用的耗时 | 125 ms | 125 ms |
| 计时中间件记录的耗时 | 125 ms | 100 ms |
| 是否包含权限查询 | 是 | 否 |
| 是否包含授权结果记录 | 是 | 否 |

两种方案实际执行了相同的操作，用户等待的时间也相同，但监控系统记录的耗时相差了 25 ms。

这个差异在排查性能问题时非常重要。

假设某一天，权限服务出现了性能问题，查询用户权限的耗时从 20 ms 增加到了 800 ms，而天气服务仍然只需要 100 ms。

| 监控指标 | 正常情况下 | 权限服务变慢后 |
|---|---:|---:|
| 整个调用耗时 | 125 ms | 905 ms |
| 外层计时记录 | 125 ms | 905 ms |
| 内层计时记录 | 100 ms | 100 ms |

如果系统只记录内层耗时，运维人员看到的天气工具耗时始终是 100 ms，但用户明显感觉 Agent 变慢了。

这时，监控数据本身没有计算错误。问题在于它没有覆盖发生性能变化的那一段操作。

因此，设计 Harness 时，需要先明确希望测量什么，再决定计时中间件的位置。

| 希望测量的对象 | 计时逻辑的位置 |
|---|---|
| 包含权限检查的完整工具调用 | 授权中间件外层 |
| 天气工具自身的执行耗时 | 紧贴天气工具 |
| 模型接口调用耗时 | 包裹模型接口 |
| Agent 完成整个任务的耗时 | 包裹控制器的整个任务执行过程 |

<u>**中间件所在的位置，决定了它能够观察和控制哪些操作。**</u>

后续设计缓存、重试、日志和权限检查时，这条规律同样适用。

### 3.2.7 从同步中间件过渡到异步中间件

前面我们一直使用普通的 Python 函数。

但在实际的 Agent 系统中，模型调用、天气查询、数据库访问等操作经常需要等待外部服务返回结果，因此很多 Harness 会采用异步接口。

假设天气工具需要通过网络查询天气，我们可以先用一个异步函数模拟这个过程。

```python
import asyncio


async def weather():
    print("查询北京天气")

    # 模拟等待外部天气服务返回
    await asyncio.sleep(0.1)

    return 8
```

与之前的同步函数相比，这里出现了两个关键词。

- `async def` 定义一个异步函数。
- `await` 等待一个异步操作完成。

调用这个天气工具时，写法也发生了变化。

```python
# 同步版本
result = weather()
```

```python
# 异步版本，在异步函数内部执行
result = await weather()
```

对于使用 `async def` 定义的 `weather()`，直接调用它会创建一个协程对象。通过 `await` 等待这个协程执行完成，才能得到最终的温度值。

这意味着中间件也需要做相应的调整。

#### 改造计时中间件

同步版本：

```python
def timing(call_next):
    print("开始计时")

    result = call_next()

    print("结束计时")
    return result
```

异步版本：

```python
async def timing(call_next):
    print("开始计时")

    result = await call_next()

    print("结束计时")
    return result
```

#### 改造授权中间件

```python
async def authorize(call_next):
    print("授权通过")

    result = await call_next()

    print("授权层收到结果")
    return result
```

#### 改造中间件执行器

```python
def compose(layers, tool):

    def bind(layer, inner):
        async def run():
            return await layer(inner)

        return run

    current = tool

    for layer in reversed(layers):
        current = bind(layer, current)

    return current
```

这里有一个值得注意的细节。

为什么 `run()` 需要改成 `async def`，而 `compose()` 和 `bind()` 仍然可以使用普通的 `def`？

回忆刚才区分的两个阶段。

| 函数 | 职责 | 本例是否需要等待异步操作 |
|---|---|---|
| `compose()` | 组装中间件 | 否 |
| `bind()` | 创建并返回新的函数 | 否 |
| `run()` | 实际执行中间件 | 是 |
| `timing()` | 等待内部调用完成 | 是 |
| `authorize()` | 等待内部调用完成 | 是 |
| `weather()` | 等待天气服务返回 | 是 |

组装函数只负责建立调用关系，不会真正执行天气查询，因此无须改造成异步函数。

最后，我们可以这样执行完整的查询。

```python
query = compose(
    [timing, authorize],
    weather
)

temperature = asyncio.run(query())

print("气温：", temperature, "℃")
```

输出结果如下。

```text
开始计时
授权通过
查询北京天气
授权层收到结果
结束计时
气温： 8 ℃
```

执行顺序与同步版本完全一致。

为什么使用了异步函数，授权中间件和计时中间件仍然需要依次等待？

因为我们在每一层都明确写了：

```python
result = await call_next()
```

当天气工具等待外部服务返回时，当前任务可以暂时让出执行机会，让事件循环处理其他就绪的任务。

但对于这一次天气查询，授权中间件仍然需要等待天气工具返回，计时中间件仍然需要等待授权中间件返回。

```mermaid
sequenceDiagram
    participant T as 计时中间件
    participant A as 授权中间件
    participant W as 天气工具
    participant E as 事件循环

    T->>A: await call_next()
    A->>W: await call_next()
    W->>E: await asyncio.sleep(0.1)

    Note over T,A: 等待内层返回
    Note over W,E: 当前任务暂停，其他就绪任务可以运行

    E-->>W: 恢复执行
    W-->>A: 返回 8
    A-->>T: 返回 8
    Note over T: 结束计时
```

**异步等待允许其他任务利用等待时间。本次调用内部的数据依赖关系仍然存在。**

这个区别对于下一步理解任务取消非常重要。当天气工具还在等待外部服务时，用户完全有可能取消这次 Agent 任务。届时，正在等待结果的两个中间件应该如何退出，就需要我们进一步处理了。

### 3.2.8 小结

这一节，我们从三个普通的 Python 函数出发，逐步实现了一个能够自由组合多个中间件的执行器。

理解多层中间件，最重要的是看懂下面这段代码。

```python
async def middleware(call_next):

    # 进入下一层之前
    before()

    # 等待下一层完成
    result = await call_next()

    # 下一层正常返回之后
    after()

    return result
```

当你在一个陌生的 Agent 框架中看到类似的实现时，可以沿着三个问题阅读源码。

1. **当前的 `call_next` 指向谁？**  
   它决定接下来会进入哪个中间件，还是直接执行模型或工具。

2. **当前中间件包裹了哪些操作？**  
   它决定计时、日志、权限检查等逻辑的作用范围。

3. **如果 `call_next()` 没有正常返回，后面的代码还会执行吗？**  
   它决定当前实现能否正确处理拒绝、异常和取消。

前两个问题我们已经解决了。

下一个问题从权限检查开始。假设用户没有查询北京天气的权限，授权中间件决定直接返回拒绝结果，整个洋葱模型的执行路径会发生什么变化？

## 3.3 短路机制与权限拒绝

计时中间件在最外层，授权中间件在里面。现在只改一个条件，当前用户没有查询北京天气的权限。

这时你看到两条日志。

```text
a2  开始计时
a2  结束计时
```

计时中间件从头到尾都跑完了。能据此认定天气工具也跑完了吗？

### 3.3.1 让授权层直接返回

上一节的天气工具直接返回整数。加入拒绝分支后，调用方需要知道一次调用得到了哪种结果。我们用两种 Python 对象分别表示成功和拒绝。

```python
from dataclasses import dataclass

@dataclass(frozen=True)
class Success:
    action_id: str
    temperature: int

@dataclass(frozen=True)
class Denied:
    action_id: str
    reason: str
```

两种结果都有动作标识，只有成功结果才有温度。这样一来，即使某天北京的温度恰好是 0 ℃，也不会因为 `if temperature` 把有效的零度误判为查询失败。

接下来，把 3.2 的天气工具改成返回 `Success`。为突出控制流，这里固定动作和授权条件。实际接入控制器时，授权条件由受信的权限检查产生。

```python
allowed = False

async def weather():
    print("进入天气工具")
    return Success("a2", 8)

async def authorize(call_next):
    print("检查 a2 的权限")
    if not allowed:
        return Denied("a2", "city_not_allowed")

    result = await call_next()
    print("授权层收到工具结果")
    return result
```

注意 `return Denied(...)` 的位置。它位于 `await call_next()` 之前，执行到这里，当前函数就结束了。后面的天气工具不会被调用，授权层的“收到工具结果”也不会打印。

中间件在某一层直接给出结果，跳过剩余的内层调用，这种行为叫作**短路（Short-circuit）**。

### 3.3.2 为什么外层还能继续执行

我们把计时中间件也展开。为了看清传回来的对象，这次打印结果类型。

```python
async def timing(call_next):
    print("开始计时")
    result = await call_next()
    print("结束计时", type(result).__name__)
    return result

query = compose([timing, authorize], weather)
outcome = asyncio.run(query())
```

这里沿用 3.2.7 的异步 `compose`。沿调用方向读，计时层在等授权层返回。沿返回方向读，授权层已经给出了一个完整的 Python 对象。

```mermaid
sequenceDiagram
    participant C as 控制器
    participant T as 计时层
    participant A as 授权层
    participant W as 天气工具
    C->>T: 查询 a2
    T->>A: 等待下一层
    alt 有权限
        A->>W: 执行查询
        W-->>A: Success(a2, 8)
        A-->>T: Success(a2, 8)
    else 无权限
        Note over A,W: 授权层直接返回，工具没有入场
        A-->>T: Denied(a2, city_not_allowed)
    end
    T-->>C: 原样返回收到的对象
```

把 `allowed` 分别设为 `True` 和 `False`，看同一行代码的结果。

| 观察位置 | 放行 | 拒绝 |
|---|---|---|
| 授权层执行 `await call_next()` | 执行 | 跳过 |
| 工具函数入场次数 | 1 | 0 |
| 授权层打印“收到工具结果” | 是 | 否 |
| 计时层的 `result` | `Success("a2", 8)` | `Denied("a2", "city_not_allowed")` |
| 计时层打印“结束计时” | 是 | 是 |

📌 **函数正常返回描述的是代码怎样退出，业务成功描述的是返回值代表什么。** 在拒绝这条路径上，授权函数正常返回，天气查询没有发生。

再交换一次顺序。如果执行的是 `compose([authorize, timing], weather)`，拒绝发生在最外层。此时连“开始计时”都看不到。如果希望统计每次授权尝试的耗时，计时层就得放在授权层外面。

### 3.3.3 拒绝结果应该写到哪里

回到 CH02 的控制器。假设上一轮已经查到成都 12 ℃，这一轮等待北京动作 `a2`。此时控制器需要回答三个问题。

1. 返回的对象是否属于正在等待的动作？
2. 这次尝试是否已经结束？
3. 现在有没有足够的依据填写北京温度？

如果只检查动作标识，会得到一个危险的结论。拒绝对象同样带有正确的 `a2`，却根本没有温度字段。

我们把这三个判断写进处理函数。这里假设控制器一次只等待一个动作，`pending` 是它保存的请求，`evidence` 只展示同一天的城市和气温。

```python
def accept_tool_result(pending, outcome, evidence):
    if not isinstance(outcome, (Success, Denied)):
        raise TypeError("未知的工具结果")

    if outcome.action_id != pending.id:
        raise ValueError("返回结果与等待的动作不匹配")

    if isinstance(outcome, Denied):
        emit("tool_denied", pending.id)
        return None  # 结束这次等待，不增加天气证据

    evidence[pending.city] = outcome.temperature
    emit("tool_succeeded", pending.id)
    return None
```

调用方用返回值更新等待状态。

```python
pending = accept_tool_result(pending, outcome, evidence)
```

此处的工具固定返回对应日期的数据，省略了上一章对城市和日期的核验。实际使用上一章的观察对象时，应保留这些检查。拒绝事件可以登记到历史中，用来解释为什么没有取得数据。

| 状态 | 调用之前 | 放行后 | 拒绝后 |
|---|---|---|---|
| 等待中的动作 | a2 | 无 | 无 |
| 成都证据 | 12 ℃ | 12 ℃ | 12 ℃ |
| 北京证据 | 缺失 | 8 ℃ | 缺失 |
| 本轮成功通知次数 | 0 | 1 | 0 |
| 本轮拒绝通知次数 | 0 | 0 | 1 |

表中每调用一次 `emit` 算一次通知。3.1 中一次成功通知会调用两个回调，未登记回调的拒绝通知也可以发出。

拒绝之后，控制器已经知道这次请求的处理结果，所以可以结束等待。但如果原任务要求比较两个城市的气温，验证器依然缺少北京数据。不能因为没有待处理动作，就让验证器宣布比较完成。

### 3.3.4 如果改成抛出异常呢

有的接口使用 `PermissionError` 表达权限不足。把授权函数中的一行换掉即可观察差异。

```python
if not allowed:
    raise PermissionError("city_not_allowed")
```

仍然没有进入工具。但现在计时层执行到 `result = await call_next()` 时，右侧抛出了异常，赋值无法完成。除非这一层显式捕获并处理它，否则后面的普通打印语句也会跳过。

| 拒绝方式 | 计时层拿到结果对象 | 普通的结束计时语句 | 调用方如何识别 |
|---|---|---|---|
| 返回 `Denied` | 是 | 执行 | 检查结果类型 |
| 抛出 `PermissionError` | 否 | 跳过 | 捕获指定异常 |

本章把可预期的授权拒绝作为显式结果，控制器可以直接决定如何反馈给用户。若接入的组件用异常表达拒绝，可以在明确知道语义的适配位置捕获该异常。不能把所有异常一律转成拒绝，否则工具解析错误也会被解释成用户没有权限。

还有一件事没有解决。工具报错时，我们同样想知道它占用了多少时间。那条“结束计时”应该放在哪里？

## 3.4 异常传播、任务取消与资源清理

天气查询过程中，你可能关心两件不同的事。第一，收到有效温度后更新天气证据。第二，只要查询结束，就停止计时，归还已经占用的调用名额。

前一件事要求成功，后一件事在失败时也要做。如果把它们都写在 `await call_next()` 后面，工具一旦报错，两件事都会被跳过。

### 3.4.1 沿着异常反向寻找处理者

假设工具收到了无法解析的温度值 `"未知"`。为了观察异常传播，我们直接在工具里执行转换。

```python
async def weather():
    raw = "未知"
    return Success("a2", int(raw))
```

Python 会先计算 `int(raw)`，然后才有可能创建 `Success`。这次转换抛出 `ValueError`，所以连成功对象都没有生成。

沿用上一节已经放行的授权层和计时层，暂时不捕获异常。

| 位置 | 正在等待的结果 | 实际发生的事 |
|---|---|---|
| 天气工具 | 整数温度 | `int("未知")` 抛出 `ValueError` |
| 授权层 | 天气观察 | 等待处抛出同一个异常，跳过普通后置处理 |
| 计时层 | 授权层的结果 | 等待处继续抛出，跳过结束计时 |
| 控制器 | 整次调用的结果 | 可以捕获并记录失败 |

如果计时层想记录失败，又希望控制器能够继续识别原来的错误，可以这样写。

```python
try:
    result = await call_next()
except ValueError:
    print("本次调用出现数值错误")
    raise
```

单独的 `raise` 会把当前正在处理的异常继续抛出去。如果换成 `return None`，外层看到的就是一次正常返回。控制器可能直到读取 `None.action_id` 时才发现另一个错误，此时排查已经偏离最初的温度转换问题。

### 3.4.2 把成功处理和退出清理分开

我们给计时层增加一个真实的计时器。Python 的 `perf_counter()` 适合比较两次读数之间经过的时间，差值以秒为单位。

```python
from time import perf_counter

async def timing(call_next):
    start = perf_counter()
    try:
        result = await call_next()
    except ValueError:
        print("调用出现数值错误")
        raise
    else:
        print("收到结果", type(result).__name__)
        return result
    finally:
        elapsed_ms = (perf_counter() - start) * 1000
        print("结束计时", round(elapsed_ms, 2), "ms")
```

先只看成功路径。假设计时器开始读数为 10.000 秒，结束读数为 10.125 秒，计算出的耗时约为 125 ms。现在有一个细节，`else` 里面明明已经写了 `return result`，为什么还能执行 `finally`？

因为执行 `return` 时，Python 确定了要返回的对象，但在离开这个 `try` 结构前，会先执行对应的 `finally`。当清理正常结束，调用方才能拿到之前准备返回的对象。

再看异常路径。假如 30 ms 后工具抛出了 `ValueError`，`except` 记录错误并重新抛出。异常在离开这一层之前，同样会经过 `finally`，所以还能记录这 30 ms。

| 代码位置 | 放行并成功 | 返回拒绝对象 | 抛出 ValueError |
|---|---|---|---|
| `try` 中等待下一层 | 收到成功 | 收到拒绝 | 抛出异常 |
| `except ValueError` | 跳过 | 跳过 | 记录并重抛 |
| `else` | 返回成功 | 返回拒绝 | 跳过 |
| `finally` | 结束计时 | 结束计时 | 结束计时 |

🔍 这里的 `else` 只说明 `try` 中的调用没有抛出异常。你仍然需要像 3.3 那样检查结果类型，才能决定是否拥有天气证据。

> [!WARNING]
> 如果在 `finally` 里写 `return`，可能覆盖原来的返回值，也可能压掉正在传播的异常。清理代码自身再抛出异常也会改变调用方直接看到的错误。本例只在这里做简单的同步清理。

### 3.4.3 用户按下取消时，程序停在哪里

这次天气服务既没有返回温度，也没有报错。它还在等待响应，用户决定取消查询。

要稳定地复现这个场景，我们需要知道取消发生在工具启动之前，还是已经进入等待之后。凭估计睡眠一段时间再取消，很难证明这次实验到底走到了哪一步。

可以用两个 `asyncio.Event` 来安排时间。把它理解为一个能被设置的信号。调用 `set()` 发出信号，`await event.wait()` 等待这个信号。信号已经发出时，等待可以直接结束。

| 信号 | 谁发出 | 谁等待 |
|---|---|---|
| `entered` | 天气工具 | 发起取消的控制器 |
| `response_ready` | 模拟天气服务，本例故意不发出 | 天气工具 |

下面的代码可以独立运行。先只保留工具和控制器，暂时拿掉两层中间件。

```python
import asyncio

async def main():
    entered = asyncio.Event()
    response_ready = asyncio.Event()

    async def weather():
        try:
            print("工具已进入")
            entered.set()
            await response_ready.wait()
            print("收到天气数据")
            return 8
        finally:
            print("工具释放名额")

    task = asyncio.create_task(weather())
    await entered.wait()
    print("控制器请求取消")
    task.cancel()

    try:
        await task
    except asyncio.CancelledError:
        print("控制器确认任务已取消")

asyncio.run(main())
```

这里把进入工具视作已经取得一个调用名额，用打印表示归还动作。输出顺序如下。

```text
工具已进入
控制器请求取消
工具释放名额
控制器确认任务已取消
```

为什么要先调用 `create_task()`？如果控制器直接写 `await weather()`，它自己就会等在这次天气调用上，后面的取消代码没有机会执行。创建任务之后，工具可以进入等待，控制器也能在收到 `entered` 信号后继续运行。

为什么执行了 `task.cancel()` 还要再写 `await task`？发出取消请求时，工具可能还没完成清理。等待任务结束，才能知道它最终如何退出。

```mermaid
sequenceDiagram
    participant C as 控制器
    participant W as 天气任务
    C->>W: create_task 安排执行
    W-->>C: entered.set 发出入场信号
    Note over W: 等待 response_ready
    C->>W: cancel 请求取消
    Note over C: await task 等待最终状态
    Note over W: 等待处收到 CancelledError
    Note over W: finally 释放名额
    W-->>C: CancelledError
```

本例由控制器主动取消自己创建的子任务，所以控制器在最外面确认取消后结束。对于还要把结果交给上层的中间件，通常应该继续传播取消。

```python
try:
    return await call_next()
except asyncio.CancelledError:
    print("观察到调用取消")
    raise
finally:
    print("释放本层资源")
```

在本章使用的 Python 版本中，`asyncio.CancelledError` 直接继承 `BaseException`，普通的 `except Exception` 捕获不到它。如果只需要清理，不需要单独记录取消原因，可以省掉这个 `except`，保留 `try/finally`。

### 3.4.4 把两层中间件放回来

现在恢复原来的顺序，计时层包裹授权层，授权层包裹天气工具。约定每层进入后立即进入自己的 `try`，授权判断也在授权层的 `try` 里面。每层在 `finally` 记录退出，工具归还名额，授权层结束本次检查记录，计时层停止计时。

对照四种情况，重点看普通的“收到结果”和清理动作分别出现在哪里。

| 退出条件 | 工具入场 | 授权层收到工具结果 | 计时层收到结果 | 清理顺序 |
|---|---|---|---|---|
| 返回 8 ℃ | 是 | 是 | 成功对象 | 工具 → 授权 → 计时 |
| 授权层返回拒绝 | 否 | 否 | 拒绝对象 | 授权 → 计时 |
| 温度解析失败 | 是 | 否 | 无，抛出异常 | 工具 → 授权 → 计时 |
| 工具等待时取消 | 是 | 否 | 无，传播取消 | 工具 → 授权 → 计时 |

如果只收到最后一列的日志，你能判断任务是成功、失败还是被取消了吗？这三条路径的清理顺序完全相同。要区分它们，还要记录控制器最终收到了成功对象、`ValueError` 还是 `CancelledError`。

反过来，如果只知道用户点过取消，却没有看到工具清理记录，也不能直接断定资源泄漏。先查工具有没有进入。任务在第一次运行前就被取消时，工具内部的 `try` 可能根本没有建立。

**清理范围取决于实际进入了哪些受保护的代码块。** 本节验证的是正常的 Python 栈退出和一次协作式取消。进程被强制终止、清理本身需要等待并再次被取消，都需要另行设计。取消本地等待也不能证明远端已经撤销操作。

## 3.5 如何设计可靠的 Harness 执行链

假设今天要排查一次性能问题。你临时移除了计时和日志中间件，重新运行北京天气查询。之前一直收到拒绝的用户，突然查到了北京 8 ℃。

从 3.2 的组装过程回头看，这种故障完全可能发生。

```python
layers = [timing, authorize]
query = compose(layers, weather)
```

为了关闭所有可选功能，有人把配置改成了空列表。

```python
query = compose([], weather)
```

打开 `compose`，第一行把 `current` 设成了 `weather`。空列表使循环执行零次，于是最后返回的就是原始天气工具。控制器下一次调用 `query()`，连授权层都不会经过。

### 3.5.1 哪些组件可以随配置移除

先明确系统需要保持的行为。给定同一个用户和同一个动作，关闭计时和日志后，可以少几条监控记录，但不应该改变授权结果。

我们把工具组装拆成两步。先创建一个固定检查权限的入口，再把允许按需启用的中间件放到外面。

```python
def build_entry(request, allowed_for, execute, optional):
    async def guarded():
        if not allowed_for(request):
            return Denied(request.id, "not_allowed")
        return await execute(request)

    return compose(optional, guarded)
```

这里的 `request` 是控制器已经确定的请求快照。它包含从受信会话取得的用户身份、动作标识和最终调用参数。权限判断和实际执行读取同一份不可变数据。模型提出城市名称，不能自行声明用户已经取得权限。

当 `optional=[]` 时，把前面手算的过程再走一遍。

| 组装过程 | 原来的设计 | 改进后的设计 |
|---|---|---|
| 初始 `current` | 原始工具 | `guarded` |
| 执行循环次数 | 0 | 0 |
| 最终交给控制器 | 原始工具 | `guarded` |
| 无权限时工具执行次数 | 1 | 0 |

这个变化只保护经过该入口的路径。如果另一个工具注册表仍然向控制器公开原始 `weather`，就还有第二条路。接入时要检查控制器、重放入口和其他调用者拿到的究竟是哪个函数。

```mermaid
flowchart TD
    C[控制器收到动作] --> O[可选计时和日志]
    C -->|关闭可选功能| G
    O --> G{受控入口检查最终请求}
    G -->|拒绝| D[返回拒绝对象]
    G -->|放行| T[执行组件]
    T --> R[核对返回结果]
    R --> H[触发成功回调]
    classDef check fill:#FFF2D5,stroke:#B57819,color:#694007
    classDef stop fill:#FDE8E8,stroke:#B94444,color:#7F2020
    classDef ok fill:#DBF5EB,stroke:#238064,color:#124D40
    class G check
    class D stop
    class H ok
```

图中从控制器到实际执行组件的两条路径，都经过同一次固定检查。这里假设可选组件受信，按约定转交请求和结果。任意 Python 扩展若能自行调用底层服务或伪造结果，单靠函数封装无法隔离它。真实服务还需要在持有执行权限的一侧实施授权。

### 3.5.2 日志脱敏应该发生在什么时候

假设控制器处理了这样一条模拟请求。示例中的令牌只是用于检查日志的测试字符串。

```python
request_data = {
    "action_id": "a2",
    "city": "北京",
    "token": "TEST_ONLY_42",
}
```

某个计时中间件为了方便调试，在调用前就把请求写到了日志里。

```python
write_log(str(request_data))
result = await call_next()
request_data["token"] = "***"
```

即便工具成功返回，最后一行也只能修改内存中的字典。第一行交给日志系统的字符串已经生成，里面仍然保留着原值。如果中途抛出异常，替换动作还会被跳过。

我们先问一个更具体的问题。为了判断 `a2` 为什么没有返回温度，日志里究竟需要哪些字段？

| 字段 | 示例 | 用途 |
|---|---|---|
| 动作标识 | a2 | 把同一次请求的记录配对 |
| 组件类型 | tool | 区分模型和工具 |
| 结果状态 | denied | 区分授权拒绝和调用失败 |

在这个排查任务中，日志不需要令牌、原始提示词、天气服务原始响应，也不需要把整个异常对象写进去。我们让写入函数只接收已经筛选过的字段。

```python
def audit(action_id, kind, status):
    if kind not in {"model", "tool"}:
        raise ValueError("未知组件")
    if status not in {"success", "denied", "error", "cancelled"}:
        raise ValueError("未知状态")

    write_log({
        "action_id": action_id,
        "kind": kind,
        "status": status,
    })
```

这里的动作标识由控制器生成，不能把任意用户输入塞进标识字段。假如异常消息里恰好带着请求内容，失败分支也只写 `error`，通过动作标识关联受控的诊断信息。

🔍 验证日志时，检查实际交给写入函数的每一条记录。只看界面最后显示的一行打码文字，无法判断更早的记录是否已经保存了原值。

### 3.5.3 从工具调用迁移到模型调用

现在把同一个设计用于模型。用户有权查询天气，但本次会话只允许使用基础模型。控制器准备把消息发送给一个受限模型。

如果把检查放在收到回复之后，会有什么问题？

即使控制器最终丢弃了回复，输入消息已经发给模型服务。这次要保护的动作发生在发送请求时，所以权限检查必须在发送之前完成。

先明确这次迁移需要替换哪些内容。

| 决策点 | 天气工具 a2 | 模型调用 m1 |
|---|---|---|
| 受控动作 | 查询指定城市 | 向指定模型发送消息 |
| 授权依据 | 用户可查询的城市 | 会话允许使用的模型 |
| 真正执行的入口 | `tool.execute` | `model.respond` |
| 成功写入 | 天气观察 | 模型回复 |
| 拒绝时保持不变 | 天气证据 | 对话中的模型回复列表 |

上一章的模型和工具接口是同步的。本节使用异步模拟适配器，分别返回带标识的天气观察和模型回复。下面为模型单独定义成功对象，避免把模型回复塞进温度字段。

```python
@dataclass(frozen=True)
class ModelReply:
    action_id: str
    text: str

async def send_to_model(request):
    text = await model.respond(request.messages)
    return ModelReply(request.id, text)

def allowed_model(request):
    return request.model_name in session.allowed_models
```

这里假设 `model` 已经绑定到 `request.model_name` 对应的客户端，`session` 来自控制器。将这两个函数交给相同的组装函数。

```python
invoke = build_entry(request, allowed_model, send_to_model, [timing])
outcome = await invoke()
```

控制器只接受两种结果，3.3 的拒绝对象 `Denied(action_id, reason)` 和这里的 `ModelReply(action_id, text)`。先判断类型，才能安全地读取动作标识。

```python
if not isinstance(outcome, (Denied, ModelReply)):
    raise TypeError("未知模型结果")
if outcome.action_id != request.id:
    raise ValueError("模型调用标识不匹配")

if isinstance(outcome, Denied):
    emit("model_denied", request.id)
else:
    replies.append(outcome.text)
    emit("model_succeeded", request.id)
```

假设模型提出“请查询北京天气”。这可以算作一次成功的模型回复，但它还没有产生任何北京气温证据。控制器接下来仍然要为工具请求分配自己的动作标识，重新检查对应工具权限。

### 3.5.4 用三个独立计数器检查调用链

现在轮到你验收这套设计。假设同一个模型请求在两种会话中运行，第一种会话允许该模型，第二种不允许。每次都从空的回复列表开始。先为模型成功事件单独登记一个计数回调，再在三个不同的位置计数。

1. 进入模型适配器的第一行，累计适配器入场次数。
2. 在 `model_succeeded` 回调中，累计成功通知次数。
3. 控制器处理结束后，计算回复列表增加了几条。

为什么要分开数？有人可能在模型返回后才判断权限，然后同时跳过成功通知和回复写入。这时后两个数字都是零，只有第一个数字暴露了问题。

| 适配器入场 | 成功通知 | 新增回复 | 能够定位的问题 |
|---:|---:|---:|---|
| 1 | 1 | 1 | 放行对照符合预期 |
| 0 | 0 | 0 | 拒绝对照符合预期，另查是否有拒绝结果 |
| 1 | 0 | 0 | 已进入适配器，需查授权位置与发送结果 |
| 0 | 1 | 0 | 没有进入组件却发出了成功通知 |

最后关闭可选中间件，再做一次放行和拒绝对照。用相同方法把模型换成天气工具，第三个计数改为新增天气观察数。对异常和取消，再加两项检查，核对调用方收到的退出类型，并确认已经取得的名额全部归还。

这就把本章最开始的问题拆清楚了。模型提出请求，看模型回复。工具是否执行，看工具入口。有没有得到能用于回答问题的证据，看控制器核验后的写入。每条记录都对应一个具体动作，排查时就能找到执行过程第一次偏离预期的位置。

### 延伸阅读

- Python 3.12 的 [finally 子句](https://docs.python.org/3.12/reference/compound_stmts.html#finally-clause)和[任务取消](https://docs.python.org/3.12/library/asyncio-task.html#task-cancellation)解释了返回、异常与协作取消的退出语义。
- OWASP 的[授权指南](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html)和[日志指南](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html)分别讨论逐次检查权限与日志字段筛选。
