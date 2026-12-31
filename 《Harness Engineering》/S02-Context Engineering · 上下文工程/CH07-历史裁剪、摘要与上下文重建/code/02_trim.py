from core import trim, groups, valid_pair

# 消息按调用、结果交替排列，模拟直接截取三条
pairs = [[{"role": role, "call_id": key}
          for role in ("assistant", "tool")] for key in "abc"]
tail = sum(pairs, [])[-3:]
print("直接截取的首条", tail[0])
assert tail[0]["role"] == "tool" and all(map(valid_pair, pairs))
for budget, expected in [(100, (list("ABC"), 100)), (80, (list("BC"), 75)),
                         (75, (list("BC"), 75)), (50, (["C"], 50)), (49, None)]:
    got = trim(groups, budget)
    print("预算", budget, "选择", got)
    assert got == expected
    if got:
        kept = [pairs["ABC".index(k)] for k in got[0]]
        assert all(map(valid_pair, kept))
print("按组选择且不拆分调用")
