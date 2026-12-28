"""6.5 同一批里既有重复动作又有新信息，应该停止吗？"""
from common.loop import run, signature
from common.mock import A, B, Q, BOTH, call, simulation, answer, show

C = call("C", "成都")
D = dict(call("D", "成都"), arguments='{"days":2,"city":"成都"}')
assert signature(A) == signature(D) and A["arguments"] != D["arguments"]
for steps, threshold, reason, counts in [
    ([[A], [C], [D, B], answer()], 2, "completed", (4, 2)),
    ([[A], [C], [D]], 2, "no_progress", (3, 1)),
    ([[A], [C], [D, B], answer()], 1, "no_progress", (2, 1)),
    ([[call("X", "成都", 1)], [call("Y", "北京", 1)]], 2, "no_progress", (2, 2))
]:
    with simulation(*steps) as (model, sent):
        result = run(Q, BOTH, model, stall_limit=threshold)
    show(result)
    assert result["reason"] == reason
    assert (result["attempts"], result["executions"]) == counts
    if reason == "completed":
        assert [e["stalls"] for e in result["trace"][:-1]] == [0, 1, 0]
        assert [o["call_id"] for o in sent[-1][-2:]] == ["call_D", "call_B"]
print("结论：动作是否重复和任务是否有进展要分别判断；整批结束后再判断进展。")
