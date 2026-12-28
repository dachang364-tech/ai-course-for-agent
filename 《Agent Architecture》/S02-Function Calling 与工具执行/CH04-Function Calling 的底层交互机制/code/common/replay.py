"""只替换 HTTP 传输。真实 SDK 编码请求并解析预置响应。"""
from contextlib import contextmanager
import json
import httpx
from openai import OpenAI


def call(key, name="get_location", **params):
    return dict(type="function_call", id="fc_" + key, call_id="call_" + key,
                name=name, arguments=json.dumps(params, ensure_ascii=False, separators=(",", ":")))


def message(text, refusal=False):
    part = (dict(type="refusal", refusal=text) if refusal
            else dict(type="output_text", text=text, annotations=[]))
    return dict(type="message", role="assistant", id="msg_1",
                status="completed", content=[part])


A = call("A", city="成都")
B = call("B", city="北京")
T = call("T", "get_current_time", timezone="Asia/Shanghai")
M = message("我先查询两个城市的地理位置。")
R = message("无法处理该请求。", refusal=True)


@contextmanager
def replay(output, status="completed"):
    body = {}

    def respond(request):
        # 保留真正序列化后的请求体，响应由实验指定，不预测模型选择。
        body.update(json.loads(request.content))
        return httpx.Response(200, json=dict(id="resp_001", object="response",
                                            status=status, output=output))

    with OpenAI(api_key="offline", base_url="https://offline.invalid/v1",
                http_client=httpx.Client(transport=httpx.MockTransport(respond))) as client:
        yield client, body
