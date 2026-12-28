"""4.1–4.2 模型收到的历史和函数定义分别在哪里？"""
from common.protocol import messages, tools
from common.replay import replay
import json
from jsonschema import Draft202012Validator

for data in [messages, messages[-1:], "Asia/Shanghai 现在几点？"]:
    with replay([]) as (client, body):
        client.responses.create(model="mock", input=data, tools=tools, tool_choice="auto")
        print("实际输入", body["input"])
        assert body["input"] == data and body["tools"] == tools
print("工具定义", json.dumps(body["tools"], ensure_ascii=False, indent=2))
for tool, key in zip(body["tools"], ["city", "timezone"], strict=True):
    assert tool["strict"] and tool["parameters"]["required"] == [key]
    Draft202012Validator.check_schema(tool["parameters"])

validator = Draft202012Validator(tools[0]["parameters"])
for params, expected in [({"city": "成都"}, True), ({"city": ["成都", "北京"]}, False),
                         ({"city": "成都", "days": 2}, False), ({"city": "南京"}, True)]:
    print(params, "结构通过", validator.is_valid(params))
    assert validator.is_valid(params) == expected
print("结论：删掉历史不会改变工具定义。结构检查也无法识别错城。")
