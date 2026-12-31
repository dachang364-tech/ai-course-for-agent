"""一次试放失败后，缩小区间还能核对开关吗？"""
from sample import snapshot
from replay import actions, investigate, read_segment

lines = {p: b.splitlines(True) for p, b in snapshot().items()}
for limit in (836, 835):
    status, log, seen = investigate(lines, actions, limit)
    print("上限", limit, status)
    for op in log:
        result = op["result"]
        print(op["step"], {k: v for k, v in result.items() if k != "text"})
    assert log[2]["result"]["matches"] == [("weather.py", i) for i in (27, 29, 43)]
    assert log[4]["result"]["matches"] == [("01_window.py", 9)]
    total = sum(x["result"].get("returned_bytes", 0) for x in log)
    used = sum(len(lines[p][i-1]) for p, i in seen)
    if limit == 836:
        assert (status, total, used) == ("REPLAY_FINISHED", 914, 836)
    else:
        assert (status, total, used) == ("BUDGET_EXCEEDED", 510, 432)
        assert not any(p == "01_window.py" for p, _ in seen)
        # 模拟上层决定再试一次，保留刚才已取得的证据。
        retry = read_segment(lines, seen, "01_window.py", 6, 9, limit)
        assert retry["used_bytes"] == 707 and "1000, True" in retry["text"]
        print("缩小到 6–9 行后", retry["used_bytes"], "字节，仍未取得第 11 行。")
        assert read_segment(lines, seen, "01_window.py", 6, 9, limit)["added_bytes"] == 0
assert investigate(lines, actions, 836, max_steps=5)[0] == "STEP_LIMIT"
print("重放完成、超出原文预算与步数耗尽是三个不同出口。")

# 防止布尔值被当成整数 1；两份文件的同号行应各计一次。
try:
    read_segment(lines, set(), "weather.py", True, 1, 836)
except ValueError:
    pass
else:
    raise AssertionError("不能接受布尔行号")
copies = {"a": lines["weather.py"], "b": lines["weather.py"]}
for target, expected in [("a", 163), ("b", 241)]:
    seen = set()
    first = read_segment(copies, seen, "a", 42, 42, 836)
    second = read_segment(copies, seen, target, 40, 43, 836)
    assert second["added_bytes"] == expected
    assert first["returned_bytes"] + second["returned_bytes"] == 319
    print("第二次读取", target, "新增", expected, "字节")
