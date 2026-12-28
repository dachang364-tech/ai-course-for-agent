"""同一段残缺文本在什么情况下应该先看响应状态？"""
import guard
from mock_api import offline, QUESTION
from weather import extract, weather

broken = '{"cities":["成都","北京"],"date_text":'
bad = {"cities": ["成都", 42], "task": "query", "temp": 25}
cases = [
    ("incomplete", broken, "incomplete"), ("ok", broken, "invalid_json"),
    ("refused", "模拟拒绝", "refused"), ("ok", "", "no_text"),
    ("timeout", "", "timeout"), ("bad_request", "", "http_error"),
    ("ok", bad, "invalid_schema"), ("ok", weather(["成都", "北京"], "明天"), "candidate")
]
sent = []
# 故意注入异常输出检验本地防护，不模拟服务端严格生成保证。
with offline(sent, [(state, body) for state, body, _ in cases]) as client:
    for state, body, expected in cases:
        status, detail = extract(client, "demo", [{"role": "user", "content": QUESTION}])
        print("模拟", state, "→", status, detail)
        assert status == expected
        if status == "invalid_schema":
            assert {(x["path"], x["rule"]) for x in detail} == {
                ("$.cities[1]", "type"), ("$.task", "enum"), ("$", "required"),
                ("$", "additionalProperties")}
        if status == "incomplete":
            assert detail == "max_output_tokens"
        if status == "http_error":
            assert detail == 400
assert len(sent) == len(cases)
print("通过 · 中断保留原始状态，完整文本再区分语法失败和字段错误。")
