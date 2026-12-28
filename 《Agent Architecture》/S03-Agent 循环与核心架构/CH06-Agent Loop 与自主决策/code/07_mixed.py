"""6.6 工具和模型相继超时，应该从哪里重试？"""
from copy import deepcopy
import json
from common.loop import run
from common.mock import A, B, TIMEOUT, Q, BOTH, simulation, answer, call, show, verify_inputs

for limit, reason in [(3, "limit"), (4, "completed")]:
    with simulation([A, B], TIMEOUT, [call("E", "北京")], answer(),
                    fail_beijing=True) as (model, sent):
        result = run(Q, BOTH, model, max_calls=limit)
    show(result)
    assert result["executions"] == 3 and result["reason"] == reason
    assert result["highs"] == {"成都": 21, "北京": 16}
    assert [len(row) for row in sent] == [1, 5, 5, 7][:limit]
    assert sent[1] == sent[2] and json.loads(sent[1][-1]["output"])["error"] == "timeout"
    verify_inputs(result["trace"], sent)
    print("截获的每次请求", json.dumps(sent, ensure_ascii=False, indent=2))

# 同时改坏传输记录与该轮输入快照，仍应从上一轮发现差异。
broken = deepcopy(result["trace"])
broken[1]["input"].pop()
sent[1].pop()
try:
    verify_inputs(broken, sent)
except AssertionError as exc:
    print("故意漏传，核对失败", exc)
    assert "第 2 次" in str(exc)
else:
    raise AssertionError("漏传未被检测")
print("结论：重试重用五项输入，不重新执行成都。第四次请求才能取得答案。")
