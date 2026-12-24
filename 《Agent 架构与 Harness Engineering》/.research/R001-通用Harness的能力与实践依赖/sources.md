---
owner: "dc-learn-management"
task_id: "R001"
research_version: 2
created_at: "2026-12-24T17:24:52+08:00"
updated_at: "2026-12-24T17:37:32+08:00"
---
## S001 [Anthropic · Building effective agents](https://www.anthropic.com/engineering/building-effective-agents)
2026-12-24 核对在线原文相关段落。工作流与 Agent 的控制权划分，不保证规划收益。

## S002 [OpenAI · Function calling](https://platform.openai.com/docs/guides/function-calling)
2026-12-24 核对在线原文相关段落。流式示例 delta、arguments.done 和 output_item.done，限 Responses 示例。

## S003 [MCP · Tools 2025-06-18](https://modelcontextprotocol.io/specification/2025-06-18/server/tools)
2026-12-24 核对在线原文相关段落。Security Considerations 中的输入校验与输出处理，不保证沙箱安全。

## S004 [AWS · Making retries safe with idempotent APIs](https://aws.amazon.com/builders-library/making-retries-safe-with-idempotent-APIs/)
2026-12-24 核对在线原文相关段落。调用者请求标识与重复意图，不能假定任意 Shell 支持。

## S005 [LangChain · Memory overview](https://docs.langchain.com/oss/python/langgraph/memory)
2026-12-24 核对在线原文相关段落。线程内与跨线程存储，非通用实现约束。

## S006 [Anthropic · Effective context engineering](https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents)
2026-12-24 核对在线原文相关段落。Compaction、结构化笔记，不能推出压缩比例。

## S007 [Anthropic · Demystifying evals](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents)
2026-12-24 核对在线原文相关段落。Outcome 与执行记录的区别，不给出本课指标阈值。

## S008 [Agent Skills · Specification](https://agentskills.io/specification)
2026-12-24 核对在线原文相关段落。Progressive disclosure 的元数据与正文，未验证具体客户端。

## S009 [MCP 2025-06-18 Lifecycle](https://modelcontextprotocol.io/specification/2025-06-18/basic/lifecycle)
2026-12-24 核对在线原文。初始化顺序与能力协商，不指定并发实现。

## S010 [Python 3.12 asyncio TaskGroup](https://docs.python.org/3.12/library/asyncio-task.html)
2026-12-24 核对在线原文。首次非取消异常时其余任务取消。

## S011 [Python 3.12 asyncio Process](https://docs.python.org/3.12/library/asyncio-subprocess.html)
2026-12-24 核对在线原文。子进程终止接口，未涵盖进程树。

## S012 [OpenAI Agents SDK · Multi-agent](https://openai.github.io/openai-agents-python/multi_agent/)
2026-12-24 核对在线原文。Handoffs 与研究任务分派示例，仅作概念对照。

## S013 [OpenTelemetry Traces](https://opentelemetry.io/docs/concepts/signals/traces/)
2026-12-24 核对在线原文。根与子 span 示例，不规定业务动作 ID。

## S014 [OWASP LLM01](https://genai.owasp.org/llmrisk/llm01-prompt-injection/)
2026-12-24 核对在线原文。最小权限与高权限动作人工介入，非完整隔离保证。

## S015 [Yao 等 Tree of Thoughts arXiv 2305.10601](https://arxiv.org/abs/2305.10601)
2026-12-24 核对在线原文。只读摘要，多路径探索和自评，不推断本课任务收益。
