"""语法解析成功能证明 cities 是列表吗？"""
import guard
import json

sample = {"cities": ["成都", "北京"], "date_text": None, "confirmed": False}
wire = json.dumps(sample, ensure_ascii=False)
print("序列化", wire, "读取后", json.loads(wire))
assert json.loads(wire) == sample
valid = '{"cities":["成都","北京"]}'
outcomes = []
for text in [valid, "```json\n" + valid + "\n```", '{"cities":["成都","北京",]}', '{"cities":"成都、北京"}']:
    try:
        data = json.loads(text)
    except json.JSONDecodeError as error:
        print("解析错误", error.lineno, error.colno, error.msg)
        outcomes.append("error")
        continue
    # 同样能遍历，实际获得的元素却不同。
    print("解析成功", type(data["cities"]).__name__, list(data["cities"]))
    outcomes.append(type(data["cities"]).__name__)
assert outcomes == ["list", "error", "error", "str"]
print("通过 · 两份可解析的 JSON 产生了不同的 Python 类型。")
