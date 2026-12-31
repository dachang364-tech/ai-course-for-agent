"""2.3 的天气对象和验证逻辑，增加固定输入检查及模拟工具。"""

from dataclasses import dataclass
from datetime import date, timedelta

from harness import Reply, Verdict


@dataclass(frozen=True)
class Task:
    task_id: str
    cities: tuple[str, str]
    target_date: date


@dataclass(frozen=True)
class ToolRequest:
    tool_name: str
    city: str
    target_date: date


@dataclass(frozen=True)
class Candidate:
    temperatures: dict[str, int]
    difference: int


@dataclass(frozen=True)
class Observation:
    action_id: str
    city: str
    observed_date: date
    temperature: int | None
    success: bool


class WeatherValidator:

    def check(self, task, candidate, observations):
        evidence = {}

        # 第一步，筛选符合任务要求的观察
        for obs in observations:
            if not obs.success:
                continue

            if obs.city not in task.cities:
                continue

            if obs.observed_date != task.target_date:
                continue

            if obs.temperature is None:
                continue

            evidence[obs.city] = obs.temperature

        # 第二步，检查是否缺少城市
        missing = [
            city for city in task.cities
            if city not in evidence
        ]

        if missing:
            return Verdict(
                accepted=False,
                reason=f"缺少{'、'.join(missing)}的目标日最高温",
                evidence=evidence
            )

        # 第三步，核对候选中的温度
        if candidate.temperatures != evidence:
            return Verdict(
                accepted=False,
                reason="候选温度与工具证据不一致",
                evidence=evidence
            )

        # 第四步，核对温差
        first, second = task.cities
        expected = evidence[first] - evidence[second]

        if candidate.difference != expected:
            return Verdict(
                accepted=False,
                reason=f"温差应为 {expected} ℃",
                evidence=evidence
            )

        return Verdict(True, None, evidence)


DAY = date(2030, 1, 15)
PREVIOUS = DAY - timedelta(days=1)
TASK = Task("task_001", ("成都", "北京"), DAY)


class WeatherTool:
    def __init__(self, first_beijing_day=DAY):
        self.first_beijing_day = first_beijing_day

    def execute(self, action):
        city = action.request.city
        day = self.first_beijing_day if action.action_id == "a2" else DAY
        return Observation(action.action_id, city, day, {"成都": 12, "北京": 8}[city], True)


class FixedModel:
    def __init__(self, expected_day=DAY):
        self.expected_day = expected_day

    def respond(self, model_input):
        history = model_input.history
        turn = 1 + sum(isinstance(item, Reply) for item in history)
        if turn == 1:
            return Reply("request", ToolRequest("get_weather", "成都", DAY))
        if turn == 2:
            assert history[-1] == Observation("a1", "成都", DAY, 12, True)
            return Reply("request", ToolRequest("get_weather", "北京", DAY))
        if turn == 3:
            assert history[-1] == Observation("a2", "北京", self.expected_day, 8, True)
        elif turn == 4:
            if history[-1] != "缺少北京的目标日最高温":
                raise ValueError("第 4 轮输入与补查北京的脚本不匹配")
            return Reply("request", ToolRequest("get_weather", "北京", DAY))
        elif turn == 5:
            assert history[-1] == Observation("a4", "北京", DAY, 8, True)
        else:
            raise ValueError("固定回复仅覆盖前五轮")
        return Reply("candidate", Candidate({"成都": 12, "北京": 8}, 4))


class SourceValidator(WeatherValidator):
    def check(self, task, candidate, observations):
        verdict = super().check(task, candidate, observations)
        if not verdict.accepted:
            return verdict
        # 本章候选没有来源字段，因此这个附加条件无法通过。
        if not getattr(candidate, "sources", None):
            return Verdict(False, "候选缺数据来源", verdict.evidence)
        return verdict
