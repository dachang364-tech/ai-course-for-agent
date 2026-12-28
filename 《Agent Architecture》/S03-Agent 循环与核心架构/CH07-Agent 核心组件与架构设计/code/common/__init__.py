"""核对课程解释器，再将 CH05 的工具系统加入模块查找路径。"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
if sys.prefix == sys.base_prefix or Path(sys.prefix).resolve() != (ROOT / "code/.venv").resolve():
    raise SystemExit("请使用课程虚拟环境 code/.venv 中的 Python 运行。")
sys.path.insert(0, str(ROOT / "S02-Function Calling 与工具执行/CH05-工具注册、执行与结果回传/code/common"))
