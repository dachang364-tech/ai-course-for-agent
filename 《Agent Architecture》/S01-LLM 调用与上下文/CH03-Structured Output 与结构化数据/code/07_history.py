"""城市更正和追问怎样沿用同一个会话中的日期？"""
import guard
import argparse
from mock_api import offline, QUESTION
from weather import handle, weather, weather_schema

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--case", choices=["correct", "stale", "follow", "lost"], default="correct")
case = parser.parse_args().case
first = weather(["成都", "北京"], "明天")
change = "北京不查了，改成南京。"
cases = {
    "correct": (change, weather(["成都", "南京"], "明天"), "ready"),
    "stale": (change, first, "review"),
    "follow": ("那上海呢？", weather(["上海"], "明天"), "ready"),
    "lost": ("那上海呢？", weather(["上海"], None), "review")
}
text, response, expected = cases[case]
sent = []
with offline(sent, [("ok", first), ("ok", response)]) as client:
    status, previous = handle(client, "demo", [], QUESTION)
    assert status == "ready"
    # 假设用户已确认首轮。只在 lost 样本中裁掉历史并模拟漏提日期。
    history = [{"role": "user", "content": QUESTION},
               {"role": "assistant", "content": "已记录成都和北京，日期是明天。"}]
    selected = [] if case == "lost" else history
    state, value = handle(client, "demo", selected, text, previous)
print("首轮", previous, "实际输入", sent[1]["input"], "模拟候选", response, "→", state, value)
assert [len(body["input"]) for body in sent] == [1, 1 if case == "lost" else 3]
assert sent[1]["text"]["format"]["schema"] == weather_schema
assert previous == first and state == expected
assert value == {"lost": ["date_text"], "stale": ["cities"]}.get(case, response)
print("通过 · 已核对发送历史、候选值和原会话状态。")
