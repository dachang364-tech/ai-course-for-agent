"""只多预留一个 Token，整轮历史还能保留吗？"""
from lab import msg, FIRST, ANSWER
from turns import select_history

history = [msg("user", FIRST), msg("assistant", ANSWER)]
for reserve in [30, 31]:
    budget = 100 - 20 - reserve
    selected = select_history(history, [50], budget)
    print("预留", reserve, "预算", budget, "选中", selected, "原记录", len(history))
    assert selected == (history if reserve == 30 else []) and len(history) == 2
# 开销由样本指定，不把字数当作 Token 数。
three = [msg(role, f"第{i}轮") for i in range(1, 4) for role in ("user", "assistant")]
for costs, start in [([12, 25, 20], 2), ([12, 40, 20], 4)]:
    chosen = select_history(three, costs, 50)
    print("各轮开销", costs, "按原顺序保留", chosen)
    assert chosen == three[start:]
try:
    select_history([], [], 100 - 75 - 30)
except ValueError as error:
    print("预算为负", error)
else:
    raise AssertionError("固定开销已经超限")
print("通过 · 从最新轮向前取连续历史，输出保持时间顺序。")
