"""6.4 正确的温差能否证明查询和回答均已完成？"""
from common.loop import run
from common.mock import simulation, A, B, answer, Q, BOTH, show

for batch, reply, expected in [
    ([A, B], answer(), "completed"),
    ([A], answer(), "missing_data"),
    ([A, B], answer((18, 13)), "wrong_answer"),
    ([A, B], answer(day="2026-12-28"), "wrong_answer"),
    ([A, B], answer(unit="F"), "wrong_answer"),
    ([A, B], answer(delta=-5), "wrong_answer"),
]:
    print("候选", reply[0]["content"][0]["text"])
    with simulation(batch, reply) as (model, sent):
        result = run(Q, BOTH, model)
    show(result)
    assert result["reason"] == expected
    assert bool(result["text"]) == (expected == "completed")
# 已知需求缺少城市，模型也可能猜一个城市。必须在执行前拦截。
with simulation([A]) as (model, sent):
    result = run("明天天气？", (), model)
show(result)
assert result["reason"] == "clarify" and result["executions"] == 0
print("结论：同一个差值可能来自错误日期。先查工具证据，再核对完整答案。")
