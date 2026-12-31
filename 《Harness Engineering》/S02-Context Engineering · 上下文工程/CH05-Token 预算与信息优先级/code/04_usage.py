"""如何用模拟回执区分输入偏差和实际总用量？"""
from weather import fixture, estimate
from budget import BudgetAllocator

_, _, trace = BudgetAllocator(1000, 200, 50).allocate(*fixture(), estimate)
predicted = trace[-1][1]
for prompt in (780, 801, None):
    usage = None if prompt is None else dict(prompt_tokens=prompt, completion_tokens=90)
    if usage is None:
        print("未收到回执，误差未知")
        continue
    delta = usage["prompt_tokens"] - predicted
    total = usage["prompt_tokens"] + usage["completion_tokens"]
    # 检查能否完整预留 200，而非只看已经生成的 90。
    space = 1000 - prompt - 200
    print("模拟输入偏差", delta, "本轮合计", total, "扣除完整输出预留后的空间", space)
    assert (delta, total, space) == ((30, 870, 20) if prompt == 780 else (51, 891, -1))
print("实际合计未超限也可能无法保留完整生成空间。")
