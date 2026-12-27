"""如何保留 ask 调用方式，切换离线与线上服务？默认离线。"""
import os
import argparse
from common.lab import offline, prompt
from openai import OpenAI
from common.llm_client import LLMClient

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--live", action="store_true", help="发起可能计费的线上调用")
args = parser.parse_args()

if args.live:
    if not os.getenv("OPENAI_API_KEY") or not os.getenv("OPENAI_MODEL"):
        parser.error("线上模式需要设置 OPENAI_API_KEY 和 OPENAI_MODEL")
    client = OpenAI(base_url="https://api.openai.com/v1", max_retries=0, timeout=30)
    model = os.environ["OPENAI_MODEL"]
else:
    client, model = offline(), "demo"

with client as sdk:
    result = LLMClient(sdk, model).ask(prompt())

print("线上" if args.live else "离线", result.status, result.text, result.detail)
print("用量", result.usage)
if result.status != "ok":
    raise SystemExit("未获得完整文本，请按 1.4 检查状态。")
if not args.live:
    assert result.text == "成都更暖，高4℃。" and result.usage["total_tokens"] == 150
print("通过 · 客户端返回了完整文本。")
