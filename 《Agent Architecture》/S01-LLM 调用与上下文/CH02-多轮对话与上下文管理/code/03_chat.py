"""正常问答如何进入下一轮？加 --chat 可以逐句输入。"""
import argparse
from lab import FIRST, FOLLOW, ANSWER, SECOND, LLMClient, offline, msg
from turns import chat

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--chat", action="store_true")
args = parser.parse_args()
sent, history = [], []
with offline(sent, None if args.chat else [ANSWER, SECOND]) as sdk:
    llm = LLMClient(sdk, "demo")
    demo = iter([FIRST, FOLLOW])
    while True:
        text = (input("用户（exit 退出）：") if args.chat else next(demo, "exit")).strip()
        if text == "exit":
            break
        if not text:
            continue
        # 记录本轮调用前的历史副本，与 HTTP 请求对照。
        before = history.copy()
        result = chat(llm, history, text)
        print("发送", sent[-1]["input"], "\n固定回复", result.text, "\n写回", history)
        assert result.status == "ok"
        assert sent[-1]["input"] == before + [msg("user", text)]
        assert history == sent[-1]["input"] + [msg("assistant", result.text)]
if not args.chat:
    assert [len(x["input"]) for x in sent] == [1, 3] and len(history) == 4
print("通过 · 已核对", len(sent), "轮问答，历史条数", len(history))
