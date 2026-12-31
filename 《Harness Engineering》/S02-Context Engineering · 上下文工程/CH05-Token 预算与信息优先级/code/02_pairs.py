"""即使不会入选，错配的可选组也应在排序前被发现。"""
from weather import fixture, estimate
from budget import BudgetAllocator, Group

for fault in ("错配", "拆组", "漏规则", "来源错位"):
    req, src, groups = fixture()
    if fault == "错配":
        req["messages"][6]["tool_call_id"] = "c1"
    elif fault == "拆组":
        groups[-1:] = [Group("调用", (5,), False, 100, ""), Group("结果", (6,), False, 90, "")]
    elif fault == "漏规则":
        groups.pop(0)
    else:
        src[2]["index"] = 1
    try:
        BudgetAllocator(750, 200, 50).allocate(req, src, groups, estimate)
    except ValueError as error:
        print(fault, "已拦截", error)
    else:
        raise AssertionError(fault)
print("四种结构错误均未交给选择算法。")
