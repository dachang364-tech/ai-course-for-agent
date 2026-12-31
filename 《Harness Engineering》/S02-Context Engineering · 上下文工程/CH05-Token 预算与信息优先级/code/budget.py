"""仅处理本章的串行、单工具调用消息组。"""
from copy import deepcopy
from dataclasses import dataclass


@dataclass(frozen=True)
class Group:
    name: str
    positions: tuple[int, ...]
    required: bool
    priority: int
    reason: str


def validate(request, sources, groups):
    messages = request["messages"]
    # 每个位置恰好出现一次，防止漏掉规则或重复计费。
    if [i for g in groups for i in g.positions] != list(range(len(messages))):
        raise ValueError("分组遗漏、重复或乱序")
    if [s["index"] for s in sources] != list(range(len(messages))):
        raise ValueError("来源与消息未对齐")
    if len({g.name for g in groups}) != len(groups):
        raise ValueError("重复组名")
    seen = set()
    for g in groups:
        rows = [messages[i] for i in g.positions]
        roles = [m["role"] for m in rows]
        if roles in (["developer"], ["user"]):
            continue
        if roles != ["assistant", "tool"]:
            raise ValueError("调用和结果必须成组")
        calls = rows[0].get("tool_calls", [])
        if len(calls) != 1:
            raise ValueError("本例只支持单次串行调用")
        key = calls[0].get("id")
        if not key or key in seen or key != rows[1].get("tool_call_id"):
            raise ValueError("调用标识缺失、重复或错配")
        seen.add(key)


def project(request, sources, groups, keep, output):
    # 按候选请求的顺序展开，不按优先级拼接。
    positions = [i for g in groups if g.name in keep for i in g.positions]
    messages = [deepcopy(request["messages"][i]) for i in positions]
    rows = [dict(sources[i], original_index=i, index=j)
            for j, i in enumerate(positions)]
    return dict(request, messages=messages, max_completion_tokens=output), rows


@dataclass
class BudgetAllocator:
    window: int
    output: int
    margin: int

    def allocate(self, request, sources, groups, estimate):
        if self.window <= 0 or self.output <= 0 or self.margin < 0:
            raise ValueError("预算配置无效")
        validate(request, sources, groups)
        limit = self.window - self.output - self.margin
        trace = []

        def check(names, step):
            draft, rows = project(request, sources, groups, names, self.output)
            used = estimate(draft)
            if type(used) is not int or used < 0:
                raise ValueError("估算器必须返回非负整数")
            left = limit - used
            trace.append((step, used, left))
            return draft, rows, left

        keep = {g.name for g in groups if g.required}
        _, _, left = check(keep, "必要项")
        if left < 0:
            return None, [], trace

        optional = [g for g in groups if not g.required]
        for g in sorted(optional, key=lambda g: -g.priority):
            trial = keep | {g.name}
            _, _, left = check(trial, g.name)
            if left >= 0:
                keep = trial

        draft, rows, left = check(keep, "最终复核")
        if left < 0:
            return None, [], trace
        return draft, rows, trace
