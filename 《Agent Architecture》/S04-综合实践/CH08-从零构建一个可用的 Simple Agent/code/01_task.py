"""8.1 结构正确与任务可执行是两项判断。"""
from simple_agent.task import prepare_task

for candidate, want in [
    (dict(task="other",cities=[],date_text=None), "ready"),
    (dict(task="weather_query",cities=["成都"],date_text="明天"), "ready"),
    (dict(task="weather_query",cities=[],date_text="明天"), "clarify"),
    (dict(task="weather_query",cities="成都",date_text="明天"), "invalid_intent"),
    (dict(task="weather_query",cities=["成都","成都"],date_text="明天"), "clarify"),
    (dict(task="weather_query",cities=["成都"],date_text="明年"), "clarify"),
]:
    task, status = prepare_task(candidate)
    print(candidate, "→", status, task)
    assert status == want
print("结论：结构错误、缺信息与可执行任务有不同出口。")
