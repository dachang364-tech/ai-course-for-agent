"""区分漏记事件与模型收到非预期反馈。"""

from harness import Controller, check_env, first_difference
from weather import FixedModel, PREVIOUS, SourceValidator, TASK, WeatherTool, WeatherValidator


def main():
    check_env()
    result = Controller(FixedModel(PREVIOUS), WeatherTool(PREVIOUS), WeatherValidator()).run(TASK, 5)
    events = result.events
    assert events[8].payload == "continue"
    # 只删副本中的第 9 条，原始 seq 保留，后续事件整体前移。
    incomplete = events[:8] + events[9:]
    diff = first_difference(events, incomplete)
    print("两份记录第 9 行", events[8].kind, incomplete[8].kind, "首差异", diff)
    assert diff == ("missing", (3, "decided", 1))
    assert events[9].payload == incomplete[8].payload
    other = Controller(FixedModel(PREVIOUS), WeatherTool(PREVIOUS), WeatherValidator()).run(TASK, 5)
    assert events[9].run_id != other.events[9].run_id
    assert first_difference(events, other.events) is None
    try:
        Controller(FixedModel(), WeatherTool(), SourceValidator()).run(TASK, 5)
    except ValueError as error:
        assert str(error) == "第 4 轮输入与补查北京的脚本不匹配"
        print(error)
    else:
        raise AssertionError("模型在反馈不匹配时仍继续回放")
    print("通过 · 记录缺项和回放输入失配可以分别定位。")


if __name__ == "__main__":
    main()
