"""如何防止同名动作、未来事件和过期附件混入当前输入？"""
import sys
from pathlib import Path

venv = Path(__file__).resolve().parents[3] / "code" / ".venv"
if sys.prefix == sys.base_prefix or Path(sys.prefix).resolve() != venv.resolve():
    raise SystemExit("请先按课程 code/运行环境.md 创建并使用 code/.venv 运行实验。")
if not __debug__:
    raise SystemExit("请去掉 -O 参数以启用实验断言。")

sys.dont_write_bytecode = True
from context_demo import state, document, sample_events, select_events, active

rows = sample_events()
# 同一任务 R1 的 a2 与 R2 的 a2 重名，再混入 R2 的未来事件。
mixed = rows + [sample_events("R1", "2030-01-15")[-1],
                {"task_id": "task_001", "run_id": "R2", "seq": 7, "event": "candidate"}]
picked = select_events(state, mixed[::-1])
print("候选数", len(mixed), "保留", [(e["run_id"], e["seq"]) for e in picked])
assert picked == rows and picked[-1]["date"] == "2030-01-14"

for change, expected in [({}, True), ({"run_id": "R1"}, False),
                         ({"task_id": "task_002"}, False), ({"current_round": 3}, False)]:
    # 这里只检查筛选谓词，不发起第四轮请求。
    result = active(document, dict(state, **change))
    print("变更", change, "附件入选", result)
    assert result == expected

try:
    select_events(state, rows[:4] + [rows[-1], rows[-1]])
except ValueError as exc:
    print("第 5 条丢失、第 6 条重复", exc)
    assert str(exc) == "事件缺号或重复"
else:
    raise AssertionError("数量相同不能掩盖缺号")
print("验证通过：当前运行只保留截止位置以内的六条记录。")
