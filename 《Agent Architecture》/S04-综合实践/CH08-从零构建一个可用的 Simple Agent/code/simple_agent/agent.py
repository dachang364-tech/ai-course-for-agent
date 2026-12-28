"""编排入口与天气控制循环，源自 8.4。"""
from datetime import datetime, timezone
from copy import deepcopy
from .state import WeatherState, ContextManager
from .budget import ModelBudget
from .task import prepare_task
from .answer import evaluate_answer
from .protocol import validate_ids, check_pairs, make_tool_output


class SimpleAgent:

    def __init__(
        self,
        llm,
        tools,
        state_factory=WeatherState,
        max_calls=5,
        clock=None
    ):

        self.llm = llm
        self.tools = tools
        self.state_factory = state_factory
        self.max_calls = max_calls
        self.clock = clock or (lambda: datetime.now(timezone.utc))

    def run_weather(
        self,
        question,
        task,
        started_at,
        budget
    ):

        # 单次任务拥有独立状态及上下文
        state = self.state_factory(
            task.cities,
            started_at
        )

        context = ContextManager(question)

        stalls = 0
        used_ids = set()

        def finish(reason, answer=None):

            if budget.trace:
                budget.trace[-1]["stop"] = reason
            return {
                "reason": reason,
                "answer": answer,
                "state": state,
                "trace": budget.trace,
                "model_attempts": budget.used
            }

        while True:

            # 1. 构建当前模型输入
            items = context.build()

            # 2. 在共享预算内发起模型请求
            reply = budget.ask(
                stage="weather",
                operation=lambda: self.llm.generate(
                    items,
                    self.tools.definitions(),
                    task
                ),
                items=items
            )

            # 3. 处理候选答案
            if reply.kind == "text":

                verdict = evaluate_answer(
                    state,
                    reply.answer
                )

                if verdict == "completed":

                    return finish(
                        verdict,
                        reply.answer
                    )

                return finish(verdict)

            # 4. 处理其他停止条件
            if reply.kind != "tool_calls":

                return finish(reply.kind)

            event = budget.trace[-1]

            # 5. 在实际执行前检查调用 ID
            try:

                ids = validate_ids(reply.calls)

                if used_ids.intersection(ids):
                    raise ValueError("调用 ID 重复")

            except ValueError:

                return finish("invalid_ids")

            used_ids.update(ids)

            # 6. 保存本批执行前的状态
            before = state.facts()

            results = []

            for call in reply.calls:

                # 校验参数和执行前置条件
                result = self.tools.execute(
                    call,
                    state
                )

                # 登记有效事实
                state.record(call, result)

                # 保存本次执行记录
                event["actions"].append({
                    "call": deepcopy(call),
                    "result": deepcopy(result)
                })

                # 每条调用均生成对应反馈
                results.append(
                    make_tool_output(
                        call["call_id"],
                        result
                    )
                )

            # 7. 检查调用与结果是否完整配对
            check_pairs(
                reply.calls,
                results
            )

            # 8. 更新下一轮上下文
            context.append_turn(
                reply.output,
                results
            )

            event["results"] = deepcopy(results)
            event["facts"] = state.facts()

            # 9. 处理需要用户确认的地点
            ambiguous = any(
                action["result"].get("error")
                == "ambiguous_city"
                for action in event["actions"]
            )

            if ambiguous:

                return finish("clarify")

            # 10. 判断本批是否取得新进展
            if before == state.facts():

                stalls += 1

            else:

                stalls = 0

            event["stalls"] = stalls

            if stalls >= 2:

                return finish("no_progress")

    def run(self, question, confirm):

        # 在任务开始时冻结一次时间
        started_at = self.clock()

        # 每个任务拥有独立预算
        budget = ModelBudget(self.max_calls)

        start_tools = len(self.tools.invocations)

        def finish(reason, answer=None):

            if budget.trace:
                budget.trace[-1]["stop"] = reason
            return {
                "reason": reason,
                "answer": answer,
                "state": None,
                "trace": budget.trace,
                "model_attempts": budget.used,
                "tool_executions": 0
            }

        user_items = [
            {
                "role": "user",
                "content": question
            }
        ]

        # 1. 使用结构化输出提取任务
        extraction = budget.ask(
            stage="intent",
            operation=lambda: self.llm.extract_intent(
                question
            ),
            items=user_items
        )

        if extraction.kind != "intent":

            return finish(extraction.kind)

        # 2. 检查任务结构与支持范围
        task, status = prepare_task(
            extraction.answer
        )

        if status != "ready":

            return finish(status)

        # 3. 普通问题走直接回答分支
        if task.kind == "other":

            reply = budget.ask(
                stage="chat",
                operation=lambda: self.llm.chat(
                    question
                ),
                items=user_items
            )

            if reply.kind != "text":

                return finish(reply.kind)

            if (
                not isinstance(reply.answer, str)
                or not reply.answer.strip()
            ):

                return finish("bad_answer")

            return finish(
                "completed",
                reply.answer
            )

        # 4. 确认天气任务目标
        if not confirm(task):

            return finish("clarify")

        # 5. 进入天气 Agent Loop
        result = self.run_weather(
            question,
            task,
            started_at,
            budget
        )
        result["tool_executions"] = len(self.tools.invocations) - start_tools
        result["trace"] = deepcopy(result["trace"])
        return result
