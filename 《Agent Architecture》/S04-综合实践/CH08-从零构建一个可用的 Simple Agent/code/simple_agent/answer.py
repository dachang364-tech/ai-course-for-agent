"""核对候选事实，生成面向用户的输出。"""
def expected_answer(state):

    # 检查是否缺少目标城市的天气事实
    missing = [
        city
        for city in state.cities
        if city not in state.highs
    ]

    if missing:
        return "missing_data", None

    # 检查目标日期
    dates = {
        state.target_dates[city]
        for city in state.cities
    }

    if len(dates) != 1:
        return "different_dates", None

    answer = {
        "date": next(iter(dates)),
        "unit": "C",
        "highs": {
            city: state.highs[city]
            for city in state.cities
        }
    }

    # 只有比较任务才需要温差
    if len(state.cities) == 2:

        a, b = state.cities

        answer["delta"] = round(
            state.highs[a] - state.highs[b],
            2
        )

    return "completed", answer

def evaluate_answer(state, candidate):

    reason, expected = expected_answer(state)

    if reason != "completed":
        return reason

    if candidate != expected:
        return "wrong_answer"

    # 避免 Python 中 True == 1 的情况
    if any(
        type(value) not in (int, float)
        for value in candidate["highs"].values()
    ):
        return "wrong_answer"

    if "delta" in expected:

        if type(candidate["delta"]) not in (int, float):
            return "wrong_answer"

    return "completed"

def clothing_advice(high):

    if high >= 20:

        return "可考虑轻便外套"

    return "可考虑较厚外套"

def render_weather_answer(answer, cities):

    lines = [
        f"查询日期：{answer['date']}"
    ]

    highs = answer["highs"]

    for city in cities:

        high = highs[city]
        advice = clothing_advice(high)

        lines.append(
            f"{city}最高温度为{high}℃，{advice}。"
        )

    if len(cities) == 2:

        a, b = cities
        delta = answer["delta"]

        if delta > 0:

            lines.append(
                f"{a}比{b}高{abs(delta)}℃。"
            )

        elif delta < 0:

            lines.append(
                f"{a}比{b}低{abs(delta)}℃。"
            )

        else:

            lines.append(
                "两个城市的最高温度相同。"
            )

    lines.append(
        "以上穿衣建议仅依据日最高温度，"
        "实际还需结合早晚温差、降雨和风速。"
    )

    return "\n".join(lines)
