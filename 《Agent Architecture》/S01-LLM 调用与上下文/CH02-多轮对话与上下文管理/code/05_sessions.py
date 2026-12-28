"""两个键能保证历史独立吗？"""
from copy import deepcopy
from lab import LLMClient, offline, FIRST, FOLLOW
from turns import chat

for shared in (True, False):
    # 故意让两个键指向同一列表，再对照独立创建的列表。
    sessions = dict.fromkeys("AB", []) if shared else {sid: [] for sid in "AB"}
    sent = []
    with offline(sent) as sdk:
        llm = LLMClient(sdk, "demo")
        for sid, text in [("A", FIRST), ("B", FIRST.replace("周三", "周六")),
                          ("A", FOLLOW), ("B", FOLLOW)]:
            other = "B" if sid == "A" else "A"
            old = deepcopy(sessions[other])
            result = chat(llm, sessions[sid], text)
            assert result.status == "ok"
            assert (old != sessions[other]) == shared
            print("共享", shared, sid, sent[-1]["input"])
    sizes = [len(x["input"]) for x in sent]
    assert sizes == ([1, 3, 5, 7] if shared else [1, 1, 3, 3])
    if not shared:
        for body, day in zip(sent[2:], ["周三", "周六"]):
            items = body["input"]
            assert [m["role"] for m in items] == ["user", "assistant", "user"]
            assert items[0]["content"] == f"我{day}去成都，应该穿什么？"
            assert items[-1]["content"] == FOLLOW
    print("各次长度", sizes)
print("通过 · 共享列表时 B 首问已经出现 A 的内容，独立列表只写回当前会话。")
