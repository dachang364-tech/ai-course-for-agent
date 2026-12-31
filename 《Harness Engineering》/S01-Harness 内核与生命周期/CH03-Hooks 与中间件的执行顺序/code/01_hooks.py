"""通知回调返回 False 能阻止查询吗？"""
import sys
from pathlib import Path

venv = Path(__file__).resolve().parents[3] / "code" / ".venv"
if sys.prefix == sys.base_prefix or Path(sys.prefix).resolve() != venv.resolve():
    raise SystemExit("请先按课程 code/运行环境.md 创建并使用 code/.venv 运行实验。")
if not __debug__:
    raise SystemExit("请去掉 -O 参数以启用实验断言。")


def run(enforce):
    events = []

    def check():
        events.append("权限回调返回 False")
        return False

    def emit(callbacks):
        for callback in callbacks:
            callback()  # 故意忽略回调返回值

    def weather():
        events.append("工具入场")
        return 8

    events.append("模型回复提出 a2")
    if enforce:
        if not check():
            events.append("拒绝")
            return events
    else:
        emit([check])
    if weather() == 8:
        emit([lambda: events.append("成功通知")])
    return events


for enforce in (False, True):
    trace = run(enforce)
    print("入口判断" if enforce else "只通知", " → ".join(trace))
    assert trace[2:] == (["拒绝"] if enforce else ["工具入场", "成功通知"])
print("验证通过：只有调用方读取检查结果，False 才能影响这条路径。")
