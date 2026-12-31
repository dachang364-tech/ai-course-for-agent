"""完整循环能否区分成功、缺城和算错？"""
from harness import replay

a, b = ("query", "成都"), ("query", "北京")
good, bad = ("answer", 6), ("answer", -6)
# 正常路径末尾故意多给一条错误回复，检查是否及时退出。
for name, replies, limit, bj, turns, detail in [
    ("正常", [a, b, good, bad], 4, 12, 3, "验收通过"),
    ("提前", [a, good, b, good], 4, 12, 4, "验收通过"),
    ("耗尽", [a, good, b, good], 3, 12, 3, "两城已查齐，等待提交温差"),
    ("重复", [a, a, good], 3, 12, 3, "请先查询北京"),
    ("失败", [a, b, good], 3, None, 3, "请先查询北京"),
    ("算错", [a, b, bad], 3, 12, 3, "温差错误，请按成都减北京重新计算"),
]:
    print(name)
    result, inputs = replay(replies, limit, {"成都": 18, "北京": bj})
    assert len(inputs) == result["turns"] == turns
    assert result["detail"] == detail
    ok = detail == "验收通过"
    assert result["answer"] == (6 if ok else None)
    assert result["status"] == ("已完成" if ok else "未完成")
    assert result["reason"] == ("验收通过" if ok else "轮次耗尽")
print("验证通过，六种情况均从预计的出口离开。")
