---
owner: "dc-learn-teacher"
task_id: "R006"
research_version: 1
created_at: "2026-12-30T23:01:52+08:00"
updated_at: "2026-12-30T23:01:52+08:00"
---
## S001 本课只读样本
2026-12-30，S02 下 CH05/code 顶层七个 py 文件。weather.py 15–37 与 40–56，01_window.py 6–11。原 weather.py 内容 SHA-256 为 e7d4eef1452caa3c53374559c1bddb0bcc2d241d82da33a70ad522842e5cf399。原文件没有 maps 故障。
## S002 Python 3.12 AST
2026-12-30 核对 https://docs.python.org/3.12/library/ast.html#ast.AST.lineno 的节点属性。起止行一基、末行包含、末位置可能缺失。不能保证动态调用关系。
## S003 本地复算
2026-12-30，macOS 课程 Python 3.12.4。Path.read_bytes、ast.parse、ast.walk、splitlines(keepends=True)、hashlib.sha256 与 traceback。仅向本课已知 estimate 注入模拟输入，未执行改写的文件或运行模型。变体 weather.py 内容 SHA-256 为 46bf86f208c3b43c11ce65c491dea5adc59652c3b0b58bcc78dde6f02713ba60。
