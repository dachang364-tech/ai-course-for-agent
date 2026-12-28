"""收到同一句追问，怎样从第一处差异定位故障？"""
from lab import LLMClient, msg, offline
from turns import select_history

# 用不同日期标记来源，避免把两个长度相同的列表误认为相同历史。
a = [msg("user", "周二去杭州穿什么？"), msg("assistant", "请提供天气预报。")]
b = [msg("user", "周日去杭州穿什么？"), msg("assistant", "请提供天气预报。")]
q = msg("user", "那南京呢？")
sent = []
with offline(sent) as sdk:
    llm = LLMClient(sdk, "demo")
    for fault in ["读取", "选择", "发送", "保存", "正常"]:
        saved = [] if fault == "保存" else a.copy()
        read = b.copy() if fault == "读取" else saved.copy()
        chosen = select_history(read, [50] if read else [], 49 if fault == "选择" else 50)
        llm.ask([q] if fault == "发送" else chosen + [q])
        actual = sent[-1]["input"]
        # 以完整重传 A 为期望，比较每一个阶段的记录。
        stages = {"保存": saved, "读取": read, "选择": chosen, "发送": actual}
        first = next((k for k, v in stages.items()
                      if v != (a + [q] if k == "发送" else a)), "正常")
        print(stages, "首次差异", first)
        assert first == fault
print("通过 · 选择阶段的差异来自预算。没有服务端引用时，才直接按这组记录判断。")
