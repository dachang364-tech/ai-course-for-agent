"""6.5 最后一次请求会被浪费吗？"""
from common.loop import run
from common.mock import A, B, TIMEOUT, Q, BOTH, simulation, answer, show

for limit, steps, expected, attempts, executions in [
    (1, [TIMEOUT, TIMEOUT], "limit", 1, 0),
    (2, [TIMEOUT, TIMEOUT], "retry_exhausted", 2, 0),
    (1, [[A, B], answer()], "limit", 1, 2),
    (2, [[A, B], answer()], "completed", 2, 2),
    (3, [TIMEOUT, [A, B], answer()], "completed", 3, 2),
]:
    print("上限", limit)
    with simulation(*steps) as (model, sent):
        result = run(Q, BOTH, model, max_calls=limit)
    show(result)
    assert len(sent) == result["attempts"] == attempts
    assert result["reason"] == expected and result["executions"] == executions
print("结论：超时也计次，最后一次允许的请求仍须处理其结果。")
