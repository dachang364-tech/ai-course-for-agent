"""8.6 只改变天气数据，检查结果是否沿真实工具反馈变化。"""
from simple_agent.agent import SimpleAgent
from simple_agent.answer import render_weather_answer
from simple_agent.mock import MockLLM, fixture, START, QUESTION
from simple_agent.weather import build_http_tools

for temps, delta in [((24,16),8),((16,21),-5),((0,0),0)]:
    requests=[]
    with fixture(requests=requests,temperatures=temps) as client:
        r=SimpleAgent(MockLLM(),build_http_tools(client),clock=lambda:START).run(QUESTION,lambda _:True)
    print(temps,r["answer"])
    assert r["reason"]=="completed" and r["answer"]["delta"]==delta and len(requests)==4
    assert r["state"].highs==dict(zip(("成都","北京"),temps,strict=True))
    print(render_weather_answer(r["answer"],r["state"].cities))
print("结论：变化来自工具事实，而非提前写死的模型候选答案。")
