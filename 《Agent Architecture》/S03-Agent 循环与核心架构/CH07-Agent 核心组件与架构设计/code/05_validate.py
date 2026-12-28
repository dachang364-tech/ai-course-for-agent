"""7.4 哪些 HTTP 成功结果仍不能作为事实？"""
from common.weather import extract_high, ToolError
from common.demo import DAY

for days, values, unit, expected in [
    (["2026-12-29", DAY], [19, 21], "°C", 21), ([DAY], [0], "°C", 0),
    (["2026-12-29"], [18], "°C", "missing_target_date"),
    ([DAY, DAY], [21, 22], "°C", "ambiguous_date"),
    ([DAY], [], "°C", "bad_series"), ([DAY], [None], "°C", "bad_temperature"),
    ([DAY], [True], "°C", "bad_temperature"), ([DAY], [16], "°F", "wrong_unit")
]:
    body = dict(daily=dict(time=days, temperature_2m_max=values),
                daily_units=dict(temperature_2m_max=unit))
    try:
        actual = extract_high(body, DAY)
    except ToolError as exc:
        actual = str(exc)
    print(days, values, unit, "→", actual)
    assert actual == expected
print("结论：先验证日期、数组、温度和单位。0℃是有效值。")
