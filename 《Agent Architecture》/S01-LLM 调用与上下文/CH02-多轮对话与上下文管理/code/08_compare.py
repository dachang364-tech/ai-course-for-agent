"""A 和 B 最终各有四条历史，能证明追问都带上了日期吗？"""
import argparse
from lab import LLMClient, offline, msg
from turns import send_turn

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--budget", type=int, choices=[49, 50], default=50)
args = parser.parse_args()
sent, sessions = [], {}
days = {"A": "周二", "B": "周日"}
with offline(sent, ["请提供天气预报。"] * 4) as sdk:
    llm = LLMClient(sdk, "demo")
    for sid, day in days.items():
        send_turn(llm, sessions, sid, f"我{day}去杭州，应该穿什么？", [], 50)
    for sid in days:
        # 只有 A 的预算可变，B 是对照组。
        send_turn(llm, sessions, sid, "那南京呢？", [50], args.budget if sid == "A" else 50)
assert len(sent) == 4
for sid, body in zip(days, sent[2:]):
    expected = [msg("user", f"我{days[sid]}去杭州，应该穿什么？"),
                msg("assistant", "请提供天气预报。")]
    if sid == "A" and args.budget == 49:
        expected = []
    print(sid, "实际发送", body["input"])
    assert body["input"] == expected + [msg("user", "那南京呢？")]
    assert len(sessions[sid]) == 4
print("通过 · 两边历史均有四条，各次实际发送条数", [len(x["input"]) for x in sent])
