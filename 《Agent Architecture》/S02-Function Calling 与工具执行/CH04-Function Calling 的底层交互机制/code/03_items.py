"""4.4 为什么只读取文本或按名称保存会丢调用？"""
from common.replay import A, B, M, replay
from common.protocol import tools, parse_response
import json

for output in [[A, B], [M, A, B], [M, B, A]]:
    with replay(output) as (client, body):
        response = client.responses.create(model="mock", input="查成都和北京的位置", tools=tools)
    print("正文", repr(response.output_text))
    by_name = {}
    for item in response.output:
        print("输出项", item.type)
        if item.type == "function_call":
            params = json.loads(item.arguments)
            print(item.id, item.call_id, repr(item.arguments), "解析后", params)
            by_name[item.name] = params
    calls = parse_response(response)["tool_calls"]
    print("按名称", by_name, "逐条保留", calls)
    assert len(by_name) == 1 and len(calls) == 2
    assert response.output_text == (M["content"][0]["text"] if M in output else "")
    assert [(c["call_id"], json.loads(c["arguments"])["city"]) for c in calls] == (
        [("call_A", "成都"), ("call_B", "北京")] if output[-1] == B
        else [("call_B", "北京"), ("call_A", "成都")])
print("结论：文本只反映消息。按函数名覆盖会丢失先出现的城市。")
