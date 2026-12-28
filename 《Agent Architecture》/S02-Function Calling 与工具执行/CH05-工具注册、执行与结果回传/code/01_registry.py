"""5.1 模型可见的声明怎样对应本地函数？"""
from common.system import (register, registry, location_tool, get_location,
                           check_city, get_forecast)
import json

register(registry, location_tool, get_location, check_city)
definitions = [entry["definition"] for entry in registry.values()]
print("可发送的定义", json.dumps(definitions, ensure_ascii=False, indent=2))
fn = registry["get_location"]["fn"]
print("查得本地函数", fn.__name__, fn(city="北京"))
assert fn is get_location and registry["get_forecast"]["fn"] is get_forecast
assert [d["name"] for d in definitions] == ["get_forecast", "get_location"]
assert registry.get("delete") is None
try:
    register(registry, location_tool, get_forecast, check_city)
except ValueError as exc:
    print("阻止覆盖", exc)
else:
    raise AssertionError("重复注册应失败")
assert registry["get_location"]["fn"] is fn
print("结论：模型拿到声明，执行器按名称取原函数，重复注册不会覆盖。")
