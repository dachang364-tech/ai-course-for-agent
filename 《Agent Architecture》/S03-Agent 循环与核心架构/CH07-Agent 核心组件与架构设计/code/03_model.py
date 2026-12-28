"""7.3 同一控制器替换模型。默认拦截真实 SDK，--live 才发送线上请求。"""
import common
import json
import os
import sys
import httpx
from openai import OpenAI
from common.demo import MockLLMClient, run, show, DAY
from common.model import OpenAILLMClient

if sys.argv[1:] == ["--live"]:
    if not all(os.getenv(k) for k in ("OPENAI_MODEL", "OPENAI_API_KEY")):
        raise SystemExit("请按运行环境说明配置模型和凭据")
    with OpenAI(max_retries=0, timeout=30) as client:
        result = run(OpenAILLMClient(client, os.environ["OPENAI_MODEL"]))
        show(result)
        if result["reason"] != "completed":
            raise SystemExit("线上模型未完成样例任务，请按上面的记录定位")
    print("结论：本次线上模型完成固定天气样例，不代表真实预报。")
    raise SystemExit

sent = []
def reply(request):
    body = json.loads(request.content)
    sent.append(body)
    assert [t["name"] for t in body["tools"]] == ["get_location", "get_weather"]
    out = MockLLMClient().generate(body["input"], body["tools"]).output
    return httpx.Response(200, json=dict(id="resp_1", object="response",
                                        status="completed", output=out))

with OpenAI(api_key="offline", base_url="https://offline.invalid/v1", max_retries=0,
            http_client=httpx.Client(transport=httpx.MockTransport(reply))) as client:
    result = run(OpenAILLMClient(client, "offline"))
show(result)
assert result["reason"] == "completed" and result["answer"] == run()["answer"]
assert [b["input"] for b in sent] == [e["input"] for e in result["trace"]]
assert [len(b["input"]) for b in sent] == [1, 5, 9]
assert json.loads(sent[1]["input"][3]["output"])["data"]["target_date"] == DAY
assert json.loads(sent[2]["input"][5]["arguments"])["date"] == DAY
print("结论：SDK 请求确实携带目标日，切换前后结构化答案一致。")
