"""6.6 十一种场景，停止原因和执行次数能否同时对上？"""
import json
from common.loop import run
from common.mock import (A, B, Q, BOTH, call, message, tool, answer, TIMEOUT,
                         simulation, verify_inputs, show)


def after_location(items):
    location = json.loads(items[-1]["output"])["data"]
    return [tool("W", "get_weather", latitude=location["latitude"],
                 longitude=location["longitude"])]


E = call("E", "北京")
# 问题、目标城市、预设回复、北京首次超时、模型上限、预期三元组
cases = [
    ("你好", None, [message("你好！")], False, 5, ("direct", 1, 0)),
    ("成都明天最高温？", ("成都",), [[A], answer((21,), ("成都",))], False, 5, ("completed", 2, 1)),
    (Q, BOTH, [[A], [B], answer()], False, 5, ("completed", 3, 2)),
    ("先定位北京再查明天最高温", ("北京",),
     [[tool("L", "get_location", city="北京")], after_location, answer((16,), ("北京",))],
     False, 5, ("completed", 3, 2)),
    ("明天最高温？", (), [message("请提供要查询的城市。")], False, 5, ("clarify", 1, 0)),
    (Q, BOTH, [[A], answer()], False, 5, ("missing_data", 2, 1)),
    (Q, BOTH, [[A, B], [E], answer()], True, 5, ("completed", 3, 3)),
    (Q, BOTH, [[A], [call("C", "成都")], [call("D", "成都")]], False, 5, ("no_progress", 3, 1)),
    (Q, BOTH, [TIMEOUT, TIMEOUT], False, 5, ("retry_exhausted", 2, 0)),
    (Q, BOTH, [[A, B], answer()], False, 1, ("limit", 1, 2)),
    (Q, BOTH, [[A, B], TIMEOUT, [E], answer()], True, 5, ("completed", 4, 3)),
]

for index, (q, cities, steps, fail, limit, expected) in enumerate(cases, 1):
    print(f"场景 {index:02d}", q, "上限", limit)
    with simulation(*steps, fail_beijing=fail) as (model, sent):
        result = run(q, cities, model, max_calls=limit)
    show(result)
    verify_inputs(result["trace"], sent)
    assert sent[0] == [{"role": "user", "content": q}]
    assert (result["reason"], result["attempts"], result["executions"]) == expected
    if result["reason"] == "completed":
        assert result["highs"] == {c: {"成都": 21, "北京": 16}[c] for c in cities}
    if index == 6:
        assert result["highs"] == {"成都": 21} and result["text"] is None
    if index == 10:
        assert len(result["context"]) == 5 and result["text"] is None
print("结论：十一种场景均符合预期。预设响应只验证控制器和请求内容。")
