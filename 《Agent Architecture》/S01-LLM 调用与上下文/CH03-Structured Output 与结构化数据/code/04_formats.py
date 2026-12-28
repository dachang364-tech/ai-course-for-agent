"""固定输入、要求和回复，三种请求格式实际发送了哪些字段？"""
import guard
from mock_api import offline, QUESTION
from weather import request_args, weather_schema, weather, rule

messages = [{"role": "user", "content": QUESTION}]
sent = []
with offline(sent, [("ok", weather(["成都", "北京"], "明天"))] * 3) as client:
    for mode in ["prompt", "json", "strict"]:
        response = client.responses.create(**request_args("demo", messages, mode))
        print(mode, sent[-1], "固定正文", response.output_text)
# 只检查发出去的配置，不能据此比较模型表现。
assert all(x["input"] == messages and x["instructions"] == rule for x in sent)
assert "text" not in sent[0]
assert sent[1]["text"]["format"] == {"type": "json_object"}
assert sent[2]["text"]["format"] == dict(type="json_schema", name="weather_request",
                                         strict=True, schema=weather_schema)
print("通过 · 仅第三份请求把 Schema 放进 text.format。")
