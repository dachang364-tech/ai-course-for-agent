"""8.4/8.5 对照缺日、提前作答、重复、超时与预算。"""
from simple_agent.agent import SimpleAgent
from simple_agent.mock import MockLLM, fixture, START, QUESTION
from simple_agent.weather import build_http_tools

for fault,missing,permanent,cap,reason,model_n,tool_n in [
    ("normal",True,False,5,"completed",5,5),
    ("guess",True,False,5,"missing_data",4,4),
    ("normal",True,False,4,"limit",4,5),
    ("normal",True,True,5,"missing_data",5,5),
    ("early",False,False,5,"missing_data",4,3),
    ("duplicate",False,False,5,"no_progress",5,4),
    ("intent_timeout",False,False,5,"retry_exhausted",2,0),
    ("weather_timeout",False,False,5,"retry_exhausted",3,0),
    ("invalid_intent",False,False,5,"invalid_intent",1,0),
    ("need_location",False,False,5,"missing_data",3,0),
    ("wrong_answer",False,False,5,"wrong_answer",4,4),
]:
    with fixture(missing,permanent) as client:
        r = SimpleAgent(MockLLM(fault),build_http_tools(client), max_calls=cap,
                        clock=lambda:START).run(QUESTION,lambda _:True)
    print(fault,reason,r["reason"],r["model_attempts"],r["tool_executions"],
          r["state"].highs if r["state"] else {})
    assert (r["reason"],r["model_attempts"],r["tool_executions"]) == (reason,model_n,tool_n)
    for event in r["trace"]:
        print("  请求", event["attempt"], event["stage"], event.get("kind"),
              "无进展批次", event.get("stalls"))
        for action in event["actions"]:
            print("   ", action["call"]["call_id"], action["call"]["arguments"],
                  "→", action["result"])
        if "facts" in event:
            print("    本轮温度事实", event["facts"][2])
    if fault == "duplicate":
        assert [e.get("stalls") for e in r["trace"][-2:]] == [1, 2]
        assert all(e["actions"][0]["result"]["error"] == "duplicate" for e in r["trace"][-2:])
    if reason!="completed":
        assert r["answer"] is None
    if reason=="limit":
        assert r["state"].highs=={"成都":21,"北京":16}
print("结论：保留部分事实，失败与拦截按实际执行记录分别计数。")
