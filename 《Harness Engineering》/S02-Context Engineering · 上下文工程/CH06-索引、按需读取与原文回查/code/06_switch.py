"""只改开关，能否消除 maps 缺键？仅重放相关表达式，不运行被索引的代码。"""
import ast
from sample import snapshot
from reader import Snapshot, CodeIndexer
from replay import search_code

view = Snapshot("S1", snapshot())
lines = {p: b.splitlines(True) for p, b in view.files.items()}
index = CodeIndexer(view.files)
symbol, = index.find(path="weather.py", line=42)
assert symbol.name == "estimate"
hits = search_code(lines, "tools", symbol.path)
assert hits == [("weather.py", n) for n in (27, 29, 43)]
path, number = search_code(lines, "extra_tool", "entry_scripts")[0]
refs = [view.cite(symbol.path, 40, 43), view.cite(symbol.path, 27, 29),
        view.cite(path, number - 3, number + 2)]
price, config, entry = [view.resolve(r) for r in refs]
# 固定快照中的三项事实，变化时要求重新调查。
assert b'{"weather": 120, "calendar": 100}' in price
assert b'if extra_tool:' in config and b'name="maps"' in config
loop = ast.parse(entry).body[0]
cases = ast.literal_eval(loop.iter)
assert [case[1] for case in cases[:3]] == [False, False, True]
assert b'fixture(extra_tool=more)' in entry
for enabled in (cases[2][1], False):
    names = ["weather"]
    if enabled:
        names.append("maps")
    try:
        fixed = 30 + sum({"weather": 120, "calendar": 100}[n] for n in names)
    except KeyError as exc:
        assert enabled and exc.args == ("maps",)
        print(names, "缺少计价项", exc)
    else:
        assert not enabled and fixed == 150
        print(names, "固定开销", fixed)
print("关闭开关后不再访问 maps，未验证原入口的其他断言。")

# 综合迁移：不复用旧行号，分别从新定义、写入点和入口调用点恢复三个引用。
updated = dict(view.files)
updated["weather.py"] = b"# note\n" + updated["weather.py"]
key = b"(1000, True, (670, 80))"
assert updated[path].count(key) == 1
updated[path] = updated[path].replace(key, b"(1000, False, (670, 80))")
today = Snapshot("S4", updated)
for ref in refs:
    try:
        today.resolve(ref)
    except ValueError as exc:
        assert str(exc) == "STALE"
    else:
        raise AssertionError("跨版本复用了旧引用")
lines = {p: b.splitlines(True) for p, b in today.files.items()}
target, = CodeIndexer(today.files).find("estimate", "weather.py")
write, = search_code(lines, 'req["tools"] =', "weather.py")
entry_hit, = search_code(lines, "extra_tool", "entry_scripts")
fresh = [today.cite(target.path, target.start, target.start + 3),
         today.cite(write[0], write[1], write[1] + 2),
         today.cite(entry_hit[0], entry_hit[1] - 3, entry_hit[1] + 2)]
for a, b in zip(refs, fresh):
    print(b.path, b.start, b.end, "原文相同", view.resolve(a) == today.resolve(b))
assert [view.resolve(a) == today.resolve(b) for a, b in zip(refs, fresh)] == [True, True, False]
today_cases = ast.literal_eval(ast.parse(today.resolve(fresh[2])).body[0].iter)
assert today_cases[2] == (1000, False, (670, 80))
assert today_cases[0][:2] == today_cases[2][:2] and today_cases[0][2] != today_cases[2][2]
print("S4 第三组关闭了开关，但原有预期值未同步改变。")
