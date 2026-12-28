"""切换对话时，当前窗口会读回哪一轮？默认自动演示，加 --chat 自行输入。"""
import argparse
from lab import LLMClient, offline
from turns import send_turn

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--chat", action="store_true")
parser.add_argument("--budget", type=int, choices=[49, 50, 100], default=50)
args = parser.parse_args()
demo = iter(["A 我周二去杭州，应该穿什么？", "B 我周日去杭州，应该穿什么？",
             "A 那南京呢？", "B 那南京呢？"])
sessions, sent = {}, []
with offline(sent) as sdk:
    llm = LLMClient(sdk, "demo")
    while True:
        line = (input("会话名 问题（exit 退出）：") if args.chat else next(demo, "exit")).strip()
        if line == "exit":
            break
        fields = line.split(maxsplit=1)
        if len(fields) != 2:
            print("示例：A 那南京呢？")
            continue
        sid, text = fields
        old = sessions.get(sid, []).copy()
        # 教学假设每轮开销均为 50，不调用分词器。
        result = send_turn(llm, sessions, sid, text, [50] * (len(old) // 2), args.budget)
        print("实际发送", sent[-1]["input"], "固定回复", result.text)
        keep = min(len(old), 2 * (args.budget // 50))
        assert sent[-1]["input"][:-1] == old[len(old)-keep:]
        assert len(sessions[sid]) == len(old) + 2
if not args.chat:
    assert [len(sessions[sid]) for sid in "AB"] == [4, 4]
print("通过 · 已检查", len(sent), "次请求的会话与历史选择。")
