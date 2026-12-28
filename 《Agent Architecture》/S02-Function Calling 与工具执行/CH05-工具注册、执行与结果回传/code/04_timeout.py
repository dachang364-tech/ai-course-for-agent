"""5.3 选做：改变等待上限，协程会完成还是被取消？"""
from common.system import failure
import asyncio


async def query():
    try:
        await asyncio.sleep(0.1)
        return {"ok": True, "data": "查询完成"}
    finally:
        print("查询协程清理资源")


async def main():
    for limit in (0.02, 0.5):
        print("模拟等待 100 ms，上限", limit * 1000, "ms")
        try:
            result = await asyncio.wait_for(query(), timeout=limit)
        except TimeoutError:
            result = failure("timeout")
        print(result)
        assert result["ok"] == (limit == 0.5)


asyncio.run(main())
print("结论：wait_for 负责限制等待，except 负责处理异常。")
