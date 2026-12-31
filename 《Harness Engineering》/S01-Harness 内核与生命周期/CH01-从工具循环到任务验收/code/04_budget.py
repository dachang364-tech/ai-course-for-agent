"""同一串响应，少一轮会怎样？"""
from harness import replay

replies = [("query", "成都"), ("answer", 6), ("query", "北京"), ("answer", 6)]
# 每次重新创建模拟模型，保证两次运行从同一条响应开始。
full, a = replay(replies, 4)
short, b = replay(replies, 3)
assert a[:3] == b and len(b) == 3
assert full["observations"] == short["observations"] == {"成都": 18, "北京": 12}
assert full["reason"] == "验收通过" and full["answer"] == 6
assert short["reason"] == "轮次耗尽" and short["answer"] is None
assert short["detail"] == "两城已查齐，等待提交温差"
print("验证通过，前三轮一致，只有第四轮出现了查齐后的提交。")
