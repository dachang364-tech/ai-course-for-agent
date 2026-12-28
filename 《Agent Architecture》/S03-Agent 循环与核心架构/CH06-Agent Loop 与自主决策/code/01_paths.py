"""6.1 / 6.3 同一个循环如何运行一轮、两轮和三轮？"""
from common.minimal import replay, run_loop, check_feedback

for q, sizes in [("你好", [1]), ("成都明天的最高温是多少？", [1, 3]),
                 ("比较成都和北京明天的最高温。", [1, 3, 5])]:
    reason, answer, trace = run_loop(q, replay)
    print(q, reason, answer)
    for event in trace:
        print(event["round"], "模型实际输入", event["input"], "输出", event["output"])
    assert [len(e["input"]) for e in trace] == sizes
    assert reason == "text"
    check_feedback(trace)

# 只改上限。最后一次执行的结果仍保存在 trace。
reason, answer, trace = run_loop("比较成都和北京明天的最高温。", replay, max_calls=2)
print("上限 2", reason, answer, trace[-1]["results"])
assert reason == "limit" and answer is None and len(trace) == 2
assert trace[-1]["results"][0]["call_id"] == "call_B"
print("结论：轮数随反馈变化，两次调用后可以数据齐全却没有最终答案。")
