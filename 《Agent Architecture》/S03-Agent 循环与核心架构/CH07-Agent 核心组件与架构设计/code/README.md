# CH07 · 组件替换与两城天气实验

先按[课程运行环境](../../../code/运行环境.md)激活课程 `code/.venv` 并完成自检，再进入本章 `code` 目录。八个入口相互独立，默认只用本地数据，无须密钥或新增依赖。请保留断言，勿使用 `-O`。

## 先跑离线对照

| 小节 | 入口与命令 | 先预测，再核对 |
|---|---|---|
| 7.1 | [重构对照](01_refactor.py) · `python 01_refactor.py` | 固定在 CH06 的 12 月 29 日。适配旧参数后，比较两次执行的调用 ID、反馈、答案和停止原因 |
| 7.2 | [删一条记录](02_state.py) · `python 02_state.py` | 删除北京反馈触发配对错误。仅删除事实，第三轮仍有九项输入，完成检查失败 |
| 7.3 | [切换模型](03_model.py) · `python 03_model.py` | 真实 SDK 经本地模拟传输发出 1、5、9 项。检查第二次请求收到的目标日和第三次历史内的查询日期 |
| 7.4 | [追踪 HTTP 参数](04_weather.py) · `python 04_weather.py` | 按城市单独定位和查天气。观察 4 次 HTTP 请求及两地 30 日预报 |
| 7.4 | [数据校验](05_validate.py) · `python 05_validate.py` | 对比单日 0℃、缺日、重复日、错单位、空值等八组输入 |
| 7.5 | [组装与补查](06_paths.py) · `python 06_paths.py` | 北京首次缺日时，只改模型行为或次数上限。观察 completed、missing_data、completed、limit |
| 7.5 | [停止与隔离](07_limits.py) · `python 07_limits.py` | 对比两次超时、拒绝、未完成、重复 ID、无进展与同名地点。再连续执行两次独立任务 |
| 7.6 | [日期映射](08_mapping.py) · `python 08_mapping.py` | 先遮住 from_mapping，自行实现。正常差值 8℃，缺日与指标错误保留北京 16℃ |

🧪 在 06 里，先看最后两组的参数。只把上限从 5 降到 3，预测最后一次工具能否执行、北京是否入账、能否交付。运行后检查第四组的事实和答案。两组都执行五次工具，后者没有第四次模型请求。

## 选做真实调用

- `python 04_weather.py --live` 独立请求 [Open-Meteo 地理编码](https://open-meteo.com/en/docs/geocoding-api)及[天气预报](https://open-meteo.com/en/docs)。网络可用即可。这里明确查询四川省会成都和中国首都北京，使用任务启动时刻，温度会变化。核对地点、当地日期与单位，不要拿离线 21℃、16℃作断言。数据来自 [Open-Meteo](https://open-meteo.com/)，地点数据来自 [GeoNames](https://www.geonames.org/)。
- `python 03_model.py --live` 可能产生模型调用费用。按环境文档配置 `OPENAI_API_KEY` 和 `OPENAI_MODEL`，选择支持 Responses 函数调用的模型。最多五次模型请求，SDK 自动重试关闭，仅使用固定天气，日期是教学日期。模型顺序可能不同。若未完成，先看最后一次动作和退出原因。不要把密钥写入文件。

这两个入口分别替换一个组件。真实模型和实时天气的联合命令行项目留到 CH08。

## 代码阅读与排查

从[控制器](common/core.py)的 `Agent.run` 追踪到[模型适配器](common/model.py)、[工具系统](common/weather.py)和[预设决策及 HTTP 固定数据](common/demo.py)。[环境入口](common/__init__.py)复用 [CH05 的校验与配对](<../../../S02-Function Calling 与工具执行/CH05-工具注册、执行与结果回传/code/common/system.py>)。01 还会导入 [CH06 的控制器](<../../CH06-Agent Loop 与自主决策/code/common/loop.py>)，请保留课程目录结构。

若提示解释器不符，检查 `python -c "import sys; print(sys.prefix)"`。定位失败先看 no_location 或 ambiguous_city，后者应核实行政区。http_error 或 timeout 时先运行离线版区分程序问题与网络问题。无时区数据库的环境只对本课 2000 年以后的上海时区样例使用固定 UTC+8，不把这个处理推广到其他时区。
