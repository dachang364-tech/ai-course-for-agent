"""复用相邻 CH04 的组装器，给模拟预算实验提供输入。"""
import sys
from pathlib import Path
from budget import Group

root = Path(__file__).resolve().parents[3]
if sys.prefix == sys.base_prefix or Path(sys.prefix).resolve() != (root / "code/.venv").resolve():
    raise SystemExit("请使用《Harness Engineering》课程虚拟环境 code/.venv")
if not __debug__:
    raise SystemExit("请关闭 Python 的 -O 选项以启用断言")
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "CH04-从运行状态组装模型请求/code"))
from context_demo import ContextBuilder, state, sample_events


def fixture(diagnose=False, extra_tool=False):
    question = state["question"]
    if diagnose:
        question += "补查之前先解释为什么上次北京的结果不能用。"
    req, src = ContextBuilder().build(state=dict(state, question=question),
                                      events=sample_events(), documents=[])
    req["messages"].insert(1, {"role": "developer", "content": "示例格式：甲地与乙地相差 N ℃。"})
    src.insert(1, dict(source="style/v1", until="示例换版前", reason="展示格式"))
    for i, row in enumerate(src):
        row["index"] = i
    params = dict(type="object", properties={k: {"type": "string"} for k in ("city", "date")},
                  required=["city", "date"])
    req["tools"] = [dict(type="function", function=dict(name="weather", parameters=params))]
    if extra_tool:
        req["tools"].append(dict(type="function", function=dict(name="calendar")))
    groups = [
        Group("规则", (0,), True, 0, "限定比较条件"),
        Group("B", (1,), False, 50, "示范格式"),
        Group("问题", (2,), True, 0, "保留日期与目标"),
        Group("成都", (3, 4), True, 0, "沿用有效证据"),
        Group("A", (5, 6), diagnose, 100, "诊断依据" if diagnose else "提醒错日"),
    ]
    return req, src, groups


def estimate(request, extra=0):
    # 固定样本按角色和调用 ID 查模拟值，不适用于任意文本。
    fixed = 30 + sum({"weather": 120, "calendar": 100}[t["function"]["name"]]
                     for t in request["tools"])
    costs = {"规则": 80, "B": 70, "问题": 70, "c1": 110, "c2": 100,
             "结果c1": 90, "结果c2": 80}
    keys = []
    for m in request["messages"]:
        if m["role"] == "developer":
            keys.append("B" if m["content"].startswith("示例格式") else "规则")
        elif m["role"] == "user":
            keys.append("问题")
        elif m["role"] == "assistant":
            keys.append(m["tool_calls"][0]["id"])
        else:
            keys.append("结果" + m["tool_call_id"])
    return fixed + sum(costs[k] for k in keys) + (extra if {"B", "c2"} <= set(keys) else 0)
