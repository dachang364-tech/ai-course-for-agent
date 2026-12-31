"""工具和规则分别替换后，第一处业务差异在哪里？"""

from harness import Controller, check_env, first_difference, show
from weather import FixedModel, PREVIOUS, SourceValidator, TASK, WeatherTool, WeatherValidator


def main():
    check_env()
    baseline = Controller(FixedModel(), WeatherTool(), WeatherValidator()).run(TASK, 3)
    # 模型检查变更后的日期，但仍返回同一个候选。
    wrong_day = Controller(FixedModel(PREVIOUS), WeatherTool(PREVIOUS), WeatherValidator()).run(TASK, 3)
    strict = Controller(FixedModel(), WeatherTool(), SourceValidator()).run(TASK, 3)
    for result in (baseline, wrong_day, strict):
        show(result)
    # 输入断言随日期改变，但用于比较的三轮模型回复必须相同。
    def replies(result):
        return [event.payload for event in result.events if event.kind == "model_reply"]

    assert len(replies(baseline)) == 3
    assert replies(baseline) == replies(wrong_day) == replies(strict)
    print("三组运行的两次查询请求和最终候选逐项相同。")
    assert baseline.reason == "completed"
    assert wrong_day.reason == strict.reason == "max_turns"
    assert wrong_day.answer is strict.answer is None
    for result, seq, key in ((wrong_day, 6, (2, "tool_observed", 1)),
                             (strict, 8, (3, "validated", 1))):
        diff = first_difference(baseline.events, result.events)
        print("首次差异", diff, "序号", seq)
        assert diff == ("value", key)
        assert result.events[seq - 1].kind == key[1]

    # 只复用基准记录，无须重新执行工具。
    def inputs_at(events, index):
        event = events[index]
        assert event.kind == "model_reply" and event.payload.kind == "candidate"
        prior = tuple(e.payload for e in events[:index] if e.kind == "tool_observed")
        return event.payload.payload, prior

    candidate, observations = inputs_at(baseline.events, 6)
    original = WeatherValidator().check(TASK, candidate, observations)
    stricter = SourceValidator().check(TASK, candidate, observations)
    assert original.accepted and not stricter.accepted
    assert original.evidence == stricter.evidence
    # 第 4 轮才得到的观察不能用于第 3 轮。两个候选数值相同。
    retry = Controller(FixedModel(PREVIOUS), WeatherTool(PREVIOUS), WeatherValidator()).run(TASK, 5)
    early, before = inputs_at(retry.events, 6)
    late, after = inputs_at(retry.events, 12)
    assert early == late and len(before) == 2 and len(after) == 3
    replayed = WeatherValidator().check(TASK, early, before)
    assert replayed == retry.events[7].payload and not replayed.accepted
    assert WeatherValidator().check(TASK, late, after).accepted
    print("按提交时点复算，第 3 轮拒绝，第 5 轮通过。")
    print("通过 · 同一份观察可复算验收规则，工具结果和验证结果分别在第 6、8 条分歧。")


if __name__ == "__main__":
    main()
