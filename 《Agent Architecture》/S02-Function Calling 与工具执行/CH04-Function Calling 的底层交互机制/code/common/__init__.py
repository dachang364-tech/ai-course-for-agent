"""所有实验在加载第三方库之前检查课程环境。"""
import sys
from pathlib import Path

root = Path(__file__).resolve().parents[4]
if sys.prefix == sys.base_prefix or Path(sys.prefix).resolve() != (root / "code/.venv").resolve():
    raise SystemExit("请使用课程虚拟环境 code/.venv 中的 Python 运行。")
