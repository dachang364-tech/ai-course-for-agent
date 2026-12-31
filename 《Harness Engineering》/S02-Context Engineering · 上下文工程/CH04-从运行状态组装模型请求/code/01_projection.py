"""为什么相同温度无法证明可以比较？"""
import sys
from pathlib import Path

venv = Path(__file__).resolve().parents[3] / "code" / ".venv"
if sys.prefix == sys.base_prefix or Path(sys.prefix).resolve() != venv.resolve():
    raise SystemExit("请先按课程 code/运行环境.md 创建并使用 code/.venv 运行实验。")
if not __debug__:
    raise SystemExit("请去掉 -O 参数以启用实验断言。")

sys.dont_write_bytecode = True
from context_demo import sample_events, state, history
import json


def project(day):
    events = sample_events(day=day)
    simple = {r["city"]: r["high_c"] for r in events if r["event"] == "tool_observed"}
    # 对照投影保留实际日期，不把请求日期填回结果。
    detail = [json.loads(m["content"]) for m in history(events, state["target_date"])
              if m["role"] == "tool"]
    eligible = [r["city"] for r in detail if r["usable"]]
    print("日期", day, "仅保留温度", simple, "北京观察", detail[-1], "合格城市", eligible)
    return simple, eligible


wrong = project("2030-01-14")
right = project("2030-01-15")
assert wrong[0] == right[0] == {"成都": 12, "北京": 8}
assert wrong[1] == ["成都"] and right[1] == ["成都", "北京"]
print("验证通过：只保留温度会丢掉决定比较资格的日期。")
