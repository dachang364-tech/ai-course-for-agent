"""只改未查的北京气温，原循环能发现答案变错吗？"""
from harness import replay


def run(replies, weather):
    # 保存程序实际查询到的气温
    observations = {}

    for kind, value in replies:
        if kind == "query":
            # 模拟执行天气工具
            observations[value] = weather[value]

        elif kind == "answer":
            # 模型提交回答，程序直接结束任务
            return "已完成", value, observations


replies = [("query", "成都"), ("answer", 6)]
for beijing in (12, 15):
    weather = {"成都": 18, "北京": beijing}
    result = run(replies, weather)
    print("正确温差", 18 - beijing, "原循环", result)
    assert result == ("已完成", 6, {"成都": 18})
    # 同一输入再交给加入验收的循环。
    checked, _ = replay(replies, 2, weather)
    assert checked["answer"] is None and checked["detail"] == "请先查询北京"
print("验证通过，原循环两次都放行，新循环两次都发现缺北京。")
