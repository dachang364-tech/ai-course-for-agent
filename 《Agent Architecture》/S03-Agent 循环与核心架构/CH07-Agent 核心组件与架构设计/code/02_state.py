"""7.2 删掉反馈和删掉任务事实分别影响哪里？"""
from common.demo import run
from system import check_pairs

r = run()
e = r["trace"][1]
check_pairs(e["output"], e["results"])
print("原始反馈", e["results"])
# 故障一只影响消息，保留程序已经确认的温度。
try:
    check_pairs(e["output"], e["results"][:-1])
except ValueError as exc:
    print("缺少 call_d 的输出", exc, r["state"].highs)
else:
    raise AssertionError("漏传未被发现")
assert r["state"].evaluate(r["answer"]) == "completed"
# 故障二保留完整消息，只移除事实。
del r["state"].highs["北京"]
print("第 3 轮可见项数", len(r["trace"][2]["input"]), "程序事实", r["state"].highs)
assert r["state"].evaluate(r["answer"]) == "missing_data"
assert r["trace"][1]["facts"][2]["北京"] == 16
print("结论：追加前的配对检查能发现此时缺失的反馈，不能检查之后的裁剪。完成检查会核对任务事实。")
