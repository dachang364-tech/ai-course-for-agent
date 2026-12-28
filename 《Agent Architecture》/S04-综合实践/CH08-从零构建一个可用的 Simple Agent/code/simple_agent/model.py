"""同一原生 SDK 的三种请求模式。"""
import json
from dataclasses import dataclass, field
from openai import APITimeoutError, APIError
from .protocol import parse_response


@dataclass
class Reply:
    kind: str
    output: list
    calls: list = field(default_factory=list)
    answer: object = None


INTENT_SCHEMA = {
    "type": "object",
    "properties": {
        "task": {"type": "string", "enum": ["weather_query", "other", "unclear"]},
        "cities": {"type": "array", "items": {"type": "string"}},
        "date_text": {"type": ["string", "null"]}
    },
    "required": ["task", "cities", "date_text"],
    "additionalProperties": False
}
INTENT_INSTRUCTIONS = (
    "提取用户实际要求的天气任务、按原话排序的城市名、日期原文。"
    "排除被否定的地点。城市缺失返回空数组，日期缺失返回 null。"
    "普通问答为 other，不清楚为 unclear。不能猜城市、日期。"
)


def weather_instructions(task):
    fields = "date、unit（C）、highs（城市名映射到数值）"
    if len(task.cities) == 2:
        fields += "、delta（首城温度减次城温度，四舍五入两位小数）"
    return (
        f"已确认任务：城市顺序 {json.dumps(task.cities, ensure_ascii=False)}，"
        f"当地{task.date_text}最高温。先用 get_location，随后按反馈坐标、"
        "时区、target_date 调用 get_weather。缺日或超时最多补查一次。"
        f"不能猜测；结果齐全后仅返回 JSON，字段为 {fields}。"
        "如缺乏事实，可以返回不完整 JSON，程序会核对。"
    )


class OpenAILLMClient:
    def __init__(self, client, model):
        self.client, self.model = client, model

    def request(self, items, instructions, tools=None, intent=False, weather=False):
        options = dict(model=self.model, input=items,
                       instructions=instructions, store=False)
        if tools is not None:
            options["tools"] = tools
            options["include"] = ["reasoning.encrypted_content"]
        if intent:
            options["text"] = {"format": {
                "type": "json_schema", "name": "task", "strict": True,
                "schema": INTENT_SCHEMA
            }}
        try:
            response = self.client.responses.create(**options)
        except APITimeoutError as exc:
            raise TimeoutError from exc
        except APIError:
            return Reply("api_error", [])
        parsed = parse_response(response)
        output = [item.model_dump(exclude_unset=True) for item in response.output]
        kind = parsed["kind"]
        if kind != "text":
            if kind == "tool_calls" and not weather:
                return Reply("unexpected_tool_calls", output)
            return Reply(kind, output, parsed.get("tool_calls", []))
        value = parsed["text"]
        if intent or weather:
            try:
                value = json.loads(value)
            except ValueError:
                return Reply("bad_answer", output)
        return Reply("intent" if intent else "text", output, answer=value)

    def extract_intent(self, question):
        return self.request([{"role": "user", "content": question}],
                            INTENT_INSTRUCTIONS, intent=True)

    def chat(self, question):
        return self.request([{"role": "user", "content": question}],
                            "直接回答用户的普通问题，不调用天气工具。")

    def generate(self, items, tools, task):
        return self.request(items, weather_instructions(task), tools, weather=True)
