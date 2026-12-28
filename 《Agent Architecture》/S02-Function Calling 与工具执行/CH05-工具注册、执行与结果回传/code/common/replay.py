"""替换 HTTP 传输，记录 SDK 实际发送的数据，固定模型回复。"""
from contextlib import contextmanager
import json

import httpx
from openai import OpenAI


def call(key, city, days=2, name="get_forecast"):
    params = {"city": city}
    if days is not None:
        params["days"] = days
    return {"type": "function_call", "id": "fc_" + key, "call_id": "call_" + key,
            "name": name, "arguments": json.dumps(params, ensure_ascii=False)}


def message(text):
    return {"type": "message", "id": "msg_1", "status": "completed", "role": "assistant",
            "content": [{"type": "output_text", "text": text, "annotations": []}]}


A = call("A", "成都")
B = call("B", "北京")
L = call("L", "北京", None, "get_location")
QUESTION = "查成都和北京从今天起两天的最高温，比较明天哪个城市更热，差几度。"


def slow_beijing(city, days):
    # 为了稳定重放，这里只模拟外部工具已抛出的超时。
    from .system import get_forecast
    if city == "北京":
        raise TimeoutError
    return get_forecast(city, days)


@contextmanager
def replay(*replies):
    sent = []

    def respond(request):
        index = len(sent)
        sent.append(json.loads(request.content))
        assert index < len(replies), "程序发出了计划之外的模型请求"
        return httpx.Response(200, json={
            "object": "response", "id": f"resp_{index}", "status": "completed",
            "output": replies[index],
        })

    transport = httpx.MockTransport(respond)
    with OpenAI(api_key="offline", base_url="https://offline.invalid/v1", max_retries=0,
                http_client=httpx.Client(transport=transport)) as client:
        yield client, sent
