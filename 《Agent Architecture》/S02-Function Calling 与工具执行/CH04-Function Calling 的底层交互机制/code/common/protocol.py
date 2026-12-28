"""讲义中的工具定义、历史和单轮读取器。"""

location_tool = {
    "type": "function",
    "name": "get_location",
    "description": "按一个城市的名称查询经纬度和时区。每次只查一座城市。",
    "parameters": {
        "type": "object",
        "properties": {
            "city": {
                "type": "string",
                "description": "城市名称，例如成都"
            }
        },
        "required": ["city"],
        "additionalProperties": False
    },
    "strict": True
}


time_tool = {
    "type": "function",
    "name": "get_current_time",
    "description": "已知时区时，查询该时区的当前日期和时间。",
    "parameters": {
        "type": "object",
        "properties": {
            "timezone": {
                "type": "string",
                "description": "时区名称，例如 Asia/Shanghai"
            }
        },
        "required": ["timezone"],
        "additionalProperties": False
    },
    "strict": True
}

tools = [location_tool, time_tool]


messages = [
    {"role": "user", "content": "帮我查成都明天的天气。"},
    {"role": "assistant", "content": "还要比较其他城市吗？"},
    {"role": "user", "content": "北京也查一下。"}
]


def parse_response(response):

    # 第一步：检查模型响应是否完整
    if response.status != "completed":
        return {
            "kind": "not_completed",
            "status": response.status
        }

    tool_calls = []
    texts = []
    refusals = []

    # 第二步：遍历所有输出项
    for item in response.output:

        # 收集函数调用请求
        if item.type == "function_call":

            tool_calls.append({
                "name": item.name,
                "arguments": item.arguments,
                "call_id": item.call_id
            })

        # 收集文本和拒绝信息
        elif item.type == "message":

            for part in item.content:

                if part.type == "output_text":
                    texts.append(part.text)

                elif part.type == "refusal":
                    refusals.append(part.refusal)

    # 第三步：合并文本
    text = "".join(texts)

    # 第四步：存在拒绝时暂停工具处理
    if refusals:
        return {
            "kind": "refusal",
            "refusals": refusals
        }

    # 第五步：存在工具调用请求
    if tool_calls:
        return {
            "kind": "tool_calls",
            "text": text,
            "tool_calls": tool_calls
        }

    # 第六步：只有普通文本
    if text.strip():
        return {
            "kind": "text",
            "text": text
        }

    # 第七步：没有可处理的内容
    return {
        "kind": "empty"
    }


def read_once(client, model, messages, tools):
    payload = {
        "model": model,
        "input": messages,
        "tools": tools,
        "instructions": (
            "查天气时先请求每座目标城市的位置。"
            "没有城市且不能从对话确定时，先询问用户。"
            "已给出时区且只问当前时间时，直接请求该时区的时间。"
        ),
        "tool_choice": "auto",
        "parallel_tool_calls": True
    }
    response = client.responses.create(**payload)
    result = parse_response(response)
    return payload, response, result


forecast_tool = {
    "type": "function",
    "name": "get_forecast",
    "description": "按城市名查询从今天起连续若干天的预报。",
    "parameters": {
        "type": "object",
        "properties": {
            "city": {"type": "string", "description": "城市名称"},
            "days": {"type": "integer", "description": "含今天在内的天数"}
        },
        "required": ["city", "days"],
        "additionalProperties": False
    },
    "strict": True
}
practice_tools = [location_tool, forecast_tool]
