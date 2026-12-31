"""从上章读取固定样本，不导入或执行样本文件。"""
from pathlib import Path
import sys

root = Path(__file__).resolve().parents[3]
if sys.prefix == sys.base_prefix or Path(sys.prefix).resolve() != (root / "code/.venv").resolve():
    raise SystemExit("请使用《Harness Engineering》课程虚拟环境 code/.venv")
if not __debug__:
    raise SystemExit("请关闭 Python 的 -O 选项以启用断言")


def capture(folder):
    return {p.name: p.read_bytes() for p in sorted(folder.glob("*.py"))
            if not p.is_symlink() and p.is_file()}


def snapshot():
    folder = Path(__file__).resolve().parents[2] / "CH05-Token 预算与信息优先级/code"
    files = capture(folder)
    # 只替换内存副本中的登记名称，计价表仍用 calendar。
    path = "weather.py"
    old = b'name="calendar"'
    if path not in files or files[path].count(old) != 1:
        raise ValueError("请核对 CH05 的 weather.py 样本版本")
    files[path] = files[path].replace(old, b'name="maps"')
    return files
