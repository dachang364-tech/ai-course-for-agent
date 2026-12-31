from pathlib import Path
import sys

root = Path(__file__).resolve().parents[3]
if sys.prefix == sys.base_prefix or Path(sys.prefix).resolve() != (root / "code/.venv").resolve():
    raise SystemExit("请使用《Harness Engineering》课程虚拟环境 code/.venv")
if not __debug__:
    raise SystemExit("请关闭 Python 的 -O 选项以启用断言")
def excerpt(raw):
    lines = raw.splitlines(keepends=True)
    hits = [i for i, line in enumerate(lines)
            if line.strip() == "KeyError: 'maps'"]
    if len(hits) != 1:
        raise ValueError("需要先确定是哪一次异常")
    i = hits[0]
    start = max(0, i - 2)
    return start + 1, i + 1, "".join(lines[start:i + 1])


def trim(groups, budget, base=30):
    # 输入按时间升序，最后一组是本次必需的现场
    if not groups or base + groups[-1][1] > budget:
        return None
    kept = []
    used = base
    for name, cost in reversed(groups):
        if used + cost > budget:
            break
        kept.append(name)
        used += cost
    return list(reversed(kept)), used

groups = [("A", 25), ("B", 25), ("C", 20)]


from dataclasses import dataclass, field


@dataclass
class Summary:
    # 当前任务目标
    goal: str

    # 重要约束的副本
    constraints: list[str] = field(default_factory=list)

    # 已经确认的事实
    facts: list[dict] = field(default_factory=list)

    # 尚未验证的推断
    hypotheses: list[dict] = field(default_factory=list)

    # 已经做出的决策
    decisions: list[dict] = field(default_factory=list)

    # 尚未完成的任务
    pending_tasks: dict[str, str] = field(
        default_factory=dict
    )

    # 已经压缩到哪个事件
    covered_until: int = 0


events = [
    {
        "id": 3,
        "type": "fact",
        "content": "异常中出现 KeyError: maps",
        "snapshot": "v1",
    },
    {
        "id": 5,
        "type": "fact",
        "content": "计价表只有 weather 和 calendar",
        "snapshot": "v1",
    },
    {
        "id": 7,
        "type": "hypothesis",
        "content": "可能是工具注册名称错误",
    },
    {
        "id": 7,
        "type": "task_created",
        "task_id": "T01",
        "content": "查明 maps 的注册位置",
    },
    {
        "id": 8,
        "type": "decision",
        "content": "优先检查 fixture 函数",
        "reason": "需要确认 maps 的来源",
    },
]


def apply_event(summary, event):
    event_type = event["type"]
    source = f"E{event['id']:02d}"

    if event_type == "fact":
        summary.facts.append({
            "content": event["content"],
            "source": source,
            "snapshot": event["snapshot"],
        })

    elif event_type == "hypothesis":
        summary.hypotheses.append({
            "content": event["content"],
            "source": source,
            "status": "unverified",
        })

    elif event_type == "decision":
        summary.decisions.append({
            "content": event["content"],
            "reason": event["reason"],
            "source": source,
        })

    elif event_type == "task_created":
        task_id = event["task_id"]

        summary.pending_tasks[task_id] = event["content"]

    elif event_type == "task_completed":
        task_id = event["task_id"]

        summary.pending_tasks.pop(task_id, None)


summary = Summary(
    goal="排查 weather.py 的 KeyError",
    constraints=["只允许读取文件", "禁止修改代码"],
)

for event in events:
    apply_event(summary, event)

# 确认 E01–E08 均已处理后，再推进覆盖位置
summary.covered_until = 8


completed_event = {
    "id": 10,
    "type": "task_completed",
    "task_id": "T01",
}


evidence = {
    "E05": ("fact", "计价表只有 weather 和 calendar"),
    "E07": ("hypothesis", "可能是工具注册名称错误"),
}

def supported(source, kind, text):
    return evidence.get(source) == (kind, text)


def rebuild(state, summary, recent, question):
    if not state or state.get("mode") != "read_only":
        raise ValueError("本例缺少有效只读状态")
    return {
        "instructions": list(state["constraints"]),
        "goal": state["goal"],
        "tools": ["read_file"],
        "history": {
            "facts": summary.facts,
            "hypotheses": summary.hypotheses,
            "decisions": summary.decisions,
            "pending": summary.pending_tasks,
        },
        "recent": [dict(x) for x in recent],
        "question": question,
    }


def valid_pair(pair):
    if len(pair) != 2:
        return False
    call, result = pair
    return (
        call.get("role") == "assistant"
        and result.get("role") == "tool"
        and bool(call.get("call_id"))
        and call["call_id"] == result.get("call_id")
    )


def allow(state, action):
    return bool(state and state.get("mode") == "read_only"
                and action == "read_file")


def choose(budget, need, summary_ok, *, original=frozenset()):
    groups = [("A", 25), ("B", 25), ("C", 20)]
    sources = {"A": "E03", "B": "E05", "C": "E10"}
    selected = trim(groups, budget)
    if selected is None:
        return "暂停", None

    names, used = selected
    if (need | original) <= {sources[n] for n in names}:
        return names, used

    # 固定样本中，通过检查的摘要提供两项旧证据
    if (summary_ok and 30 + 12 + 20 <= budget
            and need <= {"E03", "E05", "E10"}
            and original <= {"E10"}):
        return ["摘要", "C"], 62
    return "补取证据或暂停", None


# 固定的来源标注仅覆盖本例，独立于待核验的摘要
evidence["E03"] = ("fact", "异常中出现 KeyError: maps")
state = dict(goal="排查 weather.py 的 KeyError", mode="read_only", version="v1",
             constraints=["只允许读取文件", "禁止修改代码"])
recent = [dict(role="assistant", call_id="c", content="读取 fixture"),
          dict(role="tool", call_id="c", version="v1", content='第29行 name="maps"')]


def check(item, version):
    errors = []
    if item.constraints != state["constraints"]:
        errors.append("遗漏")
    claims = [("fact", f) for f in item.facts] + [
        ("hypothesis", h) for h in item.hypotheses]
    if (any(not supported(x["source"], k, x["content"]) for k, x in claims)
            or {x["source"] for _, x in claims} != set(evidence)
            or any(h["status"] != "unverified" for h in item.hypotheses)):
        errors.append("漂移")
    if version != "v1" or any(f["snapshot"] != version for f in item.facts):
        errors.append("过期")
    return errors


def verify(req, current, budget, original_c=recent):
    # 固定样本逐项对照，只有预期形态可套用 30+12+20 的计价
    return bool(current == state and req["instructions"] == state["constraints"]
                and req["goal"] == state["goal"] and req["question"] == "能确定注册错了吗？"
                and req["tools"] == ["read_file"]
                and valid_pair(req["recent"]) and req["recent"] == original_c
                and req["history"] == dict(facts=summary.facts, hypotheses=summary.hypotheses,
                                           decisions=summary.decisions, pending={})
                and 30 + 12 + 20 <= budget)
