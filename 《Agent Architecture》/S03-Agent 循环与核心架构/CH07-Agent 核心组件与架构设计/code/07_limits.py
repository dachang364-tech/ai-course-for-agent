"""7.5 哪些异常应该在执行前停止？哪些失败允许重试？"""
from common.demo import run, MockLLMClient, CITIES, QUESTION, call, fixed_state
from common.core import Agent
from common.model import Reply
from common.weather import build_mock_tools, build_http_tools
import httpx


class Script:
    def __init__(self, *steps):
        self.steps = iter(steps)

    def generate(self, items, tools):
        step = next(self.steps)
        if step == "timeout":
            raise TimeoutError
        if isinstance(step, str):
            return Reply(step, [])
        return Reply("tool_calls", step, step)


a = call("a", "get_location", city="成都")
for steps, expected, attempts, executions in [
    (["timeout", "timeout"], "retry_exhausted", 2, 0),
    (["refusal"], "refusal", 1, 0),
    (["not_completed"], "not_completed", 1, 0),
    ([[a, a]], "invalid_ids", 1, 0),
    ([[a], [call("b", "get_location", city="成都")],
      [call("c", "get_location", city="成都")]], "no_progress", 3, 1),
]:
    tools = build_mock_tools()
    r = run(Script(*steps), tools)
    print("停止", r["reason"], "模型尝试", len(r["trace"]), "实际调用", tools.invocations)
    assert (r["reason"], len(r["trace"]), len(tools.invocations)) == (expected, attempts, executions)

# 两个同样符合地区与地点类型的候选不能任选一个。
def ambiguous(request):
    row = dict(name="成都", admin1="四川", country_code="CN", feature_code="PPLA")
    return httpx.Response(200, json={"results": [row, row]})

with httpx.Client(transport=httpx.MockTransport(ambiguous)) as client:
    r = run(Script([a]), build_http_tools(client))
    assert r["reason"] == "clarify" and not r["state"].locations
    print("同名", r["trace"][0]["actions"])
agent = Agent(MockLLMClient(), build_mock_tools(), state_factory=fixed_state)
assert agent.run(QUESTION, ())["reason"] == "clarify"
first = agent.run(QUESTION, CITIES)
second = agent.run(QUESTION, CITIES)
assert first["state"] is not second["state"] and first["answer"] == second["answer"]
print("结论：先验 ID 再执行，重复成功动作不重做，独立任务重新计数。")
