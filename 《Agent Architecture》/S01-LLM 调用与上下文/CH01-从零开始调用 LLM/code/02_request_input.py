"""气温变了，发出去的 input 一定会变吗？"""
import json
from common.lab import offline, prompt, QUESTION

for mode in ("完整输入", "遗漏气温"):
    sent = []
    with offline(sent=sent) as client:
        for cd, bj in [(12, 8), (7, 13)]:
            value = prompt(cd, bj) if mode == "完整输入" else QUESTION
            r = client.responses.create(model="demo", input=value, max_output_tokens=128)
            assert sent[-1]["input"] == value
            print(mode, json.dumps(sent[-1], ensure_ascii=False), "→", r.output_text)
    # 同一问题，两次完整输入应不同，遗漏气温时请求完全相同。
    assert (sent[0] == sent[1]) == (mode == "遗漏气温")
print("通过 · 只有把气温传入 input，请求才随气温变化。")
