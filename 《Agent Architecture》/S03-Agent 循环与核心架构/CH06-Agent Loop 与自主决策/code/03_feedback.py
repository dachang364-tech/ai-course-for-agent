"""6.3 怎样定位反馈丢失的第一轮？"""
from common.minimal import run_loop, replay, check_feedback

q = "比较成都和北京明天的最高温。"
_, _, trace = run_loop(q, replay)
check_feedback(trace)
print("正常输入项数", [len(e["input"]) for e in trace])
removed = trace[1]["input"].pop()
print("故意删去", removed)
print("模型现在会请求", replay(trace[1]["input"]))
assert replay(trace[1]["input"])[0]["call_id"] == "call_A"
try:
    check_feedback(trace)
except AssertionError as exc:
    print(exc)
    assert "第 2 轮" in str(exc)
else:
    raise AssertionError("检查未发现漏传")
print("结论：先确认第二轮是否看到成都的结果，再排查重复请求。")
