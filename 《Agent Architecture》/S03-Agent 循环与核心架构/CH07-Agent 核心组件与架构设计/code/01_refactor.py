"""7.1 以 CH06 原控制器为基线，冻结日期、调用与输入后对照。"""
from datetime import timedelta
import json
from common.demo import MockLLMClient, START, QUESTION, CITIES, WeatherState, show
from common.core import Agent
from common.weather import build_mock_tools
from common import ROOT
import sys
sys.path.append(str(next(ROOT.glob("S03-*/CH06-*/code/common"))))
import loop

# 旧控制器的天气签名只有坐标，保留同一教学日期与相同动作。
def baseline(items):
    reply = MockLLMClient().generate(items, [])
    if reply.kind == "text":
        return reply.output, dict(kind="text", text=json.dumps(reply.answer))
    return reply.output, dict(kind="tool_calls", tool_calls=reply.calls)

# 旧定位结果没有目标日期，在模型端仅补回旧控制器已约定的常量。
def legacy(items):
    converted = []
    for x in items:
        if x.get("type") == "function_call_output":
            r = json.loads(x["output"])
            if r["ok"] and "latitude" in r["data"]:
                r["data"]["target_date"] = loop.DAY
                x = dict(x, output=json.dumps(r))
        converted.append(x)
    out, parsed = baseline(converted)
    for c in parsed.get("tool_calls", []):
        if c["name"] == "get_weather":
            p = json.loads(c["arguments"])
            c["arguments"] = json.dumps({k: p[k] for k in ("latitude", "longitude")})
    return out, parsed

old = loop.run(QUESTION, CITIES, legacy)
new = Agent(MockLLMClient(), build_mock_tools(),
            state_factory=lambda c: WeatherState(c, START - timedelta(days=1))
            ).run(QUESTION, CITIES)
show(new)
def path(r):
    return [(len(e["input"]), [(a["call_id"], json.loads(a["output"])["ok"])
                               for a in e.get("results", [])]) for e in r["trace"]]
print("CH06 与 CH07", path(old), path(new))
assert path(old) == path(new)
assert old["reason"] == new["reason"] == "completed"
assert old["highs"] == new["state"].highs and json.loads(old["text"]) == new["answer"]
print("结论：同日、同动作下，调用配对、成功状态和答案保持一致。")
