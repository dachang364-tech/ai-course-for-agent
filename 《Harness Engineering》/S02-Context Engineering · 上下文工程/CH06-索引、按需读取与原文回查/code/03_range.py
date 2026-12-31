"""第 42 行是否包含迭代对象？"""
from sample import snapshot
from reader import merge_ranges, read_file
import re

files = snapshot()
frame = 'File "weather.py", line 42, in estimate'
path, n, name = re.fullmatch(r'File "([^"]+)", line (\d+), in (\w+)', frame).groups()
n = int(n)
one = read_file(files, path, n, n)
block = read_file(files, path, 40, 43)
print(name, n, one.decode(), block.decode())
assert b'request["tools"]' not in one and b'request["tools"]' in block
assert len(one) == 78 and len(block) == 241
assert merge_ranges([(42, 43), (40, 42), (42, 42), (27, 29)]) == [(27, 29), (40, 43)]
for start, end in [(0, 1), (43, 42), (55, 57)]:
    try:
        read_file(files, path, start, end)
    except ValueError as error:
        assert str(error) == "RANGE"
    else:
        raise AssertionError((start, end))
print("边界已拒绝，重复行只保留一次。")
