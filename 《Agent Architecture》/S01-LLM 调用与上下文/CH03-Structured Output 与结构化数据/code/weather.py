"""与讲义保持一致的提取、校验和需求判断函数。"""
import guard
import json
import re

import openai
from jsonschema import Draft202012Validator
from common.llm_client import classify

weather_schema = {
    "type": "object",

    "properties": {
        "cities": {
            "type": "array",
            "items": {
                "type": "string"
            }
        },

        "date_text": {
            "anyOf": [
                {"type": "string"},
                {"type": "null"}
            ]
        },

        "task": {
            "type": "string",
            "enum": [
                "weather_query",
                "other",
                "unclear"
            ]
        }
    },

    "required": [
        "cities",
        "date_text",
        "task"
    ],

    "additionalProperties": False
}


# 先检查 Schema 本身是否符合规范
Draft202012Validator.check_schema(weather_schema)

# 再创建用于检查实际数据的校验器
validator = Draft202012Validator(weather_schema)


rule = (
    "只提取用户当前的需求，返回一个 JSON 对象，不回答天气。"
    "cities 按用户表达顺序列出仍要查询的城市，未知用空数组。"
    "date_text 保留原话中的共同日期，未知用 null。"
    "task 只选 weather_query、other 或 unclear。"
    "其他任务和意图不明时返回空城市与 null 日期。"
    "结合仍适用的前文，遵循用户最新更正，不猜测。"
)


def request_args(model, messages, mode="strict"):
    args = {"model": model, "instructions": rule, "input": messages}
    if mode == "prompt":
        return args
    if mode == "json":
        fmt = {"type": "json_object"}
    elif mode == "strict":
        fmt = {
            "type": "json_schema",
            "name": "weather_request",
            "strict": True,
            "schema": weather_schema
        }
    else:
        raise ValueError("未知的输出模式")
    args["text"] = {"format": fmt}
    return args


def parse_result(result):
    if result.status != "ok":
        return result.status, result.detail

    try:
        data = json.loads(result.text)
    except json.JSONDecodeError as error:
        return "invalid_json", {
            "line": error.lineno,
            "column": error.colno,
            "message": error.msg
        }

    errors = list(validator.iter_errors(data))
    if errors:
        return "invalid_schema", [
            {"path": e.json_path, "rule": e.validator, "message": e.message}
            for e in errors
        ]

    return "candidate", data


def extract(client, model, messages):
    args = request_args(model, messages)
    try:
        response = client.responses.create(**args)
    except openai.APITimeoutError:
        return "timeout", "远端结果未知"
    except openai.APIConnectionError:
        return "connection_error", "未建立正常连接"
    except openai.APIStatusError as error:
        return "http_error", error.status_code

    return parse_result(classify(response))


def decide(data, evidence):
    if evidence is None:
        return "confirm", "请确认当前需求，暂不交接。"
    if "pairs" in evidence:
        return "split", evidence["pairs"]

    # 先核对任务，防止把“写一首关于成都的诗”送进天气流程。
    if data["task"] != evidence["task"]:
        return "review", ["task"]
    if data["task"] == "other":
        return "other", "转到其他任务"
    if data["task"] == "unclear":
        return "ask", "你希望我帮你做什么？"

    # 先检查错提和漏提，再处理用户确实没说的部分。
    different = [key for key in ("cities", "date_text")
                 if data[key] != evidence[key]]
    if different:
        return "review", different

    missing = []
    if not data["cities"] or any(not c.strip() for c in data["cities"]):
        missing.append("城市")
    if not (data["date_text"] or "").strip():
        missing.append("日期")
    if missing:
        return "ask", "请补充查询" + "和".join(missing) + "。"
    return "ready", data


def weather(cities, day):
    return {"cities": cities, "date_text": day, "task": "weather_query"}

def read_evidence(text, previous=None):
    text = text.strip().rstrip("。？?")
    city = r"(成都|北京|上海|南京|杭州|苏州)"
    day = r"(今天|明天|后天)"
    if text in {"帮我写一首诗", "帮我写一首关于成都的诗"}:
        return {"cities": [], "date_text": None, "task": "other"}
    if text == "帮我看看":
        return {"cities": [], "date_text": None, "task": "unclear"}

    # 先保留每座城市和日期的对应关系。
    pair = re.fullmatch(r"(?:帮我)?查(?:询)?" + city + day + "、" +
                        city + day + r"的天气", text)
    if pair:
        c1, d1, c2, d2 = pair.groups()
        if d1 != d2:
            return {"pairs": [(c1, d1), (c2, d2)]}
        return weather([c1, c2], d1)

    direct = re.fullmatch(r"(?:帮我)?查(?:询|一下)?" + city +
                          "(?:和" + city + ")?" + day + r"?的天气", text)
    if direct:
        c1, c2, d = direct.groups()
        return weather([c1, c2] if c2 else [c1], d)
    when = re.fullmatch(r"帮我查一下" + day + r"的天气", text)
    if when:
        return weather([], when.group(1))

    if not previous or previous["task"] != "weather_query":
        return None
    follow = re.fullmatch("那" + city + "呢", text)
    if follow:
        return weather([follow.group(1)], previous["date_text"])
    change = re.fullmatch(city + "不查了，改成" + city, text)
    if change:
        old, new = change.groups()
        if old in previous["cities"] and new not in previous["cities"]:
            cities = [new if c == old else c for c in previous["cities"]]
            return weather(cities, previous["date_text"])
    return None


def handle(client, model, history, text, previous=None):
    evidence = read_evidence(text, previous)
    if evidence is not None and "pairs" in evidence:
        return "split", evidence["pairs"]

    user = {"role": "user", "content": text}
    messages = history + [user]
    status, value = extract(client, model, messages)
    if status != "candidate":
        return status, value
    return decide(value, evidence)
