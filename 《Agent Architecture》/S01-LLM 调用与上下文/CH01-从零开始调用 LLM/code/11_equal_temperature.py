"""接口返回 ok，能证明回答正确吗？"""
from common.lab import ANSWERS, offline, prompt
from common.llm_client import LLMClient

question = prompt(9, 9)
expected = "两地气温相同。"

# 保持请求不变，仅为第二次调用补一条样本，不修改其他实验的数据。
for samples, should_match in [(ANSWERS, False), ({**ANSWERS, question: expected}, True)]:
    with offline(answers=samples) as sdk:
        result = LLMClient(sdk, "demo").ask(question)
    print(question, "→", result.status, result.text)
    assert result.status == "ok"
    assert (result.text == expected) == should_match

print("通过 · 两次都收到完整文字，只有第二次答对。")
