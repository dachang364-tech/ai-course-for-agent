"""两组三事件如何还原为两对历史消息？"""
import sys
from pathlib import Path

venv = Path(__file__).resolve().parents[3] / "code" / ".venv"
if sys.prefix == sys.base_prefix or Path(sys.prefix).resolve() != venv.resolve():
    raise SystemExit("请先按课程 code/运行环境.md 创建并使用 code/.venv 运行实验。")
if not __debug__:
    raise SystemExit("请去掉 -O 参数以启用实验断言。")

sys.dont_write_bytecode = True
import json
from context_demo import history, sample_events, state

for day, expected in [("2030-01-14", False), ("2030-01-15", True)]:
    rows = sample_events(day=day)
    messages = history(rows, state["target_date"])
    print("六条事件变成", len(messages), "条历史消息")
    assert [m["role"] for m in messages] == ["assistant", "tool"] * 2
    for i, (call_id, action_id) in enumerate([("c1", "a1"), ("c2", "a2")]):
        call = messages[2*i]["tool_calls"][0]
        reply = messages[2*i+1]
        data = json.loads(reply["content"])
        print("本地动作", action_id, "接口调用", call["id"], "结果", data)
        assert call["id"] == reply["tool_call_id"] == call_id
        assert rows[3*i+1]["action_id"] == rows[3*i+2]["action_id"] == action_id
        assert data["date"] == rows[3*i+2]["date"]
        assert data["usable"] is (True if i == 0 else expected)

for case, reason in [("结果错配", "调用配对失败"), ("声明错配", "调用配对失败"),
                     ("缺结果", "事件缺失或顺序错误"), ("重复", "重复标识"),
                     ("参数变化", "声明与执行不一致")]:
    rows = sample_events()  # 每次重新构造，避免上一次修改影响判断
    if case == "结果错配":
        rows[5]["action_id"] = "a1"
    elif case == "声明错配":
        rows[4]["call_id"] = "c1"
    elif case == "缺结果":
        rows.pop()
    elif case == "重复":
        rows.extend(rows[:3])
    else:
        rows[4]["args"]["city"] = "成都"
    try:
        history(rows, state["target_date"])
    except ValueError as exc:
        print(case, "停止组装", exc)
        assert str(exc) == reason
    else:
        raise AssertionError(case)
print("验证通过：错日保留历史，结构错误停止组装。")
