---
owner: "dc-learn-teacher"
task_id: "R005"
research_version: 1
created_at: "2026-12-27T16:58:39+08:00"
updated_at: "2026-12-27T16:58:39+08:00"
---
## S001 OpenAI Conversation state
2026-12-27 https://developers.openai.com/api/docs/guides/conversation-state ，核对状态串联、历史输入计费与 Managing the context window。无特定模型实测。
## S002 OpenAI Prompt engineering
2026-12-27 https://developers.openai.com/api/docs/guides/prompt-engineering ，核对消息权限与链式 developer 消息、单轮 instructions。限 Responses。
## S003 本地 SDK
2026-12-27 课程 code/.venv 中 openai 1.107.1 的 types/responses/easy_input_message_param.py 和 response_create_params.py 的 role、conversation、previous_response_id、instructions。声明与注释，不能证明远端运行。
## S004 本地模拟
2026-12-27 课程虚拟环境，httpx 0.28.1 MockTransport 捕获 JSON，固定返回空 output。仅验证序列化和预算计算。
