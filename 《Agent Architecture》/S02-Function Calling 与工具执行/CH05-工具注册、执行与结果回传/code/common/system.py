"""CH05 课堂实现。只注册本轮允许模型使用的本地工具。"""
FORECASTS = {"成都": [18, 21], "北京": [13, 16]}


def get_forecast(city: str, days: int):
    """从今天起，按天返回最高温。这里只使用课堂固定数据。"""
    if city not in FORECASTS:
        raise LookupError("没有该城市的预报")
    return {"city": city, "high_c": FORECASTS[city][:days]}


from jsonschema import Draft202012Validator


def register(registry, definition, fn, check):
    name = definition["name"]
    if name in registry:
        raise ValueError(f"重复注册 {name}")
    if not callable(fn) or not callable(check):
        raise TypeError("函数和校验器都必须可调用")

    schema = definition["parameters"]
    Draft202012Validator.check_schema(schema)
    registry[name] = {
        "definition": definition,
        "fn": fn,
        "schema": Draft202012Validator(schema),
        "check": check,
    }


forecast_tool = {
    "type": "function",
    "name": "get_forecast",
    "description": "查询指定城市从今天开始连续若干天的最高温，单位为摄氏度。",
    "parameters": {
        "type": "object",
        "properties": {
            "city": {"type": "string", "description": "城市名称"},
            "days": {"type": "integer", "description": "包含今天在内的查询天数"}
        },
        "required": ["city", "days"],
        "additionalProperties": False
    },
    "strict": True
}


def check_city(params):
    if not params["city"].strip():
        return "empty_city"
    return None


def check_forecast(params):
    error = check_city(params)
    if error:
        return error
    if type(params["days"]) is not int:
        return "python_type"
    if not 1 <= params["days"] <= 2:
        return "days_range"
    return None


import json


def parse_args(entry, raw):
    try:
        params = json.loads(raw)
    except (TypeError, ValueError):
        return None, "bad_json"

    if not entry["schema"].is_valid(params):
        return None, "schema"
    error = entry["check"](params)
    if error:
        return None, error
    return params, None


registry = {}
register(registry, forecast_tool, get_forecast, check_forecast)
tools = [entry["definition"] for entry in registry.values()]


def failure(code):
    return {"ok": False, "error": code}


def execute_tool(call):
    entry = registry.get(call["name"])
    if entry is None:
        return failure("unknown_tool")

    params, error = parse_args(entry, call["arguments"])
    if error:
        return failure(error)

    try:
        data = entry["fn"](**params)
    except TimeoutError:
        return failure("timeout")
    except LookupError:
        return failure("no_data")
    except Exception:
        return failure("execution_failed")
    return {"ok": True, "data": data}


def validate_ids(calls):
    ids = [call.get("call_id") for call in calls]
    if any(not isinstance(key, str) or not key.strip() for key in ids):
        raise ValueError("调用 ID 缺失")
    if len(set(ids)) != len(ids):
        raise ValueError("调用 ID 重复")
    return ids


def execute_batch(calls):
    validate_ids(calls)
    results = {}
    for call in calls:
        results[call["call_id"]] = execute_tool(call)
    return results


from collections import Counter


def check_pairs(calls, outputs):
    expected = validate_ids(calls)
    actual = [item.get("call_id") for item in outputs]
    if Counter(expected) != Counter(actual):
        raise ValueError("调用与结果没有逐一配对")


location_tool = {
    "type": "function",
    "name": "get_location",
    "description": "查询一座城市的位置与时区。",
    "parameters": {
        "type": "object",
        "properties": {"city": {"type": "string"}},
        "required": ["city"],
        "additionalProperties": False
    },
    "strict": True
}


def get_location(city: str):
    # 两条固定样例，坐标仅用于演示
    lat, lon = {"成都": (30.67, 104.06), "北京": (39.90, 116.41)}[city]
    return {"city": city, "latitude": lat, "longitude": lon,
            "timezone": "Asia/Shanghai"}


def parse_response(response):
    if response.status != "completed":
        return {"kind": "not_completed", "status": response.status}
    calls = []
    for item in response.output:
        if item.type == "message":
            if any(p.type == "refusal" for p in item.content):
                return {"kind": "refusal"}
        elif item.type == "function_call":
            calls.append({"name": item.name, "arguments": item.arguments,
                          "call_id": item.call_id})
    if calls:
        return {"kind": "tool_calls", "tool_calls": calls,
                "text": response.output_text}
    text = response.output_text
    return {"kind": "text" if text.strip() else "empty", "text": text}


def make_tool_output(call_id, result):
    """将本地执行结果转换为模型接口需要的格式。"""

    return {
        "type": "function_call_output",
        "call_id": call_id,
        "output": json.dumps(
            result,
            ensure_ascii=False
        )
    }


def run_checked_round(client, model, question):
    # 声明和执行都使用本次运行的同一份注册表
    definitions = [entry["definition"] for entry in registry.values()]
    initial = [{"role": "user", "content": question}]
    options = {"model": model, "tools": definitions, "tool_choice": "auto"}

    first = client.responses.create(input=initial, **options)
    parsed = parse_response(first)
    if parsed["kind"] != "tool_calls":
        return parsed

    calls = parsed["tool_calls"]
    results = execute_batch(calls)
    outputs = [make_tool_output(key, value) for key, value in results.items()]
    check_pairs(calls, outputs)

    next_input = [*initial, *first.output, *outputs]
    second = client.responses.create(input=next_input, **options)
    return parse_response(second)
