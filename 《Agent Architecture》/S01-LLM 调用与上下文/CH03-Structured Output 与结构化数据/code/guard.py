"""先核对解释器，再从 CH01 导入已有的结果分类。"""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
if sys.prefix == sys.base_prefix or Path(sys.prefix).resolve() != (ROOT / "code/.venv").resolve():
    raise SystemExit("请使用课程虚拟环境 code/.venv 中的 Python 运行。")
sys.path.insert(0, str(ROOT / "S01-LLM 调用与上下文/CH01-从零开始调用 LLM/code"))
