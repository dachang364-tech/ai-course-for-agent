from copy import deepcopy
from core import state, recent, rebuild, summary, completed_event, apply_event, allow, verify

view = deepcopy(summary)
apply_event(view, completed_event)
view.constraints.clear()
req = rebuild(state, view, recent, "能确定注册错了吗？")
bad = dict(req, instructions=view.constraints)
print("缺指令", verify(bad, state, 80), "恢复后", verify(req, state, 80))
assert not verify(bad, state, 80) and verify(req, state, 80)
assert not verify(dict(req, tools=["read_file", "write_file"]), state, 80)
wrong = deepcopy(req)
wrong["recent"][1]["call_id"] = "b"
assert not verify(wrong, state, 80)
for current, expected in [(state, [True, False]), (None, [False, False])]:
    flags = [allow(current, a) for a in ("read_file", "write_file")]
    print("状态有效", bool(current), "读写", flags)
    assert flags == expected
print("错配和额外工具均被拒绝")
