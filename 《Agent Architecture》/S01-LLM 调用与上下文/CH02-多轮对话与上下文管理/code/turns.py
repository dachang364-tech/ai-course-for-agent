"""讲义 2.3.5、2.6.3、2.7.2 的实现。"""

def chat(llm, history, text):

    # 1. 将用户输入转换为消息
    user_message = {
        "role": "user",
        "content": text
    }

    # 2. 组装本轮请求
    messages = history + [user_message]

    # 3. 调用大模型
    result = llm.ask(messages)

    # 4. 调用成功后，保存本轮问答
    if result.status == "ok":

        assistant_message = {
            "role": "assistant",
            "content": result.text
        }

        history.extend([
            user_message,
            assistant_message
        ])

    # 5. 返回调用结果
    return result


def select_history(history, costs, budget):
    if budget < 0:
        raise ValueError("固定输入和输出预留已超出窗口")
    if len(history) != 2 * len(costs):
        raise ValueError("每轮问答需要一个对应的开销")
    if any(cost < 0 for cost in costs):
        raise ValueError("开销不能为负")

    start = len(costs)
    while start > 0:
        cost = costs[start - 1]
        if cost > budget:
            break
        budget -= cost
        start -= 1

    return history[2 * start:]


def send_turn(llm, sessions, sid, text, costs, budget):
    history = sessions.setdefault(sid, [])
    selected = select_history(history, costs, budget)
    user = {"role": "user", "content": text}
    messages = selected + [user]

    print("会话", sid, "读取", history, "选择", selected)
    print("准备发送", messages)
    result = llm.ask(messages)

    if result.status == "ok":
        answer = {"role": "assistant", "content": result.text}
        history.extend([user, answer])

    print("结果", result.status, "写回后", history)
    return result
