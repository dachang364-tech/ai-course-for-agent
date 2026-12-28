"""换一组城市与日期，从原话到下一步决定还能走通吗？"""
import guard
import argparse
import json
from mock_api import offline
from weather import weather, handle

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--text", help="自定义用户原话（不带前文）")
parser.add_argument("--candidate", help="自定义模拟回复正文，和 --text 一起传入")
args = parser.parse_args()
if (args.text is None) != (args.candidate is None):
    parser.error("--text 与 --candidate 需要一起使用")


def run(text, candidate):
    sent = []
    with offline(sent, [("ok", candidate)]) as client:
        status, detail = handle(client, "demo", [], text)
    print("用户", text, "请求次数", len(sent), "结果", status, detail)
    assert len(sent) == (0 if status == "split" else 1)
    if sent:
        assert sent[0]["input"] == [{"role": "user", "content": text}]
        assert sent[0]["text"]["format"]["strict"] is True
    return status, detail


if args.text is not None:
    # 回复由你提供，程序只检查请求和数据，不生成真实天气。
    status, detail = run(args.text, args.candidate)
    if status == "ready":
        assert detail == json.loads(args.candidate)
    print("完成 · 已核对发送路径，业务判断仅适用于手册列出的句式。")
else:
    good = weather(["苏州", "杭州"], "后天")
    missing = weather(["苏州", "杭州"], None)
    other = dict(cities=[], date_text=None, task="other")
    cases = [
        ("帮我查询苏州和杭州后天的天气", good, ("ready", good)),
        ("帮我查询苏州和杭州的天气", missing, ("ask", "请补充查询日期。")),
        ("帮我查询苏州和杭州后天的天气", missing, ("review", ["date_text"])),
        ("查苏州明天、杭州后天的天气", None, ("split", [("苏州", "明天"), ("杭州", "后天")])),
        ("帮我写一首诗", other, ("other", "转到其他任务")),
        ("查重庆的天气", weather(["重庆"], None), ("confirm", "请确认当前需求，暂不交接。"))
    ]
    for text, candidate, expected in cases:
        actual = run(text, candidate)
        assert actual == expected
    print("通过 · 六组输入可区分就绪、补问、漏提、拆分、其他任务和未覆盖句式。")
