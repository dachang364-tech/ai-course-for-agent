"""5.4 结果倒序、缺失、重复或贴错标签时，哪种检查有效？"""
from common.system import execute_batch, check_pairs, make_tool_output
from common.replay import A, B
import json

calls = [A, B]
results = execute_batch(calls)
a, b = [make_tool_output(k, v) for k, v in results.items()]
for batch, valid in [([b, a], True), ([b], False), ([b, b], False), ([a, b, b], False)]:
    try:
        check_pairs(calls, batch)
        passed = True
    except ValueError:
        passed = False
    print([o["call_id"] for o in batch], "标识匹配", passed)
    assert passed == valid

for bad in [[A, A], [A, dict(B, call_id="")], [A, dict(B, call_id="  ")],
            [A, dict(B, call_id=42)], [A, {}]]:
    try:
        execute_batch(bad)
    except ValueError as exc:
        print("执行前拦截", exc)
    else:
        raise AssertionError("应在调用前拒绝非法 ID")

# 保持标签，交换内容。仅核对计数无法发现此错误。
cities = {i["call_id"]: json.loads(i["arguments"])["city"] for i in calls}
swapped = [dict(a, output=b["output"]), dict(b, output=a["output"])]
check_pairs(calls, swapped)
wrong = [o["call_id"] for o in swapped
         if json.loads(o["output"])["data"]["city"] != cities[o["call_id"]]]
print("业务核对发现错配", wrong)
assert wrong == ["call_A", "call_B"]
print("结论：按 ID 可处理乱序；还需保证数据来自相应请求。")
