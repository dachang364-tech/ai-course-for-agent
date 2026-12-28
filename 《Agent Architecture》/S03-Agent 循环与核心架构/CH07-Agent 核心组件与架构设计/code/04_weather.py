"""7.4 从定位到目标日。默认模拟 HTTP，--live 单独访问 Open-Meteo。"""
import common
import sys
import httpx
from common.demo import fixed_state, CITIES, fixture, call, DAY
from common.core import WeatherState
from common.weather import build_http_tools, get_current_time

live = sys.argv[1:] == ["--live"]
state = WeatherState(CITIES) if live else fixed_state(CITIES)
requests = []
with (httpx.Client() if live else fixture(requests=requests)) as client:
    tools = build_http_tools(client)
    for i, city in enumerate(CITIES):
        loc = call(str(i), "get_location", city=city)
        r = tools.execute(loc, state)
        print(city, "定位", r)
        if not r["ok"]:
            raise SystemExit("未确认地点，停止查询")
        state.record(loc, r)
        day = state.target_dates[city]
        print("当地时间", get_current_time(state.started_at, state.locations[city]["timezone"]))
        weather = call(str(i+2), "get_weather", **state.locations[city], date=day)
        r = tools.execute(weather, state)
        print("天气", r)
        if not r["ok"]:
            raise SystemExit("未获得有效天气")
        state.record(weather, r)
        assert r["data"]["date"] == day and r["data"]["unit"] == "C"
    if not live:
        print("传输层收到", requests)
        assert len(requests) == 4 and state.highs == {"成都": 21, "北京": 16}
        assert [requests[i]["latitude"] for i in (1, 3)] == ["30.67", "39.9"]
        assert all(requests[i]["start_date"] == requests[i]["end_date"] == DAY for i in (1, 3))
print("数据来源", "Open-Meteo https://open-meteo.com/" if live else "固定教学数据")
print("结论：两次天气请求均获得当地目标日的摄氏最高温。")
