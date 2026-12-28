"""同一客户端能否自动把上一轮的数字装进追问？"""
from lab import LLMClient, offline, msg

sent = []
with offline(sent, ["成都更暖。", "请补充气温。", "相差4℃。"]) as sdk:
    llm = LLMClient(sdk, "demo")
    question = "成都 12℃，北京 8℃，哪座城市更暖？"
    first = llm.ask(question)
    assert first.status == "ok"
    follow = "差几度？"
    llm.ask(follow)
    # 重新从第一轮发起另一个分支，只改变追问携带的历史。
    llm.ask([msg("user", question), msg("assistant", first.text), msg("user", follow)])
for body in sent:
    print(body["input"])
assert sent[1]["input"] == follow
assert sent[2]["input"] == [msg("user", question), msg("assistant", "成都更暖。"), msg("user", follow)]
print("通过 · 只有显式重传的追问带上了两座城市的气温。")
