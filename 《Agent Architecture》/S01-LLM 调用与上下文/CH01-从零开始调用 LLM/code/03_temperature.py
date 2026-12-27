"""降低温度后，最大候选概率如何变化？"""
import common  # 与其他实验共用虚拟环境检查

first = []
for t in (0.5, 1.0, 2.0):
    weights = [p ** (1 / t) for p in (0.7, 0.2, 0.1)]
    probs = [w / sum(weights) for w in weights]
    first.append(probs[0])
    print(t, "权重", [round(w, 5) for w in weights],
          "概率", [f"{p:.2%}" for p in probs])
    assert abs(sum(probs) - 1) < 1e-12
assert first[0] > first[1] > first[2]
print("通过 · 温度越低，本例第一项的概率越高。")
