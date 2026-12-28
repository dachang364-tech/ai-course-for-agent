"""本地样本替代远端生成，保留 SDK 真实的请求构造与响应解析。"""
import guard
import json
import httpx
import openai

QUESTION = "帮我查询成都和北京明天的天气"


def offline(sent, samples):
    """每个样本为 (状态, 正文或候选字典)，依次消耗。"""
    def receive(request):
        index = len(sent)
        sent.append(json.loads(request.content))
        state, value = samples[index]
        if state == "timeout":
            raise httpx.ReadTimeout("模拟超时", request=request)
        if state == "bad_request":
            return httpx.Response(400, json={"error": {"message": "模拟请求错误"}})
        text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
        content = [{"type": "output_text", "text": text, "annotations": []}]
        if state == "refused":
            content = [{"type": "refusal", "refusal": text}]
        message = dict(id=f"msg_{index}", type="message", role="assistant",
                       status="completed", content=content)
        data = dict(id=f"resp_{index}", status="completed", output=[message])
        if state == "incomplete":
            message["status"] = "incomplete"
            data.update(status="incomplete", incomplete_details={"reason": "max_output_tokens"})
        return httpx.Response(200, json=data)

    return openai.OpenAI(api_key="offline", base_url="https://example.invalid/v1",
                         max_retries=0, http_client=httpx.Client(transport=httpx.MockTransport(receive)))
