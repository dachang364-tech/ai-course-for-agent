"""超时或没有正文后，重试会重复保存用户问题吗？"""
from lab import FIRST, FOLLOW, ANSWER, SECOND, LLMClient, offline
from turns import chat

for failure, status in [(None, "timeout"), ("", "no_text")]:
    sent, history, rows = [], [], []
    with offline(sent, [ANSWER, failure, SECOND]) as sdk:
        llm = LLMClient(sdk, "demo")
        for text in [FIRST, FOLLOW, FOLLOW]:
            before = history.copy()
            result = chat(llm, history, text)
            rows.append((result.status, len(sent[-1]["input"]), len(history)))
            print(*rows[-1])
            if result.status != "ok":
                assert history == before
    assert rows == [("ok", 1, 2), (status, 3, 2), ("ok", 3, 4)]
    assert sent[1] == sent[2]
    assert len(history) == 4
print("通过 · 两类异常都保留上一轮，重试时仅带一次追问。")
