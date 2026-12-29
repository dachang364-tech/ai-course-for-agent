---
owner: "dc-learn-teacher"
task_id: "R005"
research_version: 1
created_at: "2026-12-29T23:11:28+08:00"
updated_at: "2026-12-29T23:11:28+08:00"
---
以下均于 2026-12-29 核对，网页为当日在线版。
## S001 OpenAI 会话状态
https://developers.openai.com/api/docs/guides/conversation-state/ 的 Managing the context window，输入、输出与推理共享窗口，具体限制看模型。
## S002 OpenAI 函数调用
https://developers.openai.com/api/docs/guides/function-calling/ 函数定义计量段，说明输入开销，未给通用常数。
## S003 OpenAI Chat Completions
https://developers.openai.com/api/reference/resources/chat/subresources/completions/methods/create 的 max_completion_tokens 与返回示例 usage。限定该接口。
## S004 OpenAI Cookbook
https://developers.openai.com/cookbook/examples/how_to_count_tokens_with_tiktoken 第 6 节，消息格式估计与函数额外开销，不能推出现行固定系数。
## S005 本课 R004 V1
CH04 的 research.md 从运行记录到请求，串行 c1、c2 的配对与日期。只复用事件及角色。
## S006 本地复算
macOS Python 3 itertools.product 枚举两个布尔量，过滤 180a+70b 不超过余量，按 (a,b) 字典序求最大，无解停止。六组输入结果见正文。仅验证模拟选择。
