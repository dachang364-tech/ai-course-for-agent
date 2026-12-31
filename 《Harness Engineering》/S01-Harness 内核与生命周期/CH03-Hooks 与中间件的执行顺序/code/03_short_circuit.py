"""拒绝时计时层收到了什么，控制器新增了什么？"""
import sys
from pathlib import Path

venv = Path(__file__).resolve().parents[3] / "code" / ".venv"
if sys.prefix == sys.base_prefix or Path(sys.prefix).resolve() != venv.resolve():
    raise SystemExit("请先按课程 code/运行环境.md 创建并使用 code/.venv 运行实验。")
if not __debug__:
    raise SystemExit("请去掉 -O 参数以启用实验断言。")

import asyncio
from dataclasses import dataclass


@dataclass(frozen=True)
class Success:
    action_id: str
    temperature: int


@dataclass(frozen=True)
class Denied:
    action_id: str
    reason: str


async def run(mode):
    evidence = {"成都": 12}
    calls, notifications, received = [], [], []

    async def weather():
        calls.append("a2")
        return Success("a2", 8)

    async def authorize(call_next):
        if mode == "返回拒绝":
            return Denied("a2", "city_not_allowed")
        if mode == "抛出拒绝":
            raise PermissionError("city_not_allowed")
        return await call_next()

    async def timing(call_next):
        result = await call_next()
        received.append(type(result).__name__)  # 普通后置处理
        return result

    try:
        outcome = await timing(lambda: authorize(weather))
    except PermissionError:
        notifications.append("权限异常")
    else:
        if not isinstance(outcome, (Success, Denied)):
            raise TypeError("结果类型错误")
        if outcome.action_id != "a2":
            raise ValueError("动作不匹配")
        if isinstance(outcome, Denied):
            notifications.append("拒绝")
        else:
            evidence["北京"] = outcome.temperature
            notifications.append("成功")
    print(mode, "计时层收到", received, "工具入场", calls, "通知", notifications, "证据", evidence)
    expected = {"放行": (["Success"], ["成功"]), "返回拒绝": (["Denied"], ["拒绝"]),
                "抛出拒绝": ([], ["权限异常"])}
    assert (received, notifications) == expected[mode]
    assert calls == (["a2"] if mode == "放行" else [])
    assert evidence == ({"成都": 12, "北京": 8} if mode == "放行" else {"成都": 12})


for mode in ("放行", "返回拒绝", "抛出拒绝"):
    asyncio.run(run(mode))
print("验证通过：只有放行写入北京证据，两种拒绝的外层行为不同。")
