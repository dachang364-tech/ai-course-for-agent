"""生成失败、认证失败和超时分别应报告什么状态？"""
from common.lab import offline, prompt
from common.llm_client import LLMClient

# 三次使用相同问题，只改变服务的失败方式。
for case, expected in [("failed", "failed"), ("401", "auth_error"), ("timeout", "timeout")]:
    with offline(case) as sdk:
        result = LLMClient(sdk, "demo").ask(prompt())
    print(case, "→", result.status, result.detail, "用量", result.usage)
    assert result.status == expected and result.usage is None

print("通过 · 三种失败可区分，未知用量没有记成零。")
