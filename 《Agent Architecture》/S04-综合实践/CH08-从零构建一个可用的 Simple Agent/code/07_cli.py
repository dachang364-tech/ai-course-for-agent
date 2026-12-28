"""8.6 从项目的普通命令行入口验收。"""
import simple_agent
import subprocess
import sys

for question, cap, expected_exit, fragments in [
    ("成都和北京明天最高温",5,0,["高5℃","模型尝试 4 次，工具执行 4 次"]),
    ("成都明天最高温",5,0,["成都最高温度为21℃","工具执行 2 次"]),
    ("明天天气",5,1,["clarify","工具执行 0 次"]),
    ("成都和北京明天最高温",3,1,["limit","已确认","工具执行 4 次"]),
    ("Transformer 是什么？",5,0,["Transformer","工具执行 0 次"]),
]:
    result = subprocess.run([sys.executable,"-B","-m","simple_agent.main",question,
                             "--yes","--max-calls",str(cap)],capture_output=True,text=True)
    print(question, result.returncode,result.stdout)
    assert result.returncode == expected_exit
    assert all(x in result.stdout for x in fragments)
print("结论：无需先运行实验，项目入口可以独立启动和受控退出。")
