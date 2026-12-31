---
owner: "dc-learn-teacher"
task_id: "R002"
research_version: 2
created_at: "2026-12-29T01:35:05+08:00"
updated_at: "2026-12-29T01:50:02+08:00"
---

## S001 Codex App Server 公开设计
- 类型与定位：官方工程文章，核对 Item、Turn 与 Thread 的生命周期和客户端事件。[Unlocking the Codex harness](https://openai.com/index/unlocking-the-codex-harness/)
- 支持内容与限制：支持分别表达不同类型的执行对象以及同一对象的生命周期。App Server 的 Turn 由用户输入发起，本课轮次指一次模型调用。

## S002 OpenAI Agents SDK for Python 流式文档
- 类型与定位：官方在线文档，核对 Raw response events 与 Run item events。[Streaming](https://openai.github.io/openai-agents-python/streaming/)
- 支持内容与限制：说明模型原始事件和较高层运行事件的区别，工具调用与输出可以作为不同运行项。教学记录字段和控制策略由课程定义。
