from copy import deepcopy
from pathlib import Path
from core import (choose, state, summary, apply_event, completed_event,
                  check, rebuild, verify, allow, valid_pair)

# 从课程只读样本派生内存快照，原文件保持不变。固定行号变化时拒绝套用旧证据。
source = Path(__file__).resolve().parents[2] / "CH05-Token 预算与信息优先级/code/weather.py"
lines = source.read_text(encoding="utf-8").splitlines()
assert 'name="calendar"' in lines[28]
lines[28] = lines[28].replace('name="calendar"', 'name="maps"')
archive = {("v1", "E03"): "KeyError: 'maps'",
           ("v1", "E05"): "\n".join(lines[39:56]),
           ("v1", "E10"): "\n".join(lines[14:37])}
assert '{"weather": 120, "calendar": 100}' in archive["v1", "E05"].splitlines()[2]
assert 'name="maps"' in archive["v1", "E10"].splitlines()[14]
print("回查 E05 第42行", archive["v1", "E05"].splitlines()[2])
print("回查 E10 第29行", archive["v1", "E10"].splitlines()[14])


def pair(key, ref, action):
    return [dict(role="assistant", call_id=key, content=action),
            dict(role="tool", call_id=key, version="v1", content=archive["v1", ref])]


# 缩小的日志样本和完整代码段，B 包含读取后的分析
originals = {
    "A": pair("a", "E03", "读取异常"),
    "B": pair("b", "E05", "读取计价表") + [
        "计价表没有 maps", "可能是工具注册名称错误", "优先检查 fixture 函数"],
    "C": pair("c", "E10", "读取 fixture"),
}
recent = originals["C"]
need = {"E03", "E05", "E10"}
# 只破坏摘要中的限制副本，随后从运行状态恢复
view = deepcopy(summary)
apply_event(view, completed_event)
view.constraints.clear()
assert check(view, "v1") == ["遗漏"]
view.constraints = list(state["constraints"])
for limit, version, expected in [(100, "v1", True), (80, "v1", True), (62, "v1", True),
                                 (61, "v1", False), (80, "v2", False)]:
    current = dict(state, version=version)
    errors = check(view, version)
    if version != "v1":
        print(limit, version, errors, "需重新取证")
        assert not expected
        continue
    plan, cost = choose(limit, need, not errors)
    print(limit, version, plan, cost)
    if cost is None:
        assert not expected
        continue
    if plan == ["A", "B", "C"]:
        # 原组分支不依赖摘要内容
        raw = deepcopy([originals[n] for n in plan])
        assert all(valid_pair(g[:2]) for g in raw)
        assert raw == list(originals.values()) and cost == 100 <= limit
        full = dict(instructions=list(current["constraints"]), tools=["read_file"],
                    goal=current["goal"], question="能确定注册错了吗？", groups=raw)
        assert full["instructions"] == ["只允许读取文件", "禁止修改代码"]
        assert full["tools"] == ["read_file"] and full["goal"] == state["goal"]
        assert 30 + sum({"A": 25, "B": 25, "C": 20}[n] for n in plan) == cost
        assert expected and current == state
        assert allow(current, "read_file") and not allow(current, "write_file")
        print("完整保留三组，读通过、写拒绝")
        continue
    assert plan == ["摘要", "C"] and cost == 62
    req = rebuild(current, view, recent, "能确定注册错了吗？")
    assert verify(req, current, limit, recent) == expected
    assert req["recent"].count(recent[1]) == 1

    assert allow(current, "read_file") and not allow(current, "write_file")
    print("只读有效，注册错误仍待核实")
assert choose(50, {"E10"}, False) == (["C"], 50)
assert choose(49, {"E10"}, False)[1] is None

# 同一来源不代表相同细节。逐行对照必须拿到 B 和 C 原文。
both = {"E05", "E10"}
for limit, expected_cost in [(62, None), (75, 75)]:
    names, cost = choose(limit, both, True, original=both)
    print("逐行对照", limit, names, cost)
    assert cost == expected_cost
    if cost is not None:
        assert names == ["B", "C"]
