"""四种退出路径分别会执行哪些普通后置语句和清理？"""
import sys
from pathlib import Path

venv = Path(__file__).resolve().parents[3] / "code" / ".venv"
if sys.prefix == sys.base_prefix or Path(sys.prefix).resolve() != venv.resolve():
    raise SystemExit("请先按课程 code/运行环境.md 创建并使用 code/.venv 运行实验。")
if not __debug__:
    raise SystemExit("请去掉 -O 参数以启用实验断言。")

import asyncio


async def run(mode):
    trace = []
    entered, response_ready = asyncio.Event(), asyncio.Event()
    occupied = set()

    async def weather():
        occupied.add("a2")
        try:
            trace.append("工具入")
            if mode == "取消":
                entered.set()
                await response_ready.wait()
            return int("未知" if mode == "异常" else "8")
        finally:
            occupied.remove("a2")
            trace.append("工具清")

    async def authorize(call_next):
        trace.append("授权入")
        try:
            if mode == "拒绝":
                return "denied"
            result = await call_next()
            trace.append("授权收到")
            return result
        finally:
            trace.append("授权清")

    async def timing(call_next):
        trace.append("计时入")
        try:
            result = await call_next()
            trace.append("计时收到")
            return result
        finally:
            trace.append("计时清")

    task = asyncio.create_task(timing(lambda: authorize(weather)))
    if mode == "取消":
        await entered.wait()  # 确认工具已占用名额，再取消
        assert occupied == {"a2"}
        task.cancel()
    try:
        outcome = await task
    except (ValueError, asyncio.CancelledError) as error:
        outcome = type(error).__name__
    print(mode, " → ".join(trace), "调用方收到", outcome, "剩余占用", len(occupied))
    head = ["计时入", "授权入"]
    interrupted = head + ["工具入", "工具清", "授权清", "计时清"]
    expected = {
        "成功": (head + ["工具入", "工具清", "授权收到", "授权清", "计时收到", "计时清"], 8),
        "拒绝": (head + ["授权清", "计时收到", "计时清"], "denied"),
        "异常": (interrupted, "ValueError"),
        "取消": (interrupted, "CancelledError"),
    }
    assert (trace, outcome) == expected[mode] and not occupied
    assert task.cancelled() == (mode == "取消")


for mode in ("成功", "拒绝", "异常", "取消"):
    asyncio.run(run(mode))
print("验证通过：异常和取消的清理顺序相同，退出类型不同。")
