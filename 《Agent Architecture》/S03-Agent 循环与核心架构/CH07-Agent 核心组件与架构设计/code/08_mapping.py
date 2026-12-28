"""7.6 上游改成日期映射，保持工具语义和控制器不变。"""
from common.demo import run, DAY, show
from common.weather import ToolSystem, ToolError, get_location, finite


def from_mapping(data, day):
    # 迁移练习的参考实现。先检查指标语义，再取目标日。
    if data.get("metric") != "daily_high_c":
        raise ToolError("unsupported_metric")
    if day not in data["values"]:
        raise ToolError("missing_target_date")
    value = data["values"][day]
    if not finite(value):
        raise ToolError("bad_temperature")
    return value


for metric, values, reason in [
    ("daily_high_c", {DAY: 24}, "completed"),
    ("daily_high_c", {"2026-12-29": 11}, "missing_data"),
    ("current_c", {DAY: 24}, "missing_data")
]:
    def weather(latitude, longitude, timezone, date):
        if latitude == 39.90:
            return 16
        return from_mapping({"metric": metric, "values": values}, date)

    r = run(tools=ToolSystem(get_location, weather))
    print("新接口", metric, values)
    show(r)
    assert r["reason"] == reason
    if reason == "completed":
        assert r["answer"]["delta"] == 8
    else:
        assert r["state"].highs == {"北京": 16}
        assert r["trace"][1]["actions"][0]["result"]["error"] == (
            "missing_target_date" if metric == "daily_high_c" else "unsupported_metric")
print("结论：日期映射可以适配，当前温度无法替代日最高温。")
