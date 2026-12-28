"""从任意目录检查当前解释器、课程依赖和本地 SDK 通信，不发送网络请求。"""
import json
import os
import sys
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def main():
    print("解释器", sys.executable)
    if sys.prefix == sys.base_prefix:
        print("请使用虚拟环境。在课程根的 code 目录激活 .venv，或直接使用其中的 Python 解释器。", file=sys.stderr)
        return 1
    target = (ROOT / ".python-version").read_text().strip()
    current = ".".join(map(str, sys.version_info[:2]))
    errors = []
    if current != target:
        errors.append(f"当前 Python {current}，课程验证版本为 {target}")

    for line in (ROOT / "requirements.txt").read_text().splitlines():
        pin = line.split("#")[0].strip()
        if not pin:
            continue
        name, expected = pin.split("==")
        try:
            installed = version(name)
        except PackageNotFoundError:
            errors.append(f"缺少 {name}")
            continue
        print(name, installed)
        if installed != expected:
            errors.append(f"{name} 需要 {expected}，实际为 {installed}")

    if errors:
        print("\n".join(errors))
        print("请按运行环境文档检查解释器，并在课程 code 目录安装 requirements.txt。")
        return 1

    from jsonschema import Draft202012Validator
    Draft202012Validator({'type': 'array'}).validate(['成都', '北京'])
    import httpx
    from openai import OpenAI

    def reply(request):
        # 拦截 SDK 构建的请求，检查路径和输入。不会连接外部服务。
        if request.url.path != "/v1/responses" or json.loads(request.content)["input"] != "ping":
            raise ValueError("请求内容不符合预期")
        return httpx.Response(200, json={
            "id": "resp_local", "object": "response", "status": "completed",
            "output": [{"type": "message", "role": "assistant",
                        "content": [{"type": "output_text", "text": "pong", "annotations": []}]}]
        })

    with OpenAI(api_key="demo", base_url="https://mock.invalid/v1", max_retries=0,
                http_client=httpx.Client(transport=httpx.MockTransport(reply))) as client:
        response = client.responses.create(model="demo", input="ping")
    if response.output_text != "pong":
        print("本地响应解析失败")
        return 1
    print("通过 · 本地 SDK 请求与响应正常，可运行离线实验。")
    configured = all(os.getenv(k) for k in ("OPENAI_API_KEY", "OPENAI_MODEL"))
    print("线上配置已填写，未验证权限。" if configured else "线上配置未齐全，不影响离线实验。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
