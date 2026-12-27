"""没有生成文本，是否一定说明模型拒绝了？"""
from common.lab import offline, prompt
from common.llm_client import classify

for case, expected in [("ok", "ok"), ("refusal", "refused"), ("empty", "no_text")]:
    with offline(case) as sdk:
        r = sdk.responses.create(model="demo", input=prompt())
    result = classify(r)
    print(case, r.status, repr(r.output_text), "→", result.status, result.detail)
    assert r.status == "completed" and result.status == expected
    if case != "ok":
        assert r.output_text == ""

print("通过 · 同样是空文本，只有含拒绝块的样本判为 refused。")
