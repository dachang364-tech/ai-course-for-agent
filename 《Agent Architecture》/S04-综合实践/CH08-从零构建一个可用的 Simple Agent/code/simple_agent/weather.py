"""工具注册、时区换日和外部响应校验。真实接口限定国内可核实地点，固定数据覆盖两城。"""
import math
from datetime import timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
import httpx
from .protocol import register, parse_args, location_tool, check_city, failure, get_location


class ToolError(Exception):
    pass


def get_current_time(started_at, zone):
    try:
        tz = ZoneInfo(zone)
    except ZoneInfoNotFoundError:
        # 部分 Windows 环境没有 IANA 数据。仅兜底本课现代中国两城。
        if zone != "Asia/Shanghai" or started_at.year < 2000:
            raise ToolError("unknown_timezone")
        tz = timezone(timedelta(hours=8))
    return started_at.astimezone(tz)


def finite(x):
    return type(x) in (int, float) and math.isfinite(x)


def extract_high(body, day):
    daily = body["daily"]
    days, values = daily["time"], daily["temperature_2m_max"]
    if not isinstance(days, list) or not isinstance(values, list) or len(days) != len(values):
        raise ToolError("bad_series")
    if day not in days:
        raise ToolError("missing_target_date")
    if days.count(day) != 1:
        raise ToolError("ambiguous_date")
    high = values[days.index(day)]
    if body["daily_units"]["temperature_2m_max"] != "°C":
        raise ToolError("wrong_unit")
    if not finite(high):
        raise ToolError("bad_temperature")
    return high


class HTTPWeather:
    def __init__(self, client):
        self.client = client

    def read(self, url, **params):
        response = self.client.get(url, params=params, timeout=8)
        response.raise_for_status()
        body = response.json()
        if not isinstance(body, dict) or body.get("error"):
            raise ToolError("bad_response")
        return body

    def locate(self, city):
        body = self.read("https://geocoding-api.open-meteo.com/v1/search",
                         name=city, language="zh", countryCode="CN", count=10)
        # 限定国内样例，排除名称不同的模糊匹配。
        matches = [x for x in body.get("results", [])
                   if x.get("country_code") == "CN" and x["name"].removesuffix("市") == city]
        # 样例任务明确指定四川省会成都、中国首都北京。其他任务不能照搬。
        targets = {"成都": ("四川", "PPLA"), "北京": ("北京", "PPLC")}
        if city in targets:
            region, feature = targets[city]
            matches = [x for x in matches
                       if x.get("admin1", "").removesuffix("省").removesuffix("市") == region
                       and x.get("feature_code") == feature]
        if not matches:
            raise ToolError("no_location")
        if len(matches) > 1:
            raise ToolError("ambiguous_city")
        return {k: matches[0][k] for k in ("latitude", "longitude", "timezone")}

    def weather(self, latitude, longitude, timezone, date):
        data = self.read("https://api.open-meteo.com/v1/forecast",
                         latitude=latitude, longitude=longitude, timezone=timezone,
                         start_date=date, end_date=date, temperature_unit="celsius",
                         daily="temperature_2m_max")
        if data["timezone"] != timezone:
            raise ToolError("wrong_timezone")
        return extract_high(data, date)


def schema():
    fields = {"latitude": "number", "longitude": "number",
              "timezone": "string", "date": "string"}
    return dict(type="function", name="get_weather", strict=True,
                description="按定位结果中的坐标、时区和目标日期查最高温。",
                parameters=dict(type="object", additionalProperties=False,
                                properties={k: {"type": v} for k, v in fields.items()},
                                required=list(fields)))


class ToolSystem:
    def __init__(self, locate, weather):
        self.registry = {}
        register(self.registry, location_tool, locate, check_city)
        register(self.registry, schema(), weather, lambda p: None)
        self.invocations = []

    def definitions(self):
        return [e["definition"] for e in self.registry.values()]

    def execute(self, call, state):
        name = call["name"]
        entry = self.registry.get(name)
        if not entry:
            return failure("unknown_tool")
        p, error = parse_args(entry, call["arguments"])
        if error:
            return failure(error)
        if name == "get_location":
            city = p["city"]
            if city not in state.cities:
                return failure("unexpected_city")
        else:
            matches = [c for c, loc in state.locations.items()
                       if all(p[k] == v for k, v in loc.items())]
            if len(matches) != 1:
                return failure("need_location")
            city = matches[0]
            if state.target_dates[city] != p["date"]:
                return failure("wrong_date")
        key = (name, city)
        if state.tool_attempts.get(key, 0) >= 2 and key not in state.seen:
            return failure("retry_exhausted")
        if key in state.seen:
            return failure("duplicate")
        try:
            state.tool_attempts[key] = state.tool_attempts.get(key, 0) + 1
            self.invocations.append((call["call_id"], name, city))
            value = entry["fn"](**p)
            if name == "get_location":
                lat, lon, zone = value["latitude"], value["longitude"], value["timezone"]
                if not (finite(lat) and finite(lon) and abs(lat) <= 90 and abs(lon) <= 180
                        and isinstance(zone, str) and zone):
                    return failure("bad_location")
                now = get_current_time(state.started_at, zone)
                day = (now.date() + timedelta(days=1)).isoformat()
                data = dict(city=city, latitude=lat, longitude=lon, timezone=zone,
                            target_date=day)
            else:
                if not finite(value):
                    return failure("bad_temperature")
                data = dict(city=city, date=p["date"], high=value, unit="C")
        except ToolError as exc:
            return failure(str(exc))
        except (TimeoutError, httpx.TimeoutException):
            return failure("timeout")
        except httpx.HTTPError:
            return failure("http_error")
        except (KeyError, TypeError, ValueError, AttributeError, OverflowError):
            return failure("bad_response")
        return {"ok": True, "data": data}


def build_mock_tools():
    def weather(latitude, longitude, timezone, date):
        return {(30.67, 104.06): 21, (39.90, 116.41): 16}[latitude, longitude]
    return ToolSystem(get_location, weather)


def build_http_tools(client):
    source = HTTPWeather(client)
    return ToolSystem(source.locate, source.weather)
