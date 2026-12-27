"""SDK 的 output_text 是从原始 JSON 的哪里取出的？"""
import json
from common.lab import offline, prompt

with offline() as client:
    raw = client.responses.with_raw_response.create(model="demo", input=prompt())
    print(raw.status_code, raw.text)
    r = raw.parse()

# 样本只有一条消息和一个文本块。先手动读取，再和 SDK 对照。
body = json.loads(raw.text)
block = body["output"][0]["content"][0]
print(r.id, r.status, block["text"], r.output_text)
assert "output_text" not in body
assert block["type"] == "output_text"
assert block["text"] == r.output_text == "成都更暖，高4℃。"
print("通过 · SDK 从消息内容中提取了回答。")
