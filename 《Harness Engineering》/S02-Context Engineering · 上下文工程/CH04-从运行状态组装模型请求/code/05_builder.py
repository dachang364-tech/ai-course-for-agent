"""如何从请求逐条回查来源并验证任务隔离？"""
import sys
from pathlib import Path

venv = Path(__file__).resolve().parents[3] / "code" / ".venv"
if sys.prefix == sys.base_prefix or Path(sys.prefix).resolve() != venv.resolve():
    raise SystemExit("请先按课程 code/运行环境.md 创建并使用 code/.venv 运行实验。")
if not __debug__:
    raise SystemExit("请去掉 -O 参数以启用实验断言。")

sys.dont_write_bytecode = True
import json
from context_demo import state, document, ContextBuilder, sample_events

builder = ContextBuilder()


def build(snapshot, rows, docs):
    request, origins = builder.build(state=snapshot, events=rows, documents=docs)
    messages = request["messages"]
    assert len(messages) == len(origins)
    assert [o["index"] for o in origins] == list(range(len(messages)))
    assert all(o["source"] and o["until"] and o["reason"] for o in origins)
    assert set(request) == {"model", "messages"}
    print("消息数", len(messages), "来源", [o["source"] for o in origins])
    return messages, origins


docs = [document]
rows = sample_events()
base, origins = build(state, rows, docs)
print(json.dumps({"model": "gpt-4.1-mini", "messages": base}, ensure_ascii=False, indent=2))
print("本地来源表", json.dumps(origins, ensure_ascii=False, indent=2))
assert len(base) == 7 and "R2/a2/seq=6" in origins[5]["source"]
assert json.loads(base[5]["content"])["usable"] is False
assert "仅作历史" in origins[5]["reason"]
correct, updated = build(state, sample_events(day="2030-01-15"), docs)
assert len(correct) == 7 and json.loads(correct[5]["content"])["usable"] is True
assert updated[5]["reason"] == "可用观察"
assert build(state, sample_events("R1", "2030-01-15") + rows, docs) == (base, origins)
assert build(state, rows, [dict(document, round=2)]) == (base[:6], origins[:6])

# 故意保留旧候选记录，只更换任务快照。
new = dict(state, task_id="task_002", run_id="R3", current_round=0, cutoff=0,
           target_date="2030-01-16", question="比较2030年1月16日成都和北京的最高温。")
fresh, refs = build(new, rows, docs)
assert fresh == [base[0], {"role": "user", "content": new["question"]}]
assert [r["source"] for r in refs] == ["policy/v1", "task_002/question"]

broken = sample_events()
broken[5]["action_id"] = "a1"
for snapshot, candidate, reason in [
        (state, broken, "调用配对失败"),
        (dict(state, pending_action="a2"), rows, "仍在等待工具"),
        (dict(state, current_round=3), rows, "已无可用轮次"),
        (state, rows[:-1], "事件缺号或重复"),
        (dict(state, cutoff=5), rows[:-1], "事件缺失或顺序错误")]:
    try:
        build(snapshot, candidate, docs)
    except ValueError as exc:
        print("阻止请求", exc)
        assert str(exc) == reason
    else:
        raise AssertionError(reason)
# 模拟下游原地修改，原始事件必须仍保留 c2。
base[4]["tool_calls"][0]["id"] = "debug"
assert rows[3]["call"]["id"] == "c2"
print("验证通过：请求与来源逐项对应，跨运行、过期和旧任务数据均已排除。")
