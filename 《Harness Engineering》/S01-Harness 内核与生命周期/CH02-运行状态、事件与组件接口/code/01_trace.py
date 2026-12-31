"""五轮中，哪条观察能成为证据？"""

from dataclasses import replace

from harness import Controller, check_env, show
from weather import FixedModel, PREVIOUS, TASK, WeatherTool, WeatherValidator


class MismatchedTool(WeatherTool):
    def execute(self, action):
        result = super().execute(action)
        if action.action_id == "a2":
            return replace(result, action_id="a1")
        return result


def main():
    check_env()
    controller = Controller(FixedModel(PREVIOUS), WeatherTool(PREVIOUS), WeatherValidator())
    for limit in (3, 4, 5):
        result = controller.run(TASK, limit)
        show(result)
        assert result.events[7].payload.evidence == {"成都": 12}
        assert result.reason == ("completed" if limit == 5 else "max_turns")
        assert (result.answer is None) == (limit < 5)
        if limit >= 4:
            assert result.events[8].payload == "continue"
            assert [obs.action_id for obs in result.observations] == ["a1", "a2", "a4"]
        if limit == 5:
            assert result.events[-2].payload.evidence == {"成都": 12, "北京": 8}
            # 改动返回给调用者的字典，确认历史快照仍保持原值。
            result.answer.temperatures["北京"] = 99
            assert result.events[-3].payload.payload.temperatures["北京"] == 8

    try:
        Controller(FixedModel(), MismatchedTool(), WeatherValidator()).run(TASK, 3)
    except ValueError as error:
        assert str(error) == "工具结果与动作标识不匹配"
    else:
        raise AssertionError("错误动作标识被接收")
    print("通过 · 三个预算出口、历史快照和错误动作标识均符合预期。")


if __name__ == "__main__":
    main()
