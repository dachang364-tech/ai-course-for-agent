"""4.3 关闭多调用时，哪些策略恰好要求一次？"""
from common.protocol import tools
from common.replay import replay

forced = {"type": "function", "name": "get_location"}
# 按协议列出上下限，None 表示此策略未指定上限。
limits = [("none", 0, 0), ("auto", 0, None), ("required", 1, None), (forced, 1, 1)]
for choice, low, high in limits:
    for parallel in [True, False]:
        with replay([]) as (client, body):
            client.responses.create(model="mock", input="分别查询成都和北京的经纬度。",
                                    tools=tools, tool_choice=choice, parallel_tool_calls=parallel)
            assert body["tool_choice"] == choice and body["parallel_tool_calls"] == parallel
        # 预置空响应仅用于截取请求，数量由契约推算。
        cap = high if parallel else (1 if high is None else min(1, high))
        allowed = [n for n in range(3) if n >= low and (cap is None or n <= cap)]
        print(choice, "允许多次", parallel, "在 0、1、2 中可选", allowed)
        assert (allowed == [1]) == (choice == forced or (choice == "required" and not parallel))
        assert (2 in allowed) == (parallel and choice in ("auto", "required"))
print("结论：指定函数或 required 配合禁多时恰好一次。仅验证传参和推导。")
