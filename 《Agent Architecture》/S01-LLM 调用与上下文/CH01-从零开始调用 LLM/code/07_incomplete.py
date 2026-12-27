"""已有文字时，怎样识别生成被截断？"""
from common.lab import offline, prompt
from common.llm_client import LLMClient

with offline("partial") as sdk:
    result = LLMClient(sdk, "demo").ask(prompt())

print("partial →", result)
assert result.text == "成都" and result.status == "incomplete"
assert result.detail == "max_output_tokens"
assert result.usage["total_tokens"] == 150
print("通过 · 片段和用量都保留，但不能交付为完整答案。")
