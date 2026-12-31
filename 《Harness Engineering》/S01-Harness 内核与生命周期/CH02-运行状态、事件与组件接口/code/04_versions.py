"""换一个只读任务，核验模型能否准确报告两个不同版本。"""

from dataclasses import dataclass

from harness import Controller, Reply, Verdict, check_env, first_difference, show


@dataclass(frozen=True)
class VersionTask:
    task_id: str
    service: str


@dataclass(frozen=True)
class ConfigRead:
    service: str
    kind: str


@dataclass(frozen=True)
class ConfigRecord:
    action_id: str
    service: str
    kind: str
    version: str


@dataclass(frozen=True)
class Report:
    planned: str
    deployed: str
    same: bool


class VersionModel:
    def respond(self, model_input):
        records = [item for item in model_input.history if isinstance(item, ConfigRecord)]
        if len(records) < 2:
            kind = ("planned", "deployed")[len(records)]
            return Reply("request", ConfigRead(model_input.task.service, kind))
        return Reply("candidate", Report("v1.8", "v1.7", False))


class ConfigTool:
    def __init__(self, deployed_service):
        self.deployed_service = deployed_service

    def execute(self, action):
        kind = action.request.kind
        # 模拟只读配置源，返回配置中真正的服务名。
        service, version = {"planned": ("支付", "v1.8"),
                            "deployed": (self.deployed_service, "v1.7")}[kind]
        return ConfigRecord(action.action_id, service, kind, version)


class VersionValidator:
    def check(self, task, candidate, observations):
        facts = {obs.kind: obs.version for obs in observations if obs.service == task.service}
        if "planned" not in facts or "deployed" not in facts:
            return Verdict(False, "缺少目标服务配置", facts)
        planned, deployed = facts["planned"], facts["deployed"]
        accepted = candidate == Report(planned, deployed, planned == deployed)
        return Verdict(accepted, None if accepted else "版本报告不符", facts)


def main():
    check_env()
    task = VersionTask("task_002", "支付")
    model, validator = VersionModel(), VersionValidator()
    baseline = Controller(model, ConfigTool("支付"), validator).run(task, 3)
    changed = Controller(model, ConfigTool("库存"), validator).run(task, 3)
    show(baseline)
    show(changed)
    assert baseline.reason == "completed" and baseline.answer.same is False
    assert first_difference(baseline.events, changed.events) == ("value", (2, "tool_observed", 1))
    assert baseline.observations[1].version == changed.observations[1].version == "v1.7"
    assert changed.observations[1].service == "库存"
    assert changed.reason == "max_turns" and changed.answer is None
    print("通过 · 版本不一致可以正确交付，返回错误服务时拒绝候选。")


if __name__ == "__main__":
    main()
