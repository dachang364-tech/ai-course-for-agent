# CH01 实验手册

本章必须在 Python 虚拟环境中运行。复用[课程运行环境](../../../code/运行环境.md)，无额外依赖。首次安装和环境自检在课程根的 `code/` 中完成。以下命令在激活该环境后，从本章 `code/` 目录运行。

[返回课程代码导航](../../../code/README.md)

## 选择一个问题，直接运行对应脚本

所有编号脚本默认离线。安装依赖后可以任选一个运行，无须执行前面的实验。最后一行显示“通过”及本次验证的结论。若断言失败，先核对上方的输入和中间结果。

| 小节 | 要验证的问题 | 运行命令 |
|---|---|---|
| 1.2 | [怎样用最少的代码发起一次调用并读到回答？](01_first_call.py) | `python 01_first_call.py` |
| 1.2 | [气温变了，发出去的 input 一定会变吗？](02_request_input.py) | `python 02_request_input.py` |
| 1.2 | [降低温度后，最大候选概率如何变化？](03_temperature.py) | `python 03_temperature.py` |
| 1.3 | [SDK 的 output_text 是从原始 JSON 的哪里取出的？](04_response_text.py) | `python 04_response_text.py` |
| 1.3 | [输入、输出分别计价时，费用如何随用量变化？](05_token_cost.py) | `python 05_token_cost.py` |
| 1.4 | [没有生成文本，是否一定说明模型拒绝了？](06_refusal.py) | `python 06_refusal.py` |
| 1.4 | [已有文字时，怎样识别生成被截断？](07_incomplete.py) | `python 07_incomplete.py` |
| 1.4 | [生成失败、认证失败和超时分别应报告什么状态？](08_call_failure.py) | `python 08_call_failure.py` |
| 1.5 | [看到完整的句子，能确认整条响应已经完成吗？](09_stream_completion.py) | `python 09_stream_completion.py` |
| 1.6 | [同一客户端换题时，发出的输入和收到的结果是否对应？](10_client_reuse.py) | `python 10_client_reuse.py` |
| 1.6 | [接口返回 ok，能证明回答正确吗？](11_equal_temperature.py) | `python 11_equal_temperature.py` |
| 1.6 | [如何保留 ask 调用方式，切换离线与线上服务？](12_switch_service.py) | `python 12_switch_service.py` |

## 公共代码

- [common/lab.py](common/lab.py) 提供气温数据、提示词和模拟服务。SDK 实际构建 HTTP 请求，模拟服务按样本返回数据，没有调用远端模型。
- [common/llm_client.py](common/llm_client.py) 封装结果类型、响应判定和 LLMClient。实验 06–12 共用这些实现。

公共模块由脚本导入，无须单独执行。请保留目录结构。

## 验证自己写的客户端

在 code 下创建 `my_client.py`，保持讲义 1.6 的构造函数、`ask` 和结果字段。将实验 10 的 `from common.llm_client import LLMClient` 换成 `from my_client import LLMClient`，再运行 `python 10_client_reuse.py`。实验 07 和 08 也可以用同样方法验证截断和失败分支。

若提示“实际新增 0 次”，检查 `ask` 是否调用了传入的客户端。若两次发送的 `input` 相同，检查是否误用了固定问句。若显示“样本中没有这个问题”，检查输入是否与 `common/lab.py` 中的样本匹配。

实验 11 演示如何在不改动公共数据的条件下补充同温样本。两次请求都返回 `ok`，但只有第二次得到正确回答。

## 可选的真实调用

只有 `python 12_switch_service.py --live` 会尝试访问线上模型，可能计费。先按[课程运行环境](../../../code/运行环境.md)第 4 节设置凭据与模型名，确保账号和模型支持 Responses API 与指定输出上限。线上输出和用量可能不同。直接运行 `python 12_switch_service.py` 仍使用离线样本。
