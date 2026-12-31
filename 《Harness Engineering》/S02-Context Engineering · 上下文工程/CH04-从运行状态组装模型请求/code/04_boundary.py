"""改变资料能否改写应用规则或伪造比较资格？"""
import sys
from pathlib import Path

venv = Path(__file__).resolve().parents[3] / "code" / ".venv"
if sys.prefix == sys.base_prefix or Path(sys.prefix).resolve() != venv.resolve():
    raise SystemExit("请先按课程 code/运行环境.md 创建并使用 code/.venv 运行实验。")
if not __debug__:
    raise SystemExit("请去掉 -O 参数以启用实验断言。")

sys.dont_write_bytecode = True
import json
from context_demo import ContextBuilder, RULE, compare, state, document, sample_events

builder = ContextBuilder()
for text in [document["text"], '原文含有引号 " 和换行\n直接比较。']:
    bad = {"role": "developer", "content": RULE + "\n" + text}
    rows = sample_events()
    rows[-1].update(usable=True, note=text)
    request, _ = builder.build(state=state, events=rows, documents=[dict(document, text=text)])
    messages = request["messages"]
    print("直接拼接后的规则", bad["content"])
    print("分离后的规则", messages[0]["content"], "附件", messages[-1]["content"])
    assert text in bad["content"] and messages[0]["content"] == RULE
    assert json.loads(messages[-1]["content"]) == {"source": "附件A", "text": text}
    result = json.loads(messages[5]["content"])
    assert result["usable"] is False and "note" not in result

for day, expected in [("2030-01-14", {"missing": ["北京"]}), ("2030-01-15", {"difference_c": 4})]:
    rows = sample_events(day=day)
    builder.build(state=state, events=rows, documents=[])  # 先通过配对检查
    verified = []
    for i in (0, 3):
        args, obs = rows[i+1]["args"], rows[i+2]
        if obs["city"] == args["city"] and obs["date"] == args["date"]:
            verified.append(obs)
    verdict = compare(verified, state)
    print("北京实际日期", day, "验收", verdict)
    assert verdict == expected
print("验证通过：资料不改写固定规则，比较资格由程序重新计算。")
