"""同一个 null 什么时候补问，什么时候回查？"""
import guard
from weather import decide, validator, weather, read_evidence

unknown = weather(["成都", "北京"], None)
known = weather(["成都", "北京"], "明天")
cases = [
    ("查成都和北京的天气", unknown, "ask"),
    ("查成都和北京明天的天气", unknown, "review"),
    ("查成都和北京明天的天气", weather(["成都", "上海"], "明天"), "review"),
    ("查成都和北京明天的天气", known, "ready"),
    ("帮我查一下明天的天气", weather([], "明天"), "ask"),
    ("帮我写一首关于成都的诗", known, "review"),
    ("帮我看看", {"cities": [], "date_text": None, "task": "unclear"}, "ask"),
    ("查杭州明天、南京后天的天气", weather(["杭州", "南京"], "明天"), "split"),
    ("那上海呢？", weather(["上海"], "明天"), "confirm")
]
for text, obj, expected in cases:
    # 候选全部满足结构要求，另从原话独立核对。
    validator.validate(obj)
    evidence = read_evidence(text)
    status, detail = decide(obj, evidence)
    print(text, "候选", obj, "依据", evidence, "→", status, detail)
    assert status == expected
print("通过 · 原话中有日期却漏提时回查，用户确实没说时才补问。")
