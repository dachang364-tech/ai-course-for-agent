"""同一行落入多个定义，或者没有定义，如何定位？"""
from sample import snapshot
from reader import CodeIndexer

index = CodeIndexer(snapshot())
assert len(index.paths) == 7 and len(index.symbols) == 8 and not index.errors
print("文件", index.paths)
print("报错位置", index.find(path="weather.py", line=42))
assert [(s.name, s.start, s.end) for s in index.find(path="weather.py")] == [
    ("fixture", 15, 37), ("estimate", 40, 56)]
assert index.find(path="weather.py", line=42) == index.find(name="estimate")
hits = index.find(path="budget.py", line=65)
print("嵌套定义", hits)
assert [s.name for s in hits] == ["BudgetAllocator", "allocate", "check"]
assert hits[1].kind == "method"
assert "01_window.py" in index.paths and not index.find(path="01_window.py", line=9)
# 重名与语法错误各自保留，不让后一个覆盖前一个。
test = CodeIndexer({"a.py": b"def f(): pass", "b.py": b"async def f(): pass", "c.py": b"def ("})
assert len(test.find("f")) == 2 and list(test.errors) == ["c.py"]
print("重名定义、无定义脚本与解析失败均可区分。")
