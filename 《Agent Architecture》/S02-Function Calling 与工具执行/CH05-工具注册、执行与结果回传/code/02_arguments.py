"""5.2 哪一层能拦下这份参数？"""
from common.system import registry, parse_args
import json

entry = registry["get_forecast"]
cases = [
    ("{", "bad_json"), ('["成都", 2]', "schema"), ('{"city":"成都"}', "schema"),
    ('{"city":"成都","days":2,"unit":"C"}', "schema"),
    ('{"city":"成都","days":"2"}', "schema"), ('{"city":"成都","days":2.0}', "python_type"),
    ('{"city":"成都","days":-1}', "days_range"), ('{"city":"成都","days":3}', "days_range"),
    ('{"city":"  ","days":2}', "empty_city"), ('{"days":2,"city":"成都"}', None)
]
for raw, expected in cases:
    params, error = parse_args(entry, raw)
    print(raw, "→", params, error)
    assert error == expected
    if not error:
        assert entry["fn"](**params)["high_c"] == [18, 21]

# JSON Schema 通过不保证 Python 能直接拿它做切片。
sample = json.loads('{"city":"成都","days":2.0}')
assert entry["schema"].is_valid(sample)
try:
    [18, 21][:sample["days"]]
except TypeError as exc:
    print("直接切片", exc)
else:
    raise AssertionError("浮点数不应直接用于切片")
print("结论：语法、结构、Python 类型和业务范围分别检查。")
