"""命令行入口，默认使用固定数据；显式选择线上模式才访问外部服务。"""
import argparse
import json
import os
from contextlib import ExitStack
from datetime import datetime, timezone
import httpx
from openai import OpenAI
from .agent import SimpleAgent
from .answer import render_weather_answer
from .mock import MockLLM, fixture, START
from .model import OpenAILLMClient
from .weather import build_http_tools


def display(result, trace=False):
    reason, answer, state = result["reason"], result["answer"], result["state"]
    if reason == "completed" and state is not None:
        print(render_weather_answer(answer, state.cities))
    elif reason == "completed":
        print(answer)
    else:
        print("任务未完成：", reason)
        if reason == "clarify":
            print("请确认国内目标城市（成都指四川省会、北京指中国首都）及明天的查询需求。")
        if state is not None:
            for city, value in state.highs.items():
                print("已确认", city, state.target_dates[city], f"{value}℃")
    print(f"模型尝试 {result['model_attempts']} 次，工具执行 {result['tool_executions']} 次")
    if trace:
        print(json.dumps({"reason":reason, "trace":result["trace"]},
                         ensure_ascii=False, indent=2))


def main(argv=None):
    parser = argparse.ArgumentParser(description="Simple Agent 天气助手")
    parser.add_argument("question", nargs="?", help="一个独立任务")
    parser.add_argument("--mode", choices=["offline","live-weather","live-model","live"],
                        default="offline")
    parser.add_argument("--max-calls", type=int, default=5)
    parser.add_argument("--yes", action="store_true", help="确认提取出的任务")
    parser.add_argument("--trace", action="store_true", help="打印请求与执行记录")
    args = parser.parse_args(argv)
    if args.max_calls < 1:
        parser.error("--max-calls 至少为 1")
    live_model = args.mode in ("live-model","live")
    live_weather = args.mode in ("live-weather","live")
    if live_model and not all(os.getenv(k) for k in ("OPENAI_API_KEY","OPENAI_MODEL")):
        parser.error("请配置 OPENAI_API_KEY 与 OPENAI_MODEL")
    print("数据模式：", args.mode)
    if live_weather:
        print("天气数据：Open-Meteo；定位数据：GeoNames")
    question = args.question or input("用户：")
    def confirm(task):
        print("待确认：", "、".join(task.cities), task.date_text,
              "（成都指四川省会，北京指中国首都）")
        if args.yes:
            return True
        try:
            return input("确认执行？[y/N] ").strip().lower() == "y"
        except EOFError:
            return False
    with ExitStack() as stack:
        if live_model:
            model_client = stack.enter_context(OpenAI(max_retries=0, timeout=30))
            llm = OpenAILLMClient(model_client, os.environ["OPENAI_MODEL"])
        else:
            llm = MockLLM()
        http = stack.enter_context(httpx.Client() if live_weather else fixture())
        agent = SimpleAgent(llm, build_http_tools(http), max_calls=args.max_calls,
                            clock=(lambda: datetime.now(timezone.utc)) if live_weather else (lambda: START))
        result = agent.run(question, confirm)
        display(result, args.trace)
    return 0 if result["reason"] == "completed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
