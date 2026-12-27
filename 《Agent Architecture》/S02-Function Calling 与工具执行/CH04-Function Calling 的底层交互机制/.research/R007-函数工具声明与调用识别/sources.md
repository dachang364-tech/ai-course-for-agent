---
owner: "dc-learn-teacher"
task_id: "R007"
research_version: 1
created_at: "2026-12-28T01:02:46+08:00"
updated_at: "2026-12-28T01:02:46+08:00"
---
## S001 OpenAI Function calling
- [官方指南](https://developers.openai.com/api/docs/guides/function-calling/) ，2026-12-28 核对 Responses 示例、Tool choice、Parallel function calling、Strict mode。
- 说明自定义函数交互、关联键与策略限制。未验证特定部署。

## S002 课程本地 SDK 模拟
- 2026-12-28 使用课程 code/.venv 的 openai 1.107.1 及 httpx.MockTransport，检查 responses.create 请求体、output 和 output_text。
- 仅支持客户端序列化与读取结论，固定样本不能证明模型生成概率或服务端接受性。
