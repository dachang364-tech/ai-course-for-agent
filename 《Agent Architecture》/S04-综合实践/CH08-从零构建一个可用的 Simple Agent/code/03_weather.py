"""8.3 检查真实 HTTP 接口依赖；显式 --live 才访问服务。"""
import simple_agent
import sys
from datetime import datetime, timezone
import httpx
from simple_agent.mock import fixture, START, call, CITIES
from simple_agent.weather import build_http_tools
from simple_agent.state import WeatherState

live = sys.argv[1:] == ["--live"]
requests = []
with (httpx.Client() if live else fixture(requests=requests)) as client:
    tools = build_http_tools(client)
    state = WeatherState(CITIES, datetime.now(timezone.utc) if live else START)
    wrong = tools.execute(call("x","get_weather",latitude=30.67,longitude=104.06,
                               timezone="Asia/Shanghai",date="2026-12-30"), state)
    assert wrong["error"] == "need_location" and not tools.invocations
    for i, city in enumerate(CITIES):
        loc = call("loc"+str(i),"get_location",city=city)
        result = tools.execute(loc,state)
        print(result)
        assert result["ok"], result
        state.record(loc,result)
        params = state.locations[city]
        bad = tools.execute(call("bad"+str(i),"get_weather",**params,date="2000-01-01"),state)
        assert bad["error"] == "wrong_date"
        query = call("w"+str(i),"get_weather",**params,date=state.target_dates[city])
        result = tools.execute(query,state)
        print(result)
        assert result["ok"] and result["data"]["unit"] == "C"
        state.record(query,result)
    assert len(tools.invocations) == 4
    if not live:
        assert state.highs == {"成都":21,"北京":16}
        assert len(requests) == 4 and all(requests[i]["start_date"]=="2026-12-30" for i in (1,3))
    print("数据来源", "Open-Meteo" if live else "固定响应", state.highs)
print("结论：坐标和日期未经确认时不会请求天气服务。")
