"""7.5 同一套控制器，改变北京数据、模型动作或请求预算。"""
from common.demo import run, fixture, MockLLMClient, show
from common.weather import build_http_tools

for miss, early, budget, reason, sizes, count in [
    (False, False, 5, "completed", [1, 5, 9], 4),
    (True, True, 5, "missing_data", [1, 5, 9], 4),
    (True, False, 5, "completed", [1, 5, 9, 11], 5),
    (True, False, 3, "limit", [1, 5, 9], 5),
]:
    requests = []
    with fixture(miss, requests) as client:
        tools = build_http_tools(client)
        result = run(MockLLMClient(early), tools, budget)
    show(result)
    assert result["reason"] == reason
    assert [len(e["input"]) for e in result["trace"]] == sizes
    assert len(requests) == len(tools.invocations) == count
    if miss:
        assert result["trace"][1]["facts"][2] == {"成都": 21}
    if count == 5:
        assert tools.invocations[-1] == ("call_e", "get_weather", "北京")
    if reason == "completed":
        assert result["answer"] == run()["answer"]
    else:
        assert result["answer"] is None
    if reason == "limit":
        assert result["state"].highs == {"成都": 21, "北京": 16}
print("结论：天气事实、模型候选答案与执行预算分别决定能否交付。")
