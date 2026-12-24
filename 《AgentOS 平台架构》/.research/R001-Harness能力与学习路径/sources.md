---
owner: "dc-learn-management"
task_id: "R001"
research_version: 2
created_at: "2026-12-24T01:39:59+08:00"
updated_at: "2026-12-24T01:50:16+08:00"
---
## S001 Claude Code 工作过程
- [官方文档（滚动页面）](https://code.claude.com/docs/en/how-claude-code-works)
- 2026-12-24 核对范围与限制为The agentic loop，采集、操作、验证，未披露内部算法。

## S002 Claude Code 上下文
- [官方文档（滚动页面）](https://code.claude.com/docs/en/context-window)
- 2026-12-24 核对范围与限制为窗口内容与 /compact，公开行为，非压缩阈值。

## S003 OpenAI Function calling
- [官方文档（滚动页面）](https://platform.openai.com/docs/guides/function-calling)
- 2026-12-24 核对范围与限制为工具请求与输出定义，仅代表该接口。

## S004 MCP Tools
- [协议规范](https://modelcontextprotocol.io/specification/2025-06-18/server/tools)
- 2026-12-24 核对范围与限制为2025-06-18，列举、调用及人工否决建议，非所有版本。

## S005 Pi runLoop
- [固定提交源码](https://github.com/earendil-works/pi/blob/45b0db18e78225bd94a0aefe06a40dc9f7183659/packages/agent/src/agent-loop.ts)
- 2026-12-24 核对范围与限制为L133–158、254–296、518–533，停止原因与批次选择，静态分支。

## S006 Hermes memory_tool
- [固定提交源码](https://github.com/NousResearch/hermes-agent/blob/c4dbdfadee3198b85149fee1aa5a93012406e696/tools/memory_tool.py)
- 2026-12-24 核对范围与限制为L85–105、251–290，暂存与存储分派，未验证部署配置。

## S007 OpenClaw buildAgentPeerSessionKey
- [固定提交源码](https://github.com/openclaw/openclaw/blob/7db5eee45d510b04b3865c5025842df8ba054c4e/src/routing/session-key.ts)
- 2026-12-24 核对范围与限制为L177–219，直聊键选择，不证明上层鉴权。

## S008 Anthropic · Building effective agents
- [原件](https://www.anthropic.com/engineering/building-effective-agents)
- 2026-12-24 核对Workflows and agents 的控制权与适用条件，经验归纳。

## S009 Anthropic · Effective context engineering
- [原件](https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents)
- 2026-12-24 核对Compaction 与按需读取的选择，未采用固定触发阈值。

## S010 Anthropic · Demystifying evals
- [原件](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents)
- 2026-12-24 核对任务、试次和判定器定义，不能代替本课程实测。

## S011 Python 3.12 · Coroutines and Tasks
- [原件](https://docs.python.org/3.12/library/asyncio-task.html)
- 2026-12-24 核对Task cancellation、TaskGroup，协程语义不涵盖外部副作用。

## S012 LangGraph · Persistence
- [原件](https://docs.langchain.com/oss/python/langgraph/durable-execution)
- 2026-12-24 核对原链接重定向至 Persistence，核对线程检查点和长期存储，限该框架。

## S013 LangChain · Memory overview
- [原件](https://docs.langchain.com/oss/python/concepts/memory)
- 2026-12-24 核对短期与长期作用域，限概念说明。

## S014 Agent Skills · Specification
- [原件](https://agentskills.io/specification)
- 2026-12-24 核对Progressive disclosure 小节，未假设装载即授权。

## S015 Anthropic · Writing effective tools
- [原件](https://www.anthropic.com/engineering/writing-tools-for-agents)
- 2026-12-24 核对工具命名空间及响应长度，经验建议。

## S016 Liu 等 · Lost in the Middle，arXiv:2307.03172
- [原件](https://arxiv.org/abs/2307.03172)
- 2026-12-24 核对仅核对摘要的证据位置效应，不能推断任意模型的表现。
