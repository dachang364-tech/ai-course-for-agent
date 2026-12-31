"""试放失败是否污染已选结果或来源表？"""
from copy import deepcopy
from weather import fixture, estimate
from budget import BudgetAllocator

args = fixture()
before = deepcopy(args)
allocator = BudgetAllocator(1000, 200, 50)
for extra in (0, 1):
    draft, rows, trace = allocator.allocate(*args, lambda d: estimate(d, extra))
    indices = [r["original_index"] for r in rows]
    print("同时入选的额外开销", extra, trace, "原位置", indices)
    assert [t[0] for t in trace] == ["必要项", "A", "B", "最终复核"]
    assert trace[2][2] == -extra and trace[-1][2] == (70 if extra else 0)
    assert indices == ([0,2,3,4,5,6] if extra else list(range(7)))
    for j, i in enumerate(indices):
        assert rows[j]["index"] == j and rows[j]["source"] == args[1][i]["source"]
        assert draft["messages"][j] == args[0]["messages"][i]
    assert args == before
# 故障注入，模拟最后一次估算才发现额外开销。
offset = iter([0, 0, 0, 1])
draft, rows, trace = allocator.allocate(*args, lambda d: estimate(d) + next(offset))
assert draft is None and not rows and trace[-1][2] == -1
print("复核失败时拒发", trace[-1])
