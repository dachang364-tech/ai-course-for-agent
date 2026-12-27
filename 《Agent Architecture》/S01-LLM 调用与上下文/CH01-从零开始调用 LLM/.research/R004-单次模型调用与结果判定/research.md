---
owner: "dc-learn-teacher"
task_id: "R004"
research_version: 1
created_at: "2026-12-27T16:03:55+08:00"
updated_at: "2026-12-27T16:03:55+08:00"
title: "单次模型调用与结果判定"
depth: "R4"
status: "completed"
---
# 1. 核心研究结论
单次纯文本调用应分三层判定。先处理请求异常，再看响应终态，最后逐个检查消息内容。SDK 的 output_text 只拼接 message 中的 output_text 块，它丢失了拒绝、完成状态和用量信息。即便有文本，也不能由此判断任务完成。[S001][S002][S006]

# 2. 请求与响应如何对应
用 Python 3.12、openai 1.107.1 和 httpx.MockTransport 截获请求。设置虚拟密钥、base_url 为 https://mock.invalid/v1、max_retries=0，调用 client.responses.create(model="demo", input="成都12℃，北京8℃。哪座城市更暖？", stream=False)。实测 POST /v1/responses，Authorization 为 Bearer 加虚拟凭据，JSON 恰含这三个字段。应用提供数据，客户端构造 HTTP 消息，真实推理由远端提供。移除温度资料后，请求本身不再提供比较依据。本例未接天气工具。[S002]

以下都是同一输入下人工注入的返回值，验证 SDK 解析，不预测服务输出。模拟 HTTP 200 的 output 列表里放一条 assistant message，改变 status 和 content 中的块类型。[S001][S002]
| 输入条件 | 客户端观测 | 应用决策 |
|---|---|---|
| completed、output_text | 成都12℃ | 作为候选回答，再检查是否回应问题 |
| completed、refusal | 聚合文本为空，块类型仍为 refusal | 读取拒绝说明，不能按空文本直接重试 |
| incomplete、output_text | 成都 | 标记残缺，检查 incomplete_details，不能冒充完整结果 |
| 401 错误体 | AuthenticationError | 检查认证配置 |
| 传输层 ReadTimeout | APITimeoutError | 未知远端结果，避免盲目重发 |

若无文本也无拒绝，应保留未知或非文本结果。若 response.status 为 failed 则检查错误，其他未结束状态不能按成功处理。多块混合时保存原块，避免汇总时抹掉拒绝。单次 SDK 方法调用与一次网络尝试须区分，本实验关闭重试。[S001][S002]

# 3. 流、参数与预算
改为 stream=True，向 SDK 输入两个模拟 SSE 事件，实测依次得到 response.output_text.delta 和 response.completed。前者可用于预览，后者携带最终响应，仍须检查内容。若只有增量就断线，即使某个文本块结束也没有整体完成证据。流式改善渐进展示，但需要跟踪终态，非流式的判定更简单。[S002][S003]

Temperature 在支持时调整采样随机性，不提供实时信息或事实保证。max_output_tokens 是输出上限，含可能的推理用量。输入、输出与推理共同占窗口，预算估算时不能把已计入输出的推理再次相加。窗口容纳能力和实际消耗应分开判断。[S001][S004]

模拟 usage 输入 120、输出 30、总计 150，非实际分词结果。假定无缓存、无额外费用，每百万输入 2 美元、输出 8 美元，费用为 (120×2+30×8)/1000000=0.00048 美元，Python 复算一致。输出增加 30 时增加 0.00024 美元。只看 150 无法分配不同费率，缓存命中或价格档位变化要先拆分用量再重算。[S002][S005]

# 4. 研究边界与未解决问题
只覆盖单轮文本和代表性返回。未测试线上账号、模型可用性、采样效果、实际用量、账单与延迟。未验证特定模型对所有参数的兼容性，示例应使用可配置模型并默认省略可选采样参数。
