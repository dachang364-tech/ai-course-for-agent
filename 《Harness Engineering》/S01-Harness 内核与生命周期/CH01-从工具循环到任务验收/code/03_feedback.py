"""被拒绝之后，下一次调用收到了什么？"""
from harness import replay, verify

cities = ("成都", "北京")
for seen, value, expected in [
    ({}, 6, (False, "请先查询成都、北京")),
    ({"成都": 18}, 6, (False, "请先查询北京")),
    ({"成都": 18, "北京": 12}, -6, (False, "温差错误，请按成都减北京重新计算")),
    ({"成都": 18, "北京": 12}, 6, (True, "验收通过")),
]:
    actual = verify(cities, seen, value)
    print(seen, value, actual)
    assert actual == expected

# 检查消息快照，避免只在终端打印了反馈。
result, inputs = replay([("query", "成都"), ("answer", 6),
                         ("query", "北京"), ("answer", 6)], 4)
assert inputs[2][-1] == ("feedback", "请先查询北京")
assert inputs[3][-1] == ("tool", "北京气温为12°C")
assert result["turns"] == 4 and result["answer"] == 6
print("验证通过，第三轮收到了缺城反馈，第四轮收到北京气温。")
