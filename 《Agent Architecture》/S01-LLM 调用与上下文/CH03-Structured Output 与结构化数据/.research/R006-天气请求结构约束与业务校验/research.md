---
owner: "dc-learn-teacher"
task_id: "R006"
research_version: 1
created_at: "2026-12-27T18:33:16+08:00"
updated_at: "2026-12-27T18:33:16+08:00"
title: "天气请求结构约束与业务校验"
depth: "R4"
status: "completed"
---
# 核心研究结论

对于“帮我查询成都和北京明天的天气”，先确认调用得到完整普通文本，再分别检查 JSON 语法、结构、业务信息和原话一致性。程序可以给出候选需求，无法据此断言真实天气。结构化回复与工具调用是两种接口用途，若希望模型提出工具请求可直接使用 Function Calling。[S001]

# 如何表示缺失

教学约定使用对象，cities 为字符串数组，date_text 为字符串或 null，task 限 weather_query、other、unclear。显式把三键放入 required，根对象 additionalProperties 为 false。前者要求存在，日期允许 null 代表未知。若只允许字符串又要求必填，缺日期时会迫使输出给出某个字符串，空串或编造值均可能出现。保留相对日期原文，暂不确定真实日历日期。空数组允许表达未知城市。使用任务枚举让非天气输入也有出口。[S001、S002]

Pydantic BaseModel 配 ConfigDict(extra="forbid", strict=True)，三字段注解依次为 list[str]、str | None（不赋默认值）、Literal["weather_query","other","unclear"]。model_json_schema() 实得日期 anyOf 字符串与 null、三键必填、额外属性禁止。用同一模型做本地校验可以减少两套定义漂移。它验证此模型声明，不能当作任意外部 JSON Schema 的通用验证器。若讲义要求直接验证手写 Schema，可用标准校验器并在课程环境声明依赖。[S003]

# 同一输入改变请求约束

本地通过 responses.create 捕获五次请求。第一组仅在文本要求输出 JSON，第二组 text.format.type=json_object，第三组为 json_schema 并携带 name、strict=true 和上述 schema。提示只表达要求，JSON Mode 必须明确要求生成 JSON，目标是合法 JSON，不能保证字段。支持相应能力的模型正常完整生成且未拒绝时，严格输出约束受支持的 Schema 子集。三组固定返回同样正文，classify 均为 ok，只能证明请求和响应路径。将第三组响应改为 refusal 或 incomplete，分别得到 refused、incomplete，应在业务解析前分流。Pydantic strict 控制本地类型转换，接口 strict 约束生成，两者独立。[S001、S003]

# 如何判定下一步

固定答案为 {"cities":["成都","北京"],"date_text":"明天","task":"weather_query"}。在本地依次保持原值、改日期为 null、将北京换为上海、清空城市，四个对象均通过 model_validate_json。与固定样本对照分别识别就绪、缺日期、错城和缺城市。再把城市改为单字符串、增加 temp、任务改为 query、删除日期键，分别报 list_type、extra_forbidden、literal_error、missing。[S003]

固定答案只是实验对照。若原话明确写明明天，结果却为 null，优先检查漏提，不应让用户重复回答。若原话是“帮我查成都和北京的天气”，上下文也无日期，本例要求明确日期才交接，追问哪一天。若说“只查成都，不查北京”，两城都出现在原话，简单检查子串仍会误放行。实际应结合否定、更正和前文判断，不能确定时请用户确认。空白、空数组和任务不明须另判，other 走非天气分支。语法解析失败和结构不符先修复提取，不等于用户没给资料。

# 研究边界与未解决问题

仅研究需求提取。未验证真实模型精度、线上 Schema 接受情况、天气事实、日期归一化和工具执行。固定样本不提供通用语义校验。