"""移除可选日志后，模型和工具是否仍然执行相同的授权判断？"""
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
class Request:
    id: str
    kind: str
    target: str
    token: str = "TEST_ONLY_42"


@dataclass(frozen=True)
class Denied:
    action_id: str


@dataclass(frozen=True)
class Result:
    action_id: str
    value: str | int


def build_entry(request, allowed_for, execute, optional):
    async def guarded():
        if not allowed_for(request):
            return Denied(request.id)
        result = await execute(request)
        # 审计层看到成功之前，先核对适配器返回的对象和标识。
        if not isinstance(result, Result):
            raise TypeError("结果类型错误")
        if result.action_id != request.id:
            raise ValueError("动作不匹配")
        return result

    # 这里只有一个可选层，空配置也保留固定入口。
    if optional is None:
        return guarded

    async def wrapped():
        return await optional(guarded)
    return wrapped


async def run(kind, mode, logging):
    request = (Request("m1", "model", "受限模型") if kind == "model"
               else Request("a2", "tool", "北京"))
    allowed_targets = set() if mode == "denied" else {request.target}
    calls, hooks, evidence, replies, logs = [], [], {}, [], []
    entered = asyncio.Event()

    def allowed_for(req):
        return req.target in allowed_targets

    async def execute(req):
        calls.append(req.id)
        if mode == "error":
            raise ValueError(req.token)  # 故意让异常含有测试标记
        if mode == "cancelled":
            entered.set()
            await asyncio.Event().wait()
        return Result(req.id, "请查询北京天气" if req.kind == "model" else 8)

    async def audit(call_next):
        status = "error"
        try:
            result = await call_next()
            status = "denied" if isinstance(result, Denied) else "success"
            return result
        except asyncio.CancelledError:
            status = "cancelled"
            raise
        finally:
            # 只记录可信标识、组件与状态，不写原始请求和异常消息。
            logs.append({"action_id": request.id, "kind": request.kind, "status": status})

    def on_success(action_id):
        hooks.append(action_id)

    invoke = build_entry(request, allowed_for, execute, audit if logging else None)
    task = asyncio.create_task(invoke())
    if mode == "cancelled":
        await entered.wait()
        task.cancel()
    try:
        outcome = await task
    except ValueError:
        status = "error"
    except asyncio.CancelledError:
        status = "cancelled"
    else:
        if not isinstance(outcome, (Denied, Result)):
            raise TypeError("结果类型错误")
        if outcome.action_id != request.id:
            raise ValueError("动作不匹配")
        if isinstance(outcome, Denied):
            status = "denied"
        else:
            if kind == "model":
                replies.append(outcome.value)
            else:
                evidence[request.target] = outcome.value
            on_success(request.id)
            status = "success"

    counts = (len(calls), len(hooks), len(replies) + len(evidence))
    print(kind, "日志开" if logging else "日志关", status, counts, logs)
    assert status == mode
    assert counts == {"success": (1, 1, 1), "denied": (0, 0, 0),
                      "error": (1, 0, 0), "cancelled": (1, 0, 0)}[mode]
    assert replies == (["请查询北京天气"] if kind == "model" and mode == "success" else [])
    assert evidence == ({"北京": 8} if kind == "tool" and mode == "success" else {})
    assert logs == ([{"action_id": request.id, "kind": kind, "status": mode}] if logging else [])
    assert request.token not in repr(logs)


for kind in ("model", "tool"):
    for mode in ("success", "denied", "error", "cancelled"):
        for logging in (True, False):
            asyncio.run(run(kind, mode, logging))
print("验证通过：16 组路径符合预期，日志开关不改变授权，测试标记未进入记录。")
