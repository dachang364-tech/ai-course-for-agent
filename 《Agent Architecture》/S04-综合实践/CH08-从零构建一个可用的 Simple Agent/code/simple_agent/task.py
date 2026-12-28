"""任务候选结构及确认前检查。"""
from dataclasses import dataclass


@dataclass(frozen=True)
class Task:
    kind: str
    cities: tuple[str, ...] = ()
    date_text: str | None = None

def prepare_task(candidate):

    if not isinstance(candidate, dict):
        return None, "invalid_intent"

    if set(candidate) != {
        "task", "cities", "date_text"
    }:
        return None, "invalid_intent"

    kind = candidate["task"]
    cities = candidate["cities"]
    date_text = candidate["date_text"]

    if not isinstance(cities, list):
        return None, "invalid_intent"

    if any(
        not isinstance(city, str) or not city.strip()
        for city in cities
    ):
        return None, "invalid_intent"

    if date_text is not None and not isinstance(date_text, str):
        return None, "invalid_intent"

    if kind == "unclear":
        return None, "clarify"

    if kind == "other":
        return Task(kind="other"), "ready"

    if kind != "weather_query":
        return None, "invalid_intent"

    if not 1 <= len(cities) <= 2:
        return None, "clarify"

    if len(set(cities)) != len(cities):
        return None, "clarify"

    if date_text != "明天":
        return None, "clarify"

    return Task(
        kind="weather_query",
        cities=tuple(cities),
        date_text=date_text
    ), "ready"
