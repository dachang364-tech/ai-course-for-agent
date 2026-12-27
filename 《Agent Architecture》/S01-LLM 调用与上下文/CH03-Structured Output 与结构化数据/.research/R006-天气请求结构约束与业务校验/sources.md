---
owner: "dc-learn-teacher"
task_id: "R006"
research_version: 1
created_at: "2026-12-27T18:33:16+08:00"
updated_at: "2026-12-27T18:33:16+08:00"
---
## S001 OpenAI Structured Outputs
2026-12-27 https://developers.openai.com/api/docs/guides/structured-outputs ，核对 text.format、JSON mode、required、additionalProperties、refusal、Handling mistakes 与函数调用边界。只证明接口契约。
## S002 JSON Schema Object
2026-12-27 https://json-schema.org/understanding-json-schema/reference/object ，核对 required 与 null 的差异。通用规则与平台子集要分开。
## S003 本地模拟
2026-12-27 课程 code/.venv，Python 3.12.4、openai 1.107.1、httpx 0.28.1、Pydantic 2.14.4。MockTransport 捕获请求体并构造普通、拒绝与中断响应，CH01 code/common/llm_client.py 的 classify 分类。用 model_json_schema 和 model_validate_json 检查类型定义，未调用线上服务。
