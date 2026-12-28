"""受控离线样例。固定模型从前轮反馈读取参数和温度。"""
from datetime import datetime
import json
import httpx
from .model import Reply
from .weather import build_http_tools

START = datetime.fromisoformat("2026-12-28T16:30:00+00:00")
DAY = "2026-12-30"
QUESTION = "帮我查询成都和北京明天的天气，比较最高温并给出穿衣建议"
CITIES = ("成都", "北京")


def call(key, name, **args):
    return dict(type="function_call", id="fc_" + key, call_id="call_" + key,
                name=name, arguments=json.dumps(args, ensure_ascii=False))


def output_text(value, kind="text"):
    text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
    return Reply(kind, [dict(type="message", id="msg_end", role="assistant",
                             status="completed", content=[dict(type="output_text",
                             text=text, annotations=[])])], answer=value)


def mock_intent(question):
    # 只支持固定课堂输入；复杂语义交给真实结构化模型。
    if "天气" not in question and "最高温" not in question:
        return dict(task="other", cities=[], date_text=None)
    if "不查" in question or "不要" in question or "不是" in question:
        return dict(task="unclear", cities=[], date_text=None)
    cities = sorted((c for c in CITIES if c in question), key=question.index)
    return dict(task="weather_query", cities=cities,
                date_text="明天" if "明天" in question else None)


class MockLLM:
    def __init__(self, fault="normal"):
        self.fault = fault

    def extract_intent(self, question):
        if self.fault == "intent_timeout":
            raise TimeoutError
        if self.fault == "invalid_intent":
            return output_text({"task":"weather_query","cities":"成都","date_text":"明天"}, "intent")
        return output_text(mock_intent(question), "intent")

    def chat(self, question):
        return output_text("离线示例：Transformer 是一种基于注意力机制的神经网络架构。"
                           if "Transformer" in question else "离线示例：普通问答分支已收到问题。")

    def generate(self, items, tools, task):
        if self.fault == "weather_timeout":
            raise TimeoutError
        feedback = {i["call_id"]: json.loads(i["output"]) for i in items
                    if i.get("type") == "function_call_output"}
        cities = task.cities
        if not feedback:
            if self.fault == "need_location":
                calls = [call("bad", "get_weather", latitude=30.67,
                              longitude=104.06, timezone="Asia/Shanghai", date=DAY)]
            else:
                calls = [call(f"loc{i}", "get_location", city=c)
                         for i, c in enumerate(cities)]
            return Reply("tool_calls", calls, calls)
        if self.fault == "need_location":
            return output_text({})
        locs = [feedback.get(f"call_loc{i}", {}) for i in range(len(cities))]
        if not all(r.get("ok") for r in locs):
            return output_text({})
        locs = [r["data"] for r in locs]

        def forecast(key, loc):
            return call(key, "get_weather", latitude=loc["latitude"],
                        longitude=loc["longitude"], timezone=loc["timezone"],
                        date=loc["target_date"])

        if "call_w0" not in feedback:
            if self.fault == "early" and len(cities) == 2:
                return Reply("tool_calls", [forecast("w0", locs[0])],
                             [forecast("w0", locs[0])])
            calls = [forecast(f"w{i}", loc) for i, loc in enumerate(locs)]
            return Reply("tool_calls", calls, calls)
        if self.fault == "duplicate":
            key = "dup" + str(len(feedback))
            calls = [forecast(key, locs[0])]
            return Reply("tool_calls", calls, calls)
        for i, loc in enumerate(locs):
            if (feedback.get(f"call_w{i}", {}).get("error")
                    in ("missing_target_date", "timeout")
                    and f"call_r{i}" not in feedback
                    and self.fault != "guess"):
                calls = [forecast(f"r{i}", loc)]
                return Reply("tool_calls", calls, calls)
        highs = {r["data"]["city"]: r["data"]["high"] for r in feedback.values()
                 if r["ok"] and "high" in r["data"]}
        if self.fault in ("early", "guess") and "北京" in cities:
            highs.setdefault("北京", 16)
        answer = dict(date=locs[0]["target_date"], unit="C", highs=highs)
        if len(cities) == 2 and all(c in highs for c in cities):
            answer["delta"] = round(highs[cities[0]] - highs[cities[1]], 2)
        if self.fault == "wrong_answer":
            answer["highs"] = {c: 99 for c in cities}
        return output_text(answer)


def fixture(missing=False, permanent=False, requests=None, temperatures=(21,16)):
    """模拟真实 HTTP 响应结构，且记录请求参数。"""
    failed = False
    def respond(request):
        nonlocal failed
        p = request.url.params
        if requests is not None:
            requests.append(dict(p))
        if request.url.path.endswith("/search"):
            city = p["name"]
            if city not in CITIES:
                return httpx.Response(200, json={"results": []})
            beijing = city == "北京"
            lat, lon = (39.90, 116.41) if beijing else (30.67, 104.06)
            return httpx.Response(200, json={"results": [dict(
                name=city, country_code="CN", admin1="北京市" if beijing else "四川",
                feature_code="PPLC" if beijing else "PPLA",
                latitude=lat, longitude=lon, timezone="Asia/Shanghai")]})
        beijing = float(p["latitude"]) == 39.90
        day = p["start_date"]
        if beijing and missing and (permanent or not failed):
            failed = True
            day = "2000-01-01"
        return httpx.Response(200, json={"timezone": "Asia/Shanghai",
            "daily": {"time": [day], "temperature_2m_max": [temperatures[int(beijing)]]},
            "daily_units": {"temperature_2m_max": "°C"}})
    return httpx.Client(transport=httpx.MockTransport(respond))
