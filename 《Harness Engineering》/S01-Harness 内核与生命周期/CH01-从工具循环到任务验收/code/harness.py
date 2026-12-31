"""两城任务的核心函数。输入限定为目标城市查询或整数提交。"""
import sys
from pathlib import Path

# 直接使用课程环境，防止意外使用全局解释器。
if sys.prefix == sys.base_prefix or Path(sys.prefix).resolve() != (Path(__file__).resolve().parents[3] / "code/.venv").resolve():
    raise SystemExit("请从课程根目录使用 code/.venv/bin/python（Windows 用 code/.venv/Scripts/python.exe）运行。")


def record(observations, city, temperature):
    if temperature is None:
        return f"{city}查询失败，请重试"
    observations[city] = temperature
    return f"{city}气温为{temperature}°C"


def verify(cities, observations, candidate):
    first, second = cities
    missing = [city for city in cities if city not in observations]
    if missing:
        return False, "请先查询" + "、".join(missing)

    expected = observations[first] - observations[second]
    if candidate != expected:
        return False, f"温差错误，请按{first}减{second}重新计算"

    return True, "验收通过"


def run(cities, model, get_weather, max_turns):
    first, second = cities
    observations = {}
    messages = [("user", f"分别查询{first}和{second}，提交{first}减{second}的温差")]

    for turn in range(1, max_turns + 1):
        kind, value = model(messages)
        messages.append((kind, value))

        if kind == "query":
            temperature = get_weather(value)
            feedback = record(observations, value, temperature)
            messages.append(("tool", feedback))

            # 每次查询后，用最新记录重新判断还缺什么
            missing = [c for c in cities if c not in observations]
            detail = ("尚缺" + "、".join(missing)) if missing else "两城已查齐，等待提交温差"
            continue

        # 按本章约定，剩下的动作只可能是提交温差
        passed, detail = verify(cities, observations, value)
        if passed:
            return dict(status="已完成", reason="验收通过", detail=detail,
                        turns=turn, answer=value, observations=observations)

        messages.append(("feedback", detail))

    # 只有全部轮次都用完且没有提前成功，才会走到这里
    return dict(status="未完成", reason="轮次耗尽", detail=detail,
                turns=max_turns, answer=None, observations=observations)

def replay(replies, limit, weather=None, cities=("成都", "北京")):
    """每次运行使用独立的输入记录。打印下一轮真正收到的消息。"""
    if weather is None:
        weather = {"成都": 18, "北京": 12}
    sequence = iter(replies)
    inputs = []

    def model(messages):
        inputs.append(messages.copy())
        reply = next(sequence)
        print(f"第{len(inputs)}轮 收到 {messages[-1]} → 模型返回 {reply}")
        return reply

    result = run(cities, model, weather.get, limit)
    print("退出", result)
    return result, inputs
