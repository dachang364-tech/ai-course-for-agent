"""只用于离线教学。真正的 SDK 负责构建请求，下面的函数替代远程服务。"""
import json
import httpx
from openai import OpenAI

QUESTION = "哪座城市更暖？相差几度？"


def prompt(cd=12, bj=8):
    return f"成都{cd}℃，北京{bj}℃。{QUESTION}"


# 返回值是事先写好的样本。没有调用模型，也没有在这里计算温差。
ANSWERS = {prompt(): "成都更暖，高4℃。", prompt(7, 13): "北京更暖，高6℃。"}


def offline(case="ok", sent=None, answers=None):
    samples = ANSWERS if answers is None else answers

    def handle(req):
        body = json.loads(req.content)
        if sent is not None:
            sent.append(body)
        if case == "timeout":
            raise httpx.ReadTimeout("模拟响应超时", request=req)
        if case == "401":
            return httpx.Response(401, json={"error": {"message": "模拟认证失败"}})

        text = samples.get(body["input"], "样本中没有这个问题。")
        part = {"type": "output_text", "text": text, "annotations": []}
        message = dict(id="msg_demo", role="assistant", type="message",
                       status="completed", content=[part])
        # 只保留本章用到的字段，用量是固定的教学数字。
        data = dict(id="resp_demo", object="response", status="completed",
                    output=[message], usage=dict(input_tokens=120, output_tokens=30,
                                                 total_tokens=150))
        if case == "refusal":
            message["content"] = [dict(type="refusal", refusal="模拟拒绝")]
        elif case == "partial":
            data.update(status="incomplete", incomplete_details={"reason": "max_output_tokens"})
            message["status"] = "incomplete"
            part["text"] = "成都"
        elif case == "empty":
            data["output"] = []
        elif case == "failed":
            data.update(status="failed", output=[], usage=None,
                        error=dict(code="server_error", message="模拟生成失败"))
        if not body.get("stream"):
            return httpx.Response(200, json=data)

        # 只保留影响展示与判定的 SSE 事件。cut 模拟在文本块结束后提前断流。
        events = [dict(type="response.output_text.delta", delta=s)
                  for s in (text[:2], text[2:])]
        events.append(dict(type="response.output_text.done", text=text))
        if case != "cut":
            events.append(dict(type="response.completed", response=data))
        raw = "".join("event: " + e["type"] + "\ndata: " + json.dumps(e) + "\n\n"
                      for e in events)
        return httpx.Response(200, text=raw, headers={"content-type": "text/event-stream"})

    return OpenAI(api_key="demo", base_url="https://mock.invalid/v1", max_retries=0,
                  http_client=httpx.Client(transport=httpx.MockTransport(handle)))
