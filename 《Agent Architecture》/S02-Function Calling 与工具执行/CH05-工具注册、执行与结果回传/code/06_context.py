"""5.5 两次 HTTP 请求之间增加了哪些数据？"""
from common.replay import A, B, QUESTION, message, replay, slow_beijing
from common.system import get_forecast, registry, run_checked_round
import json

entry = registry["get_forecast"]
for fn, answer in [(get_forecast, "成都明天高 5℃"), (slow_beijing, "北京超时，无法比较")]:
    entry["fn"] = fn
    try:
        with replay([A, B], [message(answer)]) as (client, sent):
            result = run_checked_round(client, "mock", QUESTION)
    finally:
        entry["fn"] = get_forecast
    first, second = sent
    print("第一次请求", json.dumps(first, ensure_ascii=False, indent=2))
    print("第二次请求", json.dumps(second, ensure_ascii=False, indent=2))
    assert first["input"] == [{"role": "user", "content": QUESTION}]
    assert first["tools"] == second["tools"]
    items = second["input"]
    assert items[:3] == first["input"] + [A, B] and len(items) == 5
    assert [o["call_id"] for o in items[3:]] == ["call_A", "call_B"]
    assert all(o["type"] == "function_call_output" for o in items[3:])
    a, b = [json.loads(o["output"]) for o in items[3:]]
    assert a == {"ok": True, "data": {"city": "成都", "high_c": [18, 21]}}
    if fn is get_forecast:
        assert b["data"] == {"city": "北京", "high_c": [13, 16]}
        print("明天温差", a["data"]["high_c"][1] - b["data"]["high_c"][1])
    else:
        assert b == {"ok": False, "error": "timeout"}
    print("预置回复", result)
print("结论：两次第二轮输入都含五项，超时只改变北京的结果内容。")
