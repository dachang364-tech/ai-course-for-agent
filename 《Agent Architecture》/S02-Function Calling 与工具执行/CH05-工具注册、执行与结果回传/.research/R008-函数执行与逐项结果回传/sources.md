---
owner: "dc-learn-teacher"
task_id: "R008"
research_version: 1
created_at: "2026-12-28T02:08:48+08:00"
updated_at: "2026-12-28T02:09:19+08:00"
---
## S001 OpenAI Function calling
- [官方文档](https://developers.openai.com/api/docs/guides/function-calling/) 2026-12-28 核对 Responses 示例的 input_list、function_call_output、call_id 与 reasoning items 要求。
- 支持手动保留上下文的交互路径。应用内部错误格式自行设计。

## S002 Python 3.12 asyncio
- [wait_for](https://docs.python.org/3.12/library/asyncio-task.html#asyncio.wait_for) 2026-12-28 检查取消、等待与 TimeoutError，不保证外部操作已停止。

## S003 课程本地离线重放
- 2026-12-28 用课程 code/.venv，CH04 code/common/protocol.py 的 practice_tools、parse_response 和 replay.py 的 MockTransport。临时执行按报告所述的注册、校验、异步等待、配对及第二次请求。
- SDK 1.107.1、jsonschema 4.26.0。工具数据与模型回复为预设，超时由本地等待触发。
