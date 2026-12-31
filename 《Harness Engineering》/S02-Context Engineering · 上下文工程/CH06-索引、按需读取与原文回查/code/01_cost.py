"""选中的原文与索引端读取的数据量相同吗？"""
from sample import snapshot
from reader import read_file

files = snapshot()
spans = [("weather.py", 40, 43), ("weather.py", 27, 29), ("01_window.py", 6, 11)]
sizes = [len(read_file(files, *s)) for s in spans]
totals = sum(map(len, files.values())), len(files["weather.py"]), sum(sizes)
print("全目录、单文件、三段原文字节数", totals, "片段明细", sizes)
assert len(files) == 7 and totals == (11632, 2790, 836)
assert sizes == [241, 191, 404]
print("建立快照仍读七份文件，836 只计三段原文。")
