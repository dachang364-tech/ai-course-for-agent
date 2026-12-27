"""输入、输出分别计价时，费用如何随用量变化？"""
from math import isclose
from common.lab import offline, prompt

with offline() as client:
    u = client.responses.create(model="demo", input=prompt()).usage

print("输入、输出、总量", u.input_tokens, u.output_tokens, u.total_tokens)
assert u.input_tokens + u.output_tokens == u.total_tokens

# 假设每百万输入、输出分别为 2、8 美元。后两组是改变用量后的推演。
for i, o, expected in [(u.input_tokens, u.output_tokens, 0.00048),
                       (90, 60, 0.00066), (120, 60, 0.00072)]:
    cost = (i * 2 + o * 8) / 1_000_000
    print(f"输入 {i}，输出 {o}，合计 {i + o} → {cost:.5f} 美元")
    assert isclose(cost, expected)
print("通过 · 总量相同，输出占比不同，费用也可能不同。")
