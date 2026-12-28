"""共享模型调用预算。"""
from .model import Reply
from copy import deepcopy


class ModelBudget:

    def __init__(self, maximum=5):

        self.maximum = maximum
        self.trace = []

    @property
    def used(self):

        return len(self.trace)

    @property
    def remaining(self):

        return self.maximum - self.used

    def ask(self, stage, operation, items):

        # 单次逻辑请求最多尝试两次
        for _ in range(2):

            # 每次实际发起请求前检查预算
            if self.remaining <= 0:
                return Reply("limit", [])

            event = {
                "attempt": self.used + 1,
                "stage": stage,
                "input": deepcopy(items),
                "actions": []
            }

            # 发起请求之前就计入一次
            self.trace.append(event)

            try:
                reply = operation()

            except TimeoutError:

                event["kind"] = "timeout"
                continue

            event.update(
                kind=reply.kind,
                output=deepcopy(reply.output)
            )

            return reply

        return Reply("retry_exhausted", [])
