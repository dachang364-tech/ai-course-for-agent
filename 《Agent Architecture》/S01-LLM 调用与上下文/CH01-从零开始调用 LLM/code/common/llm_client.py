"""单次非流式文本调用。只接收已配置的客户端，不绑定具体业务。"""
from dataclasses import dataclass
import openai


@dataclass
class Result:
    status: str
    text: str = ""
    usage: dict | None = None
    detail: str = ""


def classify(r):
    usage = r.usage.model_dump(exclude_none=True) if r.usage else None
    # 残缺文本可以保留供诊断，不能按正常答案展示。
    if r.status == "incomplete":
        reason = getattr(r.incomplete_details, "reason", None)
        return Result("incomplete", r.output_text, usage, reason or "原因未知")
    if r.status == "failed":
        return Result("failed", usage=usage, detail=getattr(r.error, "code", None) or "未知")
    if r.status != "completed":
        return Result("unfinished", usage=usage, detail=str(r.status))

    # 本章约定，只要含拒绝块就优先报告拒绝。
    for item in r.output:
        if item.type == "message":
            for block in item.content:
                if block.type == "refusal":
                    return Result("refused", usage=usage, detail=block.refusal)
    if not r.output_text.strip():
        return Result("no_text", usage=usage)
    return Result("ok", r.output_text, usage)


class LLMClient:
    def __init__(self, client, model):
        self.client = client
        self.model = model

    def ask(self, prompt):
        try:
            r = self.client.responses.create(
                model=self.model, input=prompt, max_output_tokens=128
            )
        except openai.AuthenticationError:
            return Result("auth_error", detail="检查项目凭据")
        except openai.APITimeoutError:
            return Result("timeout", detail="远端结果未知")
        except openai.APIStatusError as exc:
            return Result("http_error", detail=str(exc.status_code))
        except openai.APIConnectionError:
            return Result("connection_error")
        return classify(r)
