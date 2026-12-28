"""4.5 换成城市和天数两个参数，需要修改读取器吗？"""
from common.protocol import practice_tools, parse_response
from common.replay import replay, call
from jsonschema import Draft202012Validator
import json

sample = call("H", "get_forecast", city="杭州", days=2)
# 新工具按城市直接查预报，这里移除旧任务的先查位置指令。
with replay([sample]) as (client, body):
    response = client.responses.create(model="mock", input="查询杭州从今天起两天的预报",
                                       tools=practice_tools, tool_choice="auto")
print("实际工具", body["tools"])
assert [t["name"] for t in body["tools"]] == ["get_location", "get_forecast"]
for tool in body["tools"]:
    schema = tool["parameters"]
    Draft202012Validator.check_schema(schema)
    assert tool["type"] == "function" and tool["description"] and tool["strict"]
    assert not schema["additionalProperties"]
    assert set(schema["required"]) == set(schema["properties"])
validator = Draft202012Validator(body["tools"][1]["parameters"])
for params, expected in [({"city": "杭州", "days": 2}, True), ({"city": "杭州"}, False),
                         ({"city": "杭州", "days": "2"}, False), ({"city": "杭州", "days": -2}, True)]:
    print(params, "结构通过", validator.is_valid(params))
    assert validator.is_valid(params) == expected
result = parse_response(response)
print("读取结果", result)
assert result["kind"] == "tool_calls"
item, = result["tool_calls"]
assert (item["name"], item["call_id"]) == ("get_forecast", "call_H")
assert json.loads(item["arguments"]) == {"city": "杭州", "days": 2}
print("结论：读取器无须识别具体函数。负天数仍能通过这个 Schema，业务检查留给执行层。")
