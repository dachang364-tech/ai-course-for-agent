"""只改变目标，比较硬约束和提高优先级。"""
from weather import fixture, estimate
from budget import BudgetAllocator

for diagnose, w, expected in [(False,900,80), (True,900,-30), (True,930,0)]:
    req, src, groups = fixture(diagnose=diagnose)
    draft, rows, trace = BudgetAllocator(w, 200, 50).allocate(req, src, groups, estimate)
    print(groups[-1].reason, "窗口", w, trace)
    assert trace[-1][2] == expected
    if expected < 0:
        assert draft is None and rows == [] and len(trace) == 1
    else:
        assert draft["messages"][0] == req["messages"][0]
        assert req["messages"][2] in draft["messages"]
        assert (req["messages"][6] in draft["messages"]) == diagnose
print("兼顾诊断时 900 差 30，930 刚好容纳。")

# 保持诊断文本不变，故意把硬约束写成一个很高的分数。
from dataclasses import replace

req, src, groups = fixture(diagnose=True)
assert "补查之前先解释" in req["messages"][2]["content"]
allocator = BudgetAllocator(900, 200, 50)
wrong = groups[:-1] + [replace(groups[-1], required=False, priority=1000)]
draft, rows, trace = allocator.allocate(req, src, wrong, estimate)
assert trace[-1][-1] == 80 and req["messages"][2] in draft["messages"]
assert all(m not in draft["messages"] for m in req["messages"][5:7])
print("错误配置：只提高分数时缺少诊断证据却通过了预算检查", trace)
assert allocator.allocate(req, src, groups, estimate) == (None, [], [("必要项", 680, -30)])
print("正确配置：把同一对消息标为必要项后拒发。")
