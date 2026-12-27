"""看到完整的句子，能确认整条响应已经完成吗？"""
from common.lab import offline, prompt
from common.llm_client import classify

previews = []
for case in ("ok", "cut"):
    preview, final = "", None
    with offline(case) as sdk:
        with sdk.responses.create(model="demo", input=prompt(), stream=True) as stream:
            for event in stream:
                if event.type == "response.output_text.delta":
                    preview += event.delta
                elif event.type == "response.completed":
                    final = classify(event.response)
                print(case, event.type, "预览", preview)
    # 本实验模拟提前 EOF。真实网络抛出的异常也需要单独处理。
    print("最终判定", final.status if final else "缺少完成事件")
    previews.append(preview)
    if case == "ok":
        assert final is not None and final.status == "ok" and final.text == preview
    else:
        assert final is None
assert previews[0] == previews[1] != ""
print("通过 · 预览相同，只有收到整体完成事件的样本得到确认。")
