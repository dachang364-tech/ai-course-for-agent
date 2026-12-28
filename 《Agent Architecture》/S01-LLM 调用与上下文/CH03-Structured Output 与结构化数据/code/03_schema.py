"""同一份 Schema 能挡住哪些错误？"""
import guard
from jsonschema import Draft202012Validator, SchemaError
from weather import weather, weather_schema, validator

try:
    Draft202012Validator.check_schema({"type": "str"})
except SchemaError:
    print("定义错误 · str 应改为 string")
else:
    raise AssertionError("应当拒绝无效 Schema")

# 只有 properties 时字段可以缺失。required 才会改变这个结果。
partial = {"type": "object", "properties": weather_schema["properties"]}
assert Draft202012Validator(partial).is_valid({})
assert not validator.is_valid({})
base = weather(["成都", "北京"], "明天")
cases = [
    (base, None),
    ({k: v for k, v in base.items() if k != "date_text"}, "required"),
    (dict(base, date_text=None), None),
    (dict(base, date_text=""), None),
    (dict(base, date_text=3), "anyOf"),
    (dict(base, cities="成都"), "type"),
    (dict(base, cities=["成都", 42]), "type"),
    (dict(base, cities=[]), None),
    (dict(base, task="query"), "enum"),
    (dict(base, temp=25), "additionalProperties"),
    (dict(base, cities=["成都", "上海"]), None)
]
for i, (obj, expected) in enumerate(cases, 1):
    errors = list(validator.iter_errors(obj))
    print(f"{i:02}", obj, [(e.json_path, e.validator, e.message) for e in errors] or "结构通过")
    assert [e.validator for e in errors] == ([expected] if expected else [])
    if i == 7:
        assert errors[0].json_path == "$.cities[1]"
print("通过 · 11 组样本中，缺键失败，null、空数组和错城均能通过。")
