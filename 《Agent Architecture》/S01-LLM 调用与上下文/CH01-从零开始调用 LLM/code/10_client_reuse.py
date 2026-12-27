"""同一客户端换题时，发出的输入和收到的结果是否对应？"""
from common.lab import offline, prompt
from common.llm_client import LLMClient

sent = []
with offline(sent=sent) as sdk:
    llm = LLMClient(sdk, "demo")
    for question, expected in [(prompt(), "成都更暖，高4℃。"),
                               (prompt(7, 13), "北京更暖，高6℃。")]:
        before = len(sent)
        result = llm.ask(question)
        # 先核对是否真的发出了一条新请求，避免误读上一轮或访问空列表。
        assert len(sent) == before + 1, f"应新增一次请求，实际新增 {len(sent) - before} 次"
        print(sent[-1]["input"], "→", result.status, result.text)
        assert sent[-1]["input"] == question
        assert result.status == "ok" and result.text == expected
        assert result.usage["total_tokens"] == 150
assert len(sent) == 2
print("通过 · 两次调用都发送了当轮输入，并取回了对应答案和用量。")
