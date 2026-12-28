"""复用 CH07 的任务状态与上下文。"""
from copy import deepcopy
from datetime import datetime, timezone

class ContextManager:
    def __init__(self, question):
        self.items = [{"role": "user", "content": question}]

    def build(self):
        return deepcopy(self.items)

    def append_turn(self, output, results):
        self.items.extend(deepcopy(output + results))


class WeatherState:
    def __init__(self, cities, started_at=None):
        self.cities = tuple(cities)
        self.started_at = started_at or datetime.now(timezone.utc)
        if self.started_at.utcoffset() is None:
            raise ValueError("需要带时区的任务启动时刻")
        self.locations, self.target_dates, self.highs = {}, {}, {}
        self.seen = set()
        self.tool_attempts = {}

    def facts(self):
        return deepcopy((self.locations, self.target_dates, self.highs))

    def record(self, call, result):
        if not result["ok"]:
            return
        data = result["data"]
        city = data["city"]
        if city not in self.cities:
            return
        self.seen.add((call["name"], city))
        if call["name"] == "get_location":
            self.locations[city] = {k: data[k] for k in
                                    ("latitude", "longitude", "timezone")}
            self.target_dates[city] = data["target_date"]
        elif (call["name"] == "get_weather"
              and data["date"] == self.target_dates.get(city)
              and data["unit"] == "C"):
            self.highs[city] = data["high"]
