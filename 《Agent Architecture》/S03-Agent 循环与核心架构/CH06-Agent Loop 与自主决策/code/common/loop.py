"""CH06 控制器。只在本次固定日期、固定数据任务内复用成功记录。"""
import json
from system import (register, registry, location_tool, get_location, check_city, failure,
                    execute_tool, validate_ids, check_pairs, make_tool_output, parse_args)


def get_weather(latitude, longitude):
    # 只接受已查询到的样例坐标，返回指定教学日期的预报。
    city, temp = {(39.90, 116.41): ("北京", 16), (30.67, 104.06): ("成都", 21)}[latitude, longitude]
    return {"city": city, "date": DAY, "unit": "C", "high": temp}


weather_tool = {
    "type": "function", "name": "get_weather", "strict": True,
    "description": "按坐标查询固定样例日期的最高温。",
    "parameters": {"type": "object", "properties": {
        "latitude": {"type": "number"}, "longitude": {"type": "number"}},
        "required": ["latitude", "longitude"], "additionalProperties": False}
}
register(registry, location_tool, get_location, check_city)
register(registry, weather_tool, get_weather, lambda params: None)


DAY = "2026-12-29"  # 本例固定今天为 12 月 28 日，两城均使用当地日期


def evaluate(cities, highs, answer):
    missing = [city for city in cities if city not in highs]
    if missing:
        return "missing_data"
    expected = {"date": DAY, "unit": "C",
                "highs": {city: highs[city] for city in cities}}
    if len(cities) == 2:
        # 差值保留正负号，顺序由任务目标指定
        expected["delta"] = highs[cities[0]] - highs[cities[1]]
    return "completed" if answer == expected else "wrong_answer"


def signature(call):
    params = json.loads(call["arguments"])
    return (call["name"], json.dumps(params, sort_keys=True, ensure_ascii=False))


def dispatch(call, cities, highs, known, seen):
    name = call["name"]
    entry = registry.get(name)
    if not entry:
        return failure("unknown_tool"), False
    params, error = parse_args(entry, call["arguments"])
    if error:
        return failure(error), False

    key = signature(call)
    if key in seen:
        return failure("duplicate"), False
    if name == "get_weather":
        coords = (params["latitude"], params["longitude"])
        if coords not in known.values():
            return failure("need_location"), False

    result = execute_tool(call)
    if result["ok"]:
        seen.add(key)
        data = result["data"]
        city = data["city"]
        if city in (cities or []):
            if name == "get_location":
                known[city] = (data["latitude"], data["longitude"])
            elif name == "get_forecast" and len(data["high_c"]) == 2:
                highs[city] = data["high_c"][1]
            elif name == "get_weather" and data["date"] == DAY and data["unit"] == "C":
                highs[city] = data["high"]
    return result, True


def run(question, cities, model, max_calls=5, stall_limit=2):
    context = [{"role": "user", "content": question}]
    trace, highs, known, seen = [], {}, {}, set()
    failures = stalls = executions = 0

    def stop(reason, text=None):
        if trace:
            trace[-1]["stop"] = reason
        return {"reason": reason, "text": text, "highs": highs,
                "attempts": len(trace), "executions": executions,
                "trace": trace, "context": context}

    while len(trace) < max_calls:
        event = {"round": len(trace) + 1, "input": context.copy(), "actions": []}
        trace.append(event)  # 发起模型请求之前就计入一次
        try:
            output, parsed = model(context.copy())
        except TimeoutError:
            failures += 1
            event["event"] = "model_timeout"
            if failures >= 2:
                return stop("retry_exhausted")
            continue

        failures = 0
        event.update(event=parsed["kind"], output=output)
        if cities == () and parsed["kind"] in ("text", "tool_calls"):
            # 上游确认缺少目标城市，即使模型猜了城市也不执行
            return stop("clarify", "请提供要查询的城市。")
        if parsed["kind"] == "text":
            text = parsed["text"]
            if cities is None:
                return stop("direct", text)
            try:
                answer = json.loads(text)
            except ValueError:
                return stop("wrong_answer")
            verdict = evaluate(cities, highs, answer)
            return stop(verdict, text if verdict == "completed" else None)
        if parsed["kind"] != "tool_calls":
            return stop(parsed["kind"])

        calls = parsed["tool_calls"]
        try:
            validate_ids(calls)
        except ValueError:
            return stop("invalid_ids")

        before = (highs.copy(), known.copy())
        results = []
        for call in calls:
            result, ran = dispatch(call, cities, highs, known, seen)
            executions += int(ran)
            event["actions"].append((call["call_id"], ran, result))
            results.append(make_tool_output(call["call_id"], result))
        check_pairs(calls, results)
        context.extend(output)
        context.extend(results)
        stalls = stalls + 1 if before == (highs, known) else 0
        event.update(results=results, highs=highs.copy(), known=known.copy(), stalls=stalls)
        if stalls >= stall_limit:
            return stop("no_progress")
    return stop("limit")
