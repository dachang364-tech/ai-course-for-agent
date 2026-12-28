"""5.6 如何从发出的数据验证一轮任务，而不依赖预设回答？"""
from common.system import (register, registry, location_tool, get_location,
                           check_city, run_checked_round, FORECASTS, get_forecast)
from common.replay import replay, A, B, L, QUESTION, call, message, slow_beijing
import json

register(registry, location_tool, get_location, check_city)


def trace(question, first, second=None):
    replies = [first] if second is None else [first, second]
    with replay(*replies) as (client, sent):
        result = run_checked_round(client, "mock", question)
    assert len(sent) == len(replies)
    print(question, "模型请求次数", len(sent), "末次分类", result["kind"])
    if second is None:
        return result, {}
    # 核对真正编码进下一次请求的调用记录、结果和配对关系。
    items = sent[1]["input"]
    assert items[0] == {"role": "user", "content": question}
    assert [i["type"] for i in items[1:1+len(first)]] == [i["type"] for i in first]
    outputs = items[1+len(first):]
    expected = [i["call_id"] for i in first if i["type"] == "function_call"]
    assert [o["call_id"] for o in outputs] == expected
    assert all(o["type"] == "function_call_output" for o in outputs)
    data = {o["call_id"]: json.loads(o["output"]) for o in outputs}
    print("实际回传", data)
    return result, data


# 单城市。固定回复仅用于走通 SDK 分支。
_, data = trace("成都两天预报", [A], [message("明天 21℃")])
assert data["call_A"]["data"]["city"] == "成都"

# 同时核对日期与城市。换掉今天的数值，明天的结论不应改变。
original = FORECASTS["北京"]
try:
    for today in [13, 22]:
        FORECASTS["北京"] = [today, 16]
        _, data = trace(QUESTION, [A, B], [message("成都明天高 5℃")])
        a, b = [data[k]["data"] for k in ("call_A", "call_B")]
        x, y = a["high_c"], b["high_c"]
        assert (a["city"], b["city"], x[1], y[1]) == ("成都", "北京", 21, 16)
        print("今天、明天成都减北京", x[0]-y[0], x[1]-y[1])
        assert x[0]-y[0] == 18-today and x[1]-y[1] == 5
finally:
    FORECASTS["北京"] = original

# 失败在前，成都仍应执行。若再次请求北京，保留新请求后停下。
registry["get_forecast"]["fn"] = slow_beijing
try:
    for reply in [message("缺少北京"), call("C", "北京")]:
        result, data = trace(QUESTION, [B, A], [reply])
        assert data["call_B"]["error"] == "timeout" and data["call_A"]["ok"]
        if reply["type"] == "function_call":
            assert result["kind"] == "tool_calls" and result["tool_calls"][0]["call_id"] == "call_C"
        else:
            assert result["kind"] == "text"
finally:
    registry["get_forecast"]["fn"] = get_forecast

_, data = trace("未知工具测试", [call("U", "成都", name="missing")], [message("不可用")])
assert data["call_U"]["error"] == "unknown_tool"

# 在模型输出前面加推理项，检查它是否随调用记录一起发送。
reasoning = {"type": "reasoning", "id": "rs_1", "summary": []}
_, data = trace("北京位置和成都两天预报", [reasoning, L, A], [message("已获取")])
assert data["call_L"]["data"]["timezone"] == "Asia/Shanghai"
assert data["call_A"]["data"]["high_c"] == [18, 21]
assert trace("你好", [message("你好")])[0]["kind"] == "text"
print("结论：六类主场景和首轮直接回答通过，最多两次请求。")
