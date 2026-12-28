"""同一句追问在三种接续方式下发送了哪些字段？"""
from lab import FIRST, FOLLOW, RULE, msg, offline

sent = []
u1, u2 = msg("user", FIRST), msg("user", FOLLOW)
with offline(sent) as sdk:
    first = sdk.responses.create(model="demo", instructions=RULE, input=[u1], store=True)
    # 三条独立分支。conv_A 假设已保存第一轮，模拟层并不展开历史。
    sdk.responses.create(model="demo", instructions=RULE,
                         input=[u1, msg("assistant", first.output_text), u2])
    linked = sdk.responses.create(model="demo", instructions=RULE, input=[u2],
                                  previous_response_id=first.id, store=True)
    sdk.responses.create(model="demo", instructions=RULE, input=[u2], conversation="conv_A")
    sdk.responses.create(model="demo", instructions=RULE, previous_response_id=linked.id,
                         input=[msg("user", "预报是 8℃，有小雨。")])
for body in sent:
    print(body)
    assert body["instructions"] == RULE
    assert not ("conversation" in body and "previous_response_id" in body)
assert [len(x["input"]) for x in sent[1:4]] == [3, 1, 1]
assert sent[2]["previous_response_id"] == "resp_1"
assert sent[3]["conversation"] == "conv_A"
assert sent[4]["previous_response_id"] == "resp_3"
print("通过 · 链式第三轮改用第二轮响应 ID。只核对发送字段，不验证远端保存。")
