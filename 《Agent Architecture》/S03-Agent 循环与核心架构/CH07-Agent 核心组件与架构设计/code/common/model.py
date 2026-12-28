"""只把模型的输出格式归一化，任务是否完成交给状态组件。"""
import json
from dataclasses import dataclass, field
from openai import APITimeoutError, APIError
from system import parse_response

INSTRUCTIONS = (
    "先分别调用 get_location 获取两城坐标、时区和 target_date，再用 get_weather "
    "查两城最高温。缺日时最多补查一次。不要猜测。最后只返回 JSON，键为 date、"
    "unit（值为 C）、highs（以中文城市名为键的数值对象）、delta（首城减次城，"
    "四舍五入到两位小数）。"
)


@dataclass
class Reply:
    kind: str
    output: list
    calls: list = field(default_factory=list)
    answer: object = None


class OpenAILLMClient:
    def __init__(self, client, model):
        self.client, self.model = client, model

    def generate(self, items, tools):
        try:
            response = self.client.responses.create(
                model=self.model, instructions=INSTRUCTIONS,
                input=items, tools=tools, store=False)
        except APITimeoutError as exc:
            raise TimeoutError from exc
        except APIError:
            return Reply("api_error", [])
        parsed = parse_response(response)
        output = [item.model_dump(exclude_unset=True) for item in response.output]
        if parsed["kind"] == "text":
            try:
                answer = json.loads(parsed["text"])
            except ValueError:
                return Reply("bad_answer", output)
            return Reply("text", output, answer=answer)
        return Reply(parsed["kind"], output, parsed.get("tool_calls", []))
