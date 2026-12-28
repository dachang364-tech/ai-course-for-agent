"""真实 SDK + 本地模拟传输。模型超时用显式事件注入。"""
from contextlib import contextmanager
import json
import httpx
from openai import OpenAI, APITimeoutError
from system import parse_response, registry, get_forecast
from .loop import DAY

BOTH = ("成都", "北京")
Q = "比较成都和北京明天的最高温。"
TIMEOUT = object()


def call(key, city, days=2):
    return tool(key, "get_forecast", city=city, days=days)


def tool(key, name, **params):
    return dict(type="function_call", name=name, id="fc_" + key, call_id="call_" + key,
                arguments=json.dumps(params, ensure_ascii=False))


A, B = call("A", "成都"), call("B", "北京")


def message(text):
    return [{"type": "message", "id": "msg_1", "status": "completed", "role": "assistant",
             "content": [{"type": "output_text", "text": text, "annotations": []}]}]


def answer(values=(21, 16), cities=BOTH, day=DAY, unit="C", delta=5):
    data = {"date": day, "unit": unit, "highs": dict(zip(cities, values, strict=True))}
    if len(cities) == 2:
        data["delta"] = delta
    return message(json.dumps(data, ensure_ascii=False))


@contextmanager
def simulation(*steps, fail_beijing=False):
    sent = []
    failed = False

    def forecast(city, days):
        nonlocal failed
        if fail_beijing and city == "北京" and not failed:
            failed = True
            raise TimeoutError
        return get_forecast(city, days)

    def reply(request):
        body = json.loads(request.content)
        index = len(sent)
        sent.append(body["input"])
        assert index < len(steps), "意外的额外模型请求"
        output = steps[index]
        if output is TIMEOUT:
            raise httpx.ReadTimeout("预置失败", request=request)
        if callable(output):
            output = output(sent[-1])
        return httpx.Response(200, json=dict(id=f"resp_{index}", status="completed",
                                            object="response", output=output))

    entry = registry["get_forecast"]
    original = entry["fn"]
    entry["fn"] = forecast
    try:
        with OpenAI(api_key="offline", base_url="https://offline.invalid/v1", max_retries=0,
                    http_client=httpx.Client(transport=httpx.MockTransport(reply))) as client:
            def model(context):
                try:
                    res = client.responses.create(model="mock", input=context,
                        tools=[v["definition"] for v in registry.values()])
                except APITimeoutError as exc:
                    raise TimeoutError from exc
                return [item.model_dump(exclude_unset=True) for item in res.output], parse_response(res)
            yield model, sent
    finally:
        entry["fn"] = original


def verify_inputs(trace, sent):
    # 对比截获的 HTTP 数据，而非只读内存里的最终文本。
    assert len(sent) == len(trace)
    for i, event in enumerate(trace):
        assert sent[i] == event["input"], f"第 {i+1} 次发送内容不符"
        if i:
            prev = trace[i - 1]
            expected = sent[i-1] + prev.get("output", []) + prev.get("results", [])
            assert sent[i] == expected, f"第 {i+1} 次反馈不完整"


def show(result):
    for e in result["trace"]:
        print(e["round"], "输入项", len(e["input"]), e["event"],
              "动作(ID、是否执行、结果)", e["actions"], "连续无进展", e.get("stalls", "-"))
    print("停止", result["reason"], "模型尝试", result["attempts"],
          "工具执行", result["executions"], "有效温度", result["highs"])
