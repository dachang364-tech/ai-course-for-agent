from core import excerpt

# 异常夹在初始化和清理输出中
raw = """启动任务
载入工具
构造请求
请求已就绪
Traceback (most recent call last):
  File "weather.py", line 42, in estimate
KeyError: 'maps'
清理临时目录
关闭日志
进程退出
"""
archive = {("v1", "run.log"): raw}
first, last, text = excerpt(raw)
result = {
    "role": "tool",
    "call_id": "log-1",
    "partial": True,
    "ref": ("v1", "run.log", first, last),
    "content": text,
}


version, path, lo, hi = result["ref"]
lines = archive[version, path].splitlines(keepends=True)
if not 1 <= lo <= hi <= len(lines):
    raise ValueError("引用越界")
assert "".join(lines[lo-1:hi]) == result["content"]

print("总成本", 30+70, "→", 30+20, result)
assert (lo, hi) == (5, 7) and len(lines) == 10
assert 30+70 > 80 >= 30+20
print("按版本回查一致，完整日志仍有十行")
