"""怎样用最少的代码发起一次调用并读到回答？"""
from common.lab import offline

# 服务端由本地样本替代。下面的 create 仍使用真实的 SDK 接口。
question = "成都12℃，北京8℃。哪座城市更暖？相差几度？"
with offline() as client:
    response = client.responses.create(model="demo", input=question, max_output_tokens=128)

print("输入", question)
print("回答", response.output_text)
assert response.output_text == "成都更暖，高4℃。"
print("通过 · 成功读取预设回答。")
