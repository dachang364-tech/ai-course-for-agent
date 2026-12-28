"""5.3 成功、校验失败、异常与超时如何统一处理？"""
from common.system import registry, execute_tool
from common.replay import A, B, call, slow_beijing

events = []


def observed(city, days):
    events.append(city)
    if city == "测试城":
        raise RuntimeError("模拟内部故障")
    return slow_beijing(city, days)


entry = registry["get_forecast"]
original = entry["fn"]
try:
    entry["fn"] = observed
    for item, expected in [
        (call("U", "成都", name="missing"), "unknown_tool"),
        (call("X", "北京", 3), "days_range"), (B, "timeout"),
        (call("G", "广州"), "no_data"), (call("E", "测试城"), "execution_failed"),
        (A, None)
    ]:
        result = execute_tool(item)
        print(item["call_id"], item["arguments"], result)
        assert result.get("error") == expected and result["ok"] == (expected is None)
    assert events == ["北京", "广州", "测试城", "成都"]
finally:
    entry["fn"] = original
print("实际进入函数的城市", events)
print("结论：前两项没有执行，后续异常转为错误，最后一项仍成功。")
