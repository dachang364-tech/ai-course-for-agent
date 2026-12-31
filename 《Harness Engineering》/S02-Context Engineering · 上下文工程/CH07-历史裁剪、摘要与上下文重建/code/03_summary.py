from core import summary, apply_event, completed_event
from copy import deepcopy

# 使用讲义中的固定提取结果，展示副本独立于覆盖位置
view = deepcopy(summary)
apply_event(view, completed_event)
print("历史待办", summary.pending_tasks, "展示待办", view.pending_tasks)
print("覆盖到", view.covered_until, "推断", view.hypotheses)
assert set(summary.pending_tasks) == {"T01"} and not view.pending_tasks
assert view.covered_until == 8 and view.hypotheses[0]["status"] == "unverified"
assert len(view.facts) == 2 and len(view.decisions) == 1
full = sum(range(10000, 40001, 10000))
inc = 10000 + 3*11000
print("模拟输入", full, inc, "节省百分比", (full-inc)*100//full)
assert (full, inc) == (100000, 43000)
