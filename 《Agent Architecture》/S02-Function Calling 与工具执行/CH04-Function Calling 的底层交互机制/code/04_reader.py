"""4.4–4.5 看到一次调用，什么时候仍要暂停交接？"""
from common.replay import A, B, T, M, R, message, replay
from common.protocol import messages, tools, read_once

# 输入、模拟输出、响应状态、预期分类和允许交接的调用 ID 后缀
cases = [
    ("你好", [message("你好")], "completed", "text", ""),
    ("查成都的位置", [A], "completed", "tool_calls", "A"),
    (messages, [B, A], "completed", "tool_calls", "BA"),
    ("Asia/Shanghai 现在几点？", [T], "completed", "tool_calls", "T"),
    ("查明天天气", [message("想查哪个城市？")], "completed", "text", ""),
    (messages, [M, A, B], "completed", "tool_calls", "AB"),
    ("拒绝样本", [R], "completed", "refusal", ""),
    (messages, [A], "incomplete", "not_completed", ""),
    ("空样本", [], "completed", "empty", ""),
    ("防御性样本", [A, R], "completed", "refusal", ""),
]
for data, output, status, kind, keys in cases:
    with replay(output, status) as (client, body):
        payload, response, result = read_once(client, "mock", data, tools)
        assert payload == body
    print(data, status, [item.type for item in response.output], "→", result)
    assert result["kind"] == kind
    assert [c["call_id"] for c in result.get("tool_calls", [])] == ["call_" + k for k in keys]
    if kind in ("text", "tool_calls"):
        assert result["text"] == response.output_text
    if kind == "refusal":
        assert result["refusals"] == ["无法处理该请求。"]
print("结论：十组固定样本通过。中断或拒绝时即使看到调用也暂停交接。")
