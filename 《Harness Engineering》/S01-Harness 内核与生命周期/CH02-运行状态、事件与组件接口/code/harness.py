"""串行、内存版控制器。业务对象由注入的组件解释。"""

from collections import Counter
from copy import deepcopy
from dataclasses import dataclass
import sys
from uuid import uuid4


def check_env():
    if sys.prefix == sys.base_prefix or sys.version_info < (3, 10):
        raise SystemExit("请使用课程 code/.venv 中的 Python 3.10+。")
    if not __debug__:
        raise SystemExit("请关闭 -O 优化后运行，以便执行实验断言。")


@dataclass(frozen=True)
class Reply:
    kind: str
    payload: object


@dataclass(frozen=True)
class Action:
    action_id: str
    request: object


@dataclass(frozen=True)
class ModelInput:
    task: object
    history: tuple


@dataclass(frozen=True)
class Verdict:
    accepted: bool
    reason: str | None
    evidence: dict


@dataclass(frozen=True)
class Event:
    task_id: str
    run_id: str
    seq: int
    turn: int
    kind: str
    payload: object


@dataclass
class Result:
    reason: str
    answer: object | None
    observations: list
    events: list[Event]


def decide(verdict, turn, max_turns):

    if verdict.accepted:
        return "completed"

    if turn >= max_turns:
        return "max_turns"

    return "continue"


class Controller:
    def __init__(self, model, tool, validator):
        self.model = model
        self.tool = tool
        self.validator = validator

    def run(self, task, max_turns):
        if max_turns < 1:
            raise ValueError("至少需要一轮")
        run_id = uuid4().hex
        history, observations, events = [], [], []

        def record(kind, payload):
            # 保留当时的值，后续对业务字典的更改不会污染旧记录。
            events.append(Event(task.task_id, run_id, len(events) + 1,
                                turn, kind, deepcopy(payload)))

        for turn in range(1, max_turns + 1):
            reply = self.model.respond(ModelInput(task, tuple(history)))
            record("model_reply", reply)
            history.append(reply)
            if reply.kind == "request":
                action = Action(f"a{turn}", reply.payload)
                record("tool_requested", action)
                observation = self.tool.execute(action)
                if observation.action_id != action.action_id:
                    raise ValueError("工具结果与动作标识不匹配")
                observations.append(observation)
                record("tool_observed", observation)
                history.append(observation)
                continue

            if reply.kind != "candidate":
                raise ValueError("未知模型回复类型")
            verdict = self.validator.check(task, reply.payload, tuple(observations))
            record("validated", verdict)
            decision = decide(verdict, turn, max_turns)
            if decision == "max_turns":
                break
            record("decided", decision)
            if decision == "completed":
                return Result(decision, reply.payload, observations, events)
            history.append(verdict.reason)

        record("decided", "max_turns")
        return Result("max_turns", None, observations, events)


def index_events(events):
    counts = Counter()
    indexed = {}
    for event in events:
        group = (event.turn, event.kind)
        counts[group] += 1
        indexed[(*group, counts[group])] = event
    return indexed


def first_difference(left, right):
    """本例动作编号由轮次确定。比较同任务下的顺序与载荷，忽略运行编号。"""
    a, b = index_events(left), index_events(right)
    for key_a, key_b in zip(a, b):
        if key_a != key_b:
            if key_a not in b:
                return "missing", key_a
            if key_b not in a:
                return "extra", key_b
            return "order", key_a
        if a[key_a].task_id != b[key_b].task_id:
            raise ValueError("任务不同")
        if a[key_a].payload != b[key_b].payload:
            return "value", key_a
    if len(a) > len(b):
        return "missing", list(a)[len(b)]
    if len(b) > len(a):
        return "extra", list(b)[len(a)]
    return None


def show(result):
    for event in result.events:
        print(f"#{event.seq} 第{event.turn}轮 {event.kind} {event.payload}")
    print("退出", result.reason, "交付", result.answer)
