"""8.2 同一项目入口连续运行，不共享上次任务状态。"""
from simple_agent.agent import SimpleAgent
from simple_agent.mock import MockLLM, fixture, START, QUESTION
from simple_agent.weather import build_http_tools

with fixture() as client:
    agent = SimpleAgent(MockLLM(), build_http_tools(client), clock=lambda: START)
    for q, count in [("Transformer 是什么？",2),("明天天气",1)]:
        r = agent.run(q, lambda _: True)
        print(r["reason"],r["model_attempts"],r["tool_executions"])
        assert r["model_attempts"] == count and r["tool_executions"] == 0
    denied = agent.run(QUESTION, lambda _: False)
    assert denied["reason"] == "clarify" and denied["tool_executions"] == 0
    first = agent.run(QUESTION, lambda _: True)
    second = agent.run("成都明天最高温", lambda _: True)
    assert first["reason"] == second["reason"] == "completed"
    assert first["state"] is not second["state"]
    assert first["state"].highs == {"成都":21,"北京":16}
    assert second["state"].highs == {"成都":21}
    assert second["model_attempts"] == 4 and second["tool_executions"] == 2
    print(first["answer"], second["answer"])
print("结论：新任务重新创建状态、上下文和预算，工具计数按本任务。")
