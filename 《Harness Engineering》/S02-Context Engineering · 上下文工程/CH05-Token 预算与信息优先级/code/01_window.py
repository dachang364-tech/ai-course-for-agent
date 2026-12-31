"""增加工具时，消息不变，为什么入选结果变了？"""
from weather import fixture, estimate
from budget import BudgetAllocator

original = fixture()[0]["messages"]
for w, more, expected in [(1000, False, (750, 0)), (900, False, (570, 80)),
                          (1000, True, (670, 80)), (930, False, (680, 0)),
                          (750, False, (500, 0)), (749, False, (500, -1))]:
    req, src, groups = fixture(extra_tool=more)
    assert req["messages"] == original
    draft, rows, trace = BudgetAllocator(w, 200, 50).allocate(req, src, groups, estimate)
    print("窗口", w, "工具数", len(req["tools"]), "步骤、输入与余额", trace)
    assert trace[-1][1:] == expected
    assert (draft is None) == (w == 749)
    if draft:
        indices = [r["original_index"] for r in rows]
        # 原序中 B 在前，A 在后。检查整组，而非只检查总数。
        wanted = {750:[0,2,3,4], 930:[0,2,3,4,5,6], 900:[0,1,2,3,4]}
        assert indices == (wanted[900] if more else wanted.get(w, list(range(7))))
        assert draft["messages"] == [original[i] for i in indices]
print("六组结果正确，窗口 750 可发，749 拒发。")
