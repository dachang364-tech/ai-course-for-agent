"""同一段原文插行后如何重新引用？"""
from sample import snapshot
from reader import Snapshot, CodeIndexer
from dataclasses import replace

old = Snapshot("S1", snapshot())
path = "weather.py"
ref = old.cite(path, 40, 43)
entry = old.cite("01_window.py", 6, 11)
print("原引用", ref)
changed = dict(old.files)
changed[path] = b"# note\n" + changed[path]
new = Snapshot("S2", changed)
for view, saved, reason in [
    (new, ref, "STALE"), (new, entry, "STALE"),
    (Snapshot("S1", changed), ref, "STALE"),
    (old, replace(ref, start=0), "RANGE"),
    (old, replace(ref, path="missing.py"), "UNKNOWN_PATH")
]:
    try:
        view.resolve(saved)
    except (ValueError, KeyError) as exc:
        assert exc.args[0] == reason
        print(saved.path, reason)
    else:
        raise AssertionError("接受了错误引用")
# 按函数重新定位；只在原语句逐字相同时确认本次迁移。
symbol, = CodeIndexer(new.files).find("estimate", path)
fresh = new.cite(path, symbol.start, symbol.start + 3)
assert (symbol.start, symbol.end) == (41, 57)
assert new.resolve(fresh) == old.resolve(ref)
assert new.resolve(new.cite(entry.path, 6, 11)) == old.resolve(entry)
print("重新定位并比对了原文", fresh)
