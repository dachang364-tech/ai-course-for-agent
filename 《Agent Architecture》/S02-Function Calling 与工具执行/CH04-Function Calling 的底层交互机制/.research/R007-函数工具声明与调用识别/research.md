---
owner: "dc-learn-teacher"
task_id: "R007"
research_version: 1
created_at: "2026-12-28T01:02:46+08:00"
updated_at: "2026-12-28T01:02:46+08:00"
title: "函数工具声明与调用识别"
depth: "R4"
status: "completed"
---
# 核心研究结论

CH04 使用非流式 Responses 和应用提供的函数。模型输出动作请求，程序据此决定是否送交执行层检查。一次模型响应可以有多个同名请求，保留各自的 call_id 和原参数。仅凭文本、工具数量或城市数量都无法还原这份清单。[S001、S002]

# 从签名到请求

历史中已有“查成都明天的天气”，新输入“北京也查一下”。将两轮相关消息放进 input，另用 tools 声明 Python 函数 get_location(city: str) 与 get_current_time(timezone: str)。前者描述为查询单城坐标和时区，后者查询指定时区当前时间。每项顶层含 type=function、name、description、parameters、strict。第一项 parameters 为 {"type":"object","properties":{"city":{"type":"string"}},"required":["city"],"additionalProperties":false}，第二项把两处 city 换成 timezone。strict=true 约束参数结构，无法防止把北京填成南京。函数体留在本地。无需先做一次结构化文本提取。[S001]

单城签名使两地可分别关联。若改成城市数组，一次请求就可能覆盖两地，计数必须回到响应。若后续需要位置查询返回的时区且当前未知，不能凭同轮存在两个工具推定依赖已经满足。

# 改变选择条件

按 S001，在支持这些选项的正常生成中，none 禁用，auto 允许零至多次，required 要求至少一次，指定 {"type":"function","name":"get_location"} 要求一次指定函数。parallel_tool_calls=false 把上限降到一，故 required 配合它只能一次，auto 仍允许零次。允许多次不承诺两城齐全，也不调度 Python 并发。缺少城市时强制调用会压缩澄清空间，优先考虑 auto 和明确的追问指令。微调模型多调用时须注意官方 strict 例外。

# 从输出到交接的验证

S002 对每次模拟都断言 HTTP 请求体中的 tools、tool_choice、parallel_tool_calls 与输入一致。设 A 为 id=fc_A、call_id=call_A、name=get_location、arguments 为 JSON 字符串 {"city":"成都"} 的 function_call，B 换为北京和后缀 B。M 是正文“说明”。八个样本按下表复核。最后一列为教学分流规则推演。

| 固定输出 | SDK 正文 | 逐项筛选所得 | 处理 |
|---|---|---|---|
| none，M | 说明 | 空 | 文本 |
| required，禁多，A | 空 | A | 交接一项 |
| 指定定位，禁多，A | 空 | A | 交接一项 |
| auto，M A B | 说明 | A B | 保留文字，交接两项 |
| auto，B A | 空 | B A | 按原序保留两项 |
| auto，空列表 | 空 | 空 | 无有效内容 |
| auto，拒绝 | 空 | 空 | 拒绝 |
| auto，incomplete，A | 空 | A | 暂停交接 |

先处理调用失败、未完成和拒绝。正常响应遍历 output，按 type 选取 function_call，逐项保留 name、arguments、call_id。SDK 的 output_text 只给正文，混合样本读到“说明”仍有两项待处理。以名称为字典键会让 B 覆盖 A，按序号猜城市在反序时失效。id 标识输出项，后续结果以 call_id 关联。零调用有文字时还需看语义区分回答和追问。无内容单列异常。待处理清单不证明已执行或参数可信。[S001、S002]

# 研究边界与未解决问题

模拟只验证本地 SDK，不证明服务端会生成指定顺序、接受异常样本或遵循某种选城偏好。未测试在线模型。工具校验、执行与结果回传属 CH05，任务完成判定属 CH06。
