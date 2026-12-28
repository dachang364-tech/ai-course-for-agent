"""8.5 使用真实 SDK + 模拟传输验证三个模型接口及反馈配对。"""
import simple_agent
import json
import httpx
from openai import OpenAI
from simple_agent.agent import SimpleAgent
from simple_agent.model import OpenAILLMClient
from simple_agent.mock import MockLLM, fixture, START, QUESTION, CITIES
from simple_agent.task import Task
from simple_agent.weather import build_http_tools

sent=[]
fake=MockLLM()
def respond(request):
    body=json.loads(request.content)
    sent.append(body)
    if "text" in body:
        assert body["text"]["format"]["strict"] is True
        reply=fake.extract_intent(body["input"][0]["content"])
    elif body.get("tools"):
        assert [x["name"] for x in body["tools"]]==["get_location","get_weather"]
        reply=fake.generate(body["input"],body["tools"],Task("weather_query",CITIES,"明天"))
    else:
        reply=fake.chat(body["input"][0]["content"])
    return httpx.Response(200,json=dict(id=f"resp_{len(sent)}",object="response",
                            status="completed",output=reply.output))

with OpenAI(api_key="offline",base_url="https://offline.invalid/v1",max_retries=0,
            http_client=httpx.Client(transport=httpx.MockTransport(respond))) as sdk:
    with fixture() as wx:
        agent=SimpleAgent(OpenAILLMClient(sdk,"offline"),build_http_tools(wx),clock=lambda:START)
        r=agent.run(QUESTION,lambda _:True)
        assert r["reason"]=="completed" and r["answer"]["delta"]==5
        assert [len(x["input"]) for x in sent]==[1,1,5,9]
        assert [x["input"] for x in sent]==[e["input"] for e in r["trace"]]
        assert json.loads(sent[2]["input"][3]["output"])["data"]["target_date"]=="2026-12-30"
        assert json.loads(sent[3]["input"][5]["arguments"])["date"]=="2026-12-30"
        chat=agent.run("Transformer 是什么？",lambda _:True)
        assert chat["reason"]=="completed" and chat["tool_executions"]==0
        assert "tools" not in sent[-1] and "text" not in sent[-1]
print("实际 SDK 传输输入项", [len(x["input"]) for x in sent])
print("结论：三种模型请求契约不同，天气调用的完整反馈进入下一轮。")
