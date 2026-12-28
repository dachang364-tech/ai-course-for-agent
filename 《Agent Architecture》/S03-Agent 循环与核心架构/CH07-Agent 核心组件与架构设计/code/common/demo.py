"""根据可见反馈生成下一步。脚本模型不代表线上模型的决策质量。"""
from datetime import datetime
import json
import httpx
from .model import Reply
from .core import Agent, WeatherState
from .weather import build_mock_tools

CITIES = ("成都", "北京")
QUESTION = "查询成都和北京明天的最高温度，并比较温差"
START = datetime.fromisoformat("2026-12-28T16:30:00+00:00")
DAY = "2026-12-30"


def fixed_state(cities):
    return WeatherState(cities, START)


def call(key, name, **args):
    return dict(type="function_call", name=name, call_id="call_" + key,
                arguments=json.dumps(args, ensure_ascii=False))


def text_reply(answer):
    content = [dict(type="output_text", text=json.dumps(answer, ensure_ascii=False),
                    annotations=[])]
    return Reply("text", [dict(type="message", status="completed", id="msg_end",
                               role="assistant", content=content)], answer=answer)


class MockLLMClient:
    def __init__(self, early=False):
        self.early = early

    def generate(self, items, tools):
        feedback = {x["call_id"]: json.loads(x["output"]) for x in items
                    if x.get("type") == "function_call_output"}
        if not feedback:
            calls = [call(k, "get_location", city=c) for k, c in zip("ab", CITIES)]
            return Reply("tool_calls", calls, calls)
        if any(not feedback.get("call_" + k, {}).get("ok") for k in "ab"):
            return Reply("need_location", [])
        locs = [feedback["call_" + k]["data"] for k in "ab"]

        def forecast(key, loc):
            return call(key, "get_weather", latitude=loc["latitude"],
                        longitude=loc["longitude"], timezone=loc["timezone"],
                        date=loc["target_date"])

        if "call_c" not in feedback:
            calls = [forecast(k, loc) for k, loc in zip("cd", locs)]
            return Reply("tool_calls", calls, calls)
        if (feedback.get("call_d", {}).get("error") == "missing_target_date"
                and "call_e" not in feedback and not self.early):
            calls = [forecast("e", locs[1])]
            return Reply("tool_calls", calls, calls)
        highs = {r["data"]["city"]: r["data"]["high"] for r in feedback.values()
                 if r["ok"] and "high" in r["data"]}
        if self.early:
            highs.setdefault("北京", 16)  # 故意猜一个看似正确的值
        if len(highs) != 2:
            return text_reply({"missing": True})
        return text_reply(dict(date=locs[0]["target_date"], unit="C", highs=highs,
                               delta=round(highs["成都"] - highs["北京"], 2)))


def fixture(miss=False, requests=None):
    # 记录真正到达模拟 HTTP 传输层的请求，便于检查有没有执行旧函数。
    failed = False

    def respond(request):
        nonlocal failed
        p = request.url.params
        if requests is not None:
            requests.append(dict(p))
        if request.url.path.endswith("/search"):
            city = p["name"]
            lat, lon = {"成都": (30.67, 104.06), "北京": (39.90, 116.41)}[city]
            return httpx.Response(200, json={"results": [dict(name=city, country_code="CN",
                admin1="四川" if city == "成都" else "北京市",
                feature_code="PPLA" if city == "成都" else "PPLC",
                latitude=lat, longitude=lon, timezone="Asia/Shanghai")]})
        beijing = float(p["latitude"]) == 39.90
        day = DAY
        if beijing and miss and not failed:
            failed = True
            day = "2026-12-29"
        return httpx.Response(200, json={"timezone": "Asia/Shanghai",
            "daily": {"time": [day], "temperature_2m_max": [16 if beijing else 21]},
            "daily_units": {"temperature_2m_max": "°C"}})
    return httpx.Client(transport=httpx.MockTransport(respond))


def run(model=None, tools=None, budget=5):
    return Agent(model or MockLLMClient(), tools or build_mock_tools(),
                 state_factory=fixed_state, max_calls=budget).run(QUESTION, CITIES)


def show(result):
    for e in result["trace"]:
        print("轮次", e["attempt"], "输入项", len(e["input"]), e["kind"])
        for a in e["actions"]:
            print(a["call"]["call_id"], a["call"]["arguments"], "→", a["result"])
    print("停止", result["reason"], "事实", result["state"].highs, "答案", result["answer"])
