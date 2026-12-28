"""复用 CH05 的注册、参数校验、调用配对与响应读取。"""
import json
from collections import Counter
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


def check_city(params):
    if not params["city"].strip():
        return "empty_city"
    return None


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


def failure(code):
    return {"ok": False, "error": code}


def validate_ids(calls):
    ids = [call.get("call_id") for call in calls]
    if any(not isinstance(key, str) or not key.strip() for key in ids):
        raise ValueError("调用 ID 缺失")
    if len(set(ids)) != len(ids):
        raise ValueError("调用 ID 重复")
    return ids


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
