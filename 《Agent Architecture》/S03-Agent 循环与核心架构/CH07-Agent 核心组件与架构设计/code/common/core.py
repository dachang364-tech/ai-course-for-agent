"""单次任务的上下文、证据、控制器。"""
from copy import deepcopy
from datetime import datetime, timezone
import json
from system import validate_ids, make_tool_output, check_pairs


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

    def evaluate(self, answer):
        if any(c not in self.highs for c in self.cities):
            return "missing_data"
        a, b = self.cities
        if self.target_dates[a] != self.target_dates[b]:
            return "different_dates"
        expected = dict(date=self.target_dates[a], unit="C", highs=self.highs,
                        delta=round(self.highs[a] - self.highs[b], 2))
        # Python 中 True == 1，禁止布尔值冒充温度或差值。
        if (answer == expected and type(answer["delta"]) in (int, float)
                and all(type(t) in (int, float) for t in answer["highs"].values())):
            return "completed"
        return "wrong_answer"


class Agent:
    def __init__(self, llm, tools, context_factory=ContextManager,
                 state_factory=WeatherState, max_calls=5):
        self.llm, self.tools = llm, tools
        self.context_factory, self.state_factory = context_factory, state_factory
        self.max_calls = max_calls

    def run(self, question, cities):
        state = self.state_factory(cities)
        context = self.context_factory(question)
        trace = []
        failures = stalls = 0

        def stop(reason, answer=None):
            if trace:
                trace[-1]["stop"] = reason
            return dict(reason=reason, answer=answer if reason == "completed" else None,
                        state=state, trace=trace, context=context.build())

        # 本控制器专门比较两座不同城市。
        if len(set(state.cities)) != 2 or len(state.cities) != 2:
            return stop("clarify")
        for attempt in range(1, self.max_calls + 1):
            items = context.build()
            event = dict(attempt=attempt, input=deepcopy(items), actions=[])
            trace.append(event)
            try:
                reply = self.llm.generate(items, self.tools.definitions())
            except TimeoutError:
                event["kind"] = "timeout"
                failures += 1
                if failures >= 2:
                    return stop("retry_exhausted")
                continue
            failures = 0
            event.update(kind=reply.kind, output=reply.output)
            if reply.kind == "text":
                return stop(state.evaluate(reply.answer), reply.answer)
            if reply.kind != "tool_calls":
                return stop(reply.kind)
            try:
                validate_ids(reply.calls)
            except ValueError:
                return stop("invalid_ids")

            before = state.facts()
            results = []
            for call in reply.calls:
                result = self.tools.execute(call, state)
                state.record(call, result)
                event["actions"].append(dict(call=call, result=result))
                results.append(make_tool_output(call["call_id"], result))
            check_pairs(reply.calls, results)
            context.append_turn(reply.output, results)
            event.update(results=results, facts=state.facts())
            stalls = stalls + 1 if before == state.facts() else 0
            if any(a["result"].get("error") == "ambiguous_city" for a in event["actions"]):
                return stop("clarify")
            if stalls >= 2:
                return stop("no_progress")
        return stop("limit")
