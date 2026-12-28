"""6.3 原文中的五个函数，仅用于指定的三个输入。"""
import json


def get_forecast(city, days):
    """返回从今天开始连续若干天的最高温。"""

    table = {
        "成都": [18, 21],
        "北京": [13, 16]
    }

    return {
        "city": city,
        "high_c": table[city][:days]
    }


def execute(call):

    # 解析模型提供的 JSON 参数
    params = json.loads(call["arguments"])

    # 执行天气查询函数
    data = get_forecast(**params)

    # 构造工具执行结果
    return {
        "type": "function_call_output",
        "call_id": call["call_id"],
        "output": json.dumps(
            {
                "ok": True,
                "data": data
            },
            ensure_ascii=False
        )
    }


def run_loop(question, model, max_calls=5):

    # 1. 初始化上下文
    context = [
        {
            "role": "user",
            "content": question
        }
    ]

    # 2. 初始化执行记录与请求计数
    trace = []
    attempts = 0

    # 3. 检查是否还允许发起模型请求
    while attempts < max_calls:

        # 4. 在调用模型之前计次
        attempts += 1

        # 保存本轮开始时的上下文
        event = {
            "round": attempts,
            "input": context.copy()
        }

        trace.append(event)

        # 5. 调用模型
        output = model(context.copy())

        # 保存模型的完整输出
        event["output"] = output

        # 6. 提取所有工具调用请求
        calls = [
            item
            for item in output
            if item["type"] == "function_call"
        ]

        # 7. 没有工具请求时，交回文本
        if not calls:
            return "text", output[0]["text"], trace

        # 8. 执行本轮的所有工具请求
        results = [
            execute(call)
            for call in calls
        ]

        event["results"] = results

        # 9. 将模型输出与工具结果追加到上下文
        context.extend(output)
        context.extend(results)

    # 10. 请求次数达到上限
    return "limit", None, trace


def replay(context):

    # 获取用户原始问题
    question = context[0]["content"]

    # 普通问候，无须调用工具
    if question == "你好":
        return [
            {
                "type": "message",
                "text": "你好！"
            }
        ]

    # 从历史工具结果中提取已知温度
    temps = {}

    for item in context[1:]:

        if item["type"] == "function_call_output":

            data = json.loads(item["output"])["data"]

            city = data["city"]
            tomorrow_temp = data["high_c"][1]

            temps[city] = tomorrow_temp

    # 检查用户要求查询的城市
    for key, city in [
        ("call_A", "成都"),
        ("call_B", "北京")
    ]:

        # 用户提到了该城市，而且尚未获得天气
        if city in question and city not in temps:

            return [
                {
                    "type": "function_call",
                    "call_id": key,
                    "name": "get_forecast",
                    "arguments": json.dumps(
                        {
                            "city": city,
                            "days": 2
                        },
                        ensure_ascii=False
                    )
                }
            ]

    # 需要的天气数据已经齐全
    text = f"成都明天最高温 {temps['成都']}℃"

    if "北京" in question:

        difference = temps["成都"] - temps["北京"]

        text += (
            f"，北京 {temps['北京']}℃，"
            f"成都比北京高 {difference}℃"
        )

    return [
        {
            "type": "message",
            "text": text
        }
    ]


def check_feedback(trace):

    # 依次取出相邻的两轮记录
    for prev, curr in zip(trace, trace[1:]):

        expected = (
            prev["input"]
            + prev["output"]
            + prev["results"]
        )

        # 检查上一轮的反馈是否完整进入下一轮
        assert curr["input"] == expected, (
            f"第 {curr['round']} 轮上下文不完整"
        )
