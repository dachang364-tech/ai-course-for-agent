"""反向查询且出现零度，温差方向由谁决定？"""
from harness import replay

# 查询顺序与用户指定的减法顺序相反。
cities = ("甲城", "乙城")
weather = {"甲城": 0, "乙城": 5}
replies = [("query", "乙城"), ("query", "甲城"), ("answer", 5), ("answer", -5)]
result, inputs = replay(replies, 4, weather, cities)
assert inputs[3][-1] == ("feedback", "温差错误，请按甲城减乙城重新计算")
assert result["observations"] == weather
assert result["answer"] == -5 and result["turns"] == 4
print("验证通过，查询顺序不改变减法方向，甲城低 5°C。")
