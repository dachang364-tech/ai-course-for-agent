"""6.2 从哪里取得下一次查询所需的坐标？"""
import json
from common.loop import run
from common.mock import simulation, tool, answer, show, verify_inputs

location = tool("L", "get_location", city="北京")


def use_location(items):
    # 直接从 SDK 发出的第二次请求取数，避免提前写死坐标。
    assert items[-2]["call_id"] == items[-1]["call_id"] == "call_L"
    data = json.loads(items[-1]["output"])["data"]
    print("第二次输入中的定位结果", data)
    return [tool("W", "get_weather", latitude=data["latitude"], longitude=data["longitude"])]


with simulation([location], use_location, answer((16,), ("北京",))) as (model, sent):
    result = run("先定位北京再查明天最高温", ("北京",), model)
    verify_inputs(result["trace"], sent)
    show(result)
    assert result["trace"][0]["known"] == {"北京": (39.90, 116.41)}
    assert not result["trace"][0]["highs"]
    assert json.loads(sent[2][-2]["arguments"]) == {"latitude": 39.9, "longitude": 116.41}
    assert result["reason"] == "completed" and result["executions"] == 2

# 删除定位步骤，即使猜中坐标也缺乏本例要求的来源。
with simulation([tool("W", "get_weather", latitude=39.9, longitude=116.41)]) as (model, sent):
    result = run("先定位北京再查明天最高温", ("北京",), model, max_calls=1)
    show(result)
    assert result["trace"][0]["actions"][0][2]["error"] == "need_location"
    assert result["executions"] == 0
print("结论：取得坐标是进展，取得目标日气温后才有回答依据。")
