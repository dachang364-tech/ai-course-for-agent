"""8.4 正常两城、单城及逆序比较。"""
from simple_agent.agent import SimpleAgent
from simple_agent.answer import render_weather_answer
from simple_agent.mock import MockLLM, fixture, START, QUESTION
from simple_agent.weather import build_http_tools

for q, values, count, delta in [
    (QUESTION,{"成都":21,"北京":16},4,5),
    ("成都明天最高温",{"成都":21},2,None),
    ("比较北京和成都明天最高温",{"北京":16,"成都":21},4,-5),
]:
    with fixture() as client:
        r = SimpleAgent(MockLLM(),build_http_tools(client),clock=lambda:START).run(q,lambda _:True)
    for e in r["trace"]:
        print(e["attempt"],e["stage"],len(e["input"]),[a["call"]["call_id"] for a in e["actions"]])
    assert r["reason"]=="completed" and r["model_attempts"]==4 and r["tool_executions"]==count
    assert r["state"].highs==values and r["answer"].get("delta")==delta
    print(render_weather_answer(r["answer"],r["state"].cities))
print("结论：相同控制流程支持单城及不同城市顺序。")
