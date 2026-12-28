"""共用离线传输。真实 SDK 负责序列化，返回内容取自本地样本。"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
if sys.prefix == sys.base_prefix or Path(sys.prefix).resolve() != (ROOT / "code/.venv").resolve():
    raise SystemExit("请使用课程虚拟环境 code/.venv 中的 Python 运行。")

import json
import httpx
from openai import OpenAI

# 直接复用上一章的异常处理和响应分类，不改动上一章文件。
sys.path.insert(0, str(ROOT / "S01-LLM 调用与上下文/CH01-从零开始调用 LLM/code"))
from common.llm_client import LLMClient

FIRST = "我周三去成都，应该穿什么？"
FOLLOW = "那北京呢？"
ANSWER = "请提供当天的天气预报，我可以帮你分析。"
SECOND = "周三去北京的话，也请提供北京当天的天气预报。"
RULE = "缺少预报时先询问，不猜天气。"


def msg(role, text):
    return {"role": role, "content": text}


def offline(sent, samples=None):
    def receive(request):
        i = len(sent)
        sent.append(json.loads(request.content))
        # None 模拟超时，空字符串模拟已完成但没有正文。
        text = samples[i] if samples is not None else ANSWER
        if text is None:
            raise httpx.ReadTimeout("模拟响应超时", request=request)
        block = dict(type="output_text", text=text, annotations=[])
        item = dict(type="message", role="assistant", id=f"msg_{i+1}",
                    status="completed", content=[block])
        return httpx.Response(200, json=dict(id=f"resp_{i+1}", status="completed",
                                             output=[item] if text else []))

    return OpenAI(api_key="offline", max_retries=0, base_url="https://example.invalid/v1",
                  http_client=httpx.Client(transport=httpx.MockTransport(receive)))
