"""交换计时与授权，核对进入、返回顺序及模拟耗时。"""
import sys
from pathlib import Path

venv = Path(__file__).resolve().parents[3] / "code" / ".venv"
if sys.prefix == sys.base_prefix or Path(sys.prefix).resolve() != venv.resolve():
    raise SystemExit("请先按课程 code/运行环境.md 创建并使用 code/.venv 运行实验。")
if not __debug__:
    raise SystemExit("请去掉 -O 参数以启用实验断言。")

import asyncio


def compose(layers, tool):
    def bind(layer, inner):
        async def run():
            return await layer(inner)
        return run

    current = tool
    for layer in reversed(layers):
        current = bind(layer, current)
        print("向外包裹", layer.__name__)
    return current


async def run(outer, delay):
    clock = 0
    measured = None
    trace = []

    async def timing(call_next):
        nonlocal measured
        start = clock
        trace.append("开始计时")
        result = await call_next()
        measured = clock - start
        trace.append("结束计时")
        return result

    async def authorize(call_next):
        nonlocal clock
        trace.append("查权限")
        clock += delay
        result = await call_next()
        trace.append("记授权结果")
        clock += 5
        return result

    async def weather():
        nonlocal clock
        trace.append("查北京")
        clock += 100  # 模拟时钟，不实际休眠
        return 8

    query = compose([timing, authorize] if outer else [authorize, timing], weather)
    assert not trace  # 组装没有执行组件
    temperature = await query()
    print(" → ".join(trace), "总计", clock, "ms，计时层", measured, "ms")
    assert temperature == 8 and clock == delay + 105
    assert measured == (clock if outer else 100)
    assert trace == (["开始计时", "查权限", "查北京", "记授权结果", "结束计时"]
                     if outer else ["查权限", "开始计时", "查北京", "结束计时", "记授权结果"])


for delay in (20, 800):
    for outer in (True, False):
        asyncio.run(run(outer, delay))
print("验证通过：内层计时读数保持 100 ms，外层读数包含授权开销。")
