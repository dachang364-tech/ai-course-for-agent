"""哪些结果能够写入验收记录？"""
from harness import record

seen = {}
# 每次只检查本次动作引起的变化，失败不会覆盖已知值。
for city, temperature, expected in [
    ("成都", 18, {"成都": 18}),
    ("成都", 18, {"成都": 18}),
    ("北京", None, {"成都": 18}),
    ("北京", 12, {"成都": 18, "北京": 12}),
    ("北京", None, {"成都": 18, "北京": 12}),
]:
    feedback = record(seen, city, temperature)
    print(feedback, seen)
    assert seen == expected
zero = {}
print(record(zero, "甲城", 0), zero)
assert zero == {"甲城": 0}
print("验证通过，重复和失败不会增加城市，零度有效。")
