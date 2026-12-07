"""Bounded Chat Completions HTTP client; no SDK and no automatic retries."""
from __future__ import annotations

import argparse
import json
import os
from contextlib import contextmanager
from collections.abc import Callable, Iterator
from pathlib import Path
from time import monotonic
from typing import Any
from urllib.parse import urlsplit

import httpx
from dotenv import load_dotenv

JSON = dict[str, Any]
MAX_BYTES = 1_000_000
EXPERIMENT_DIR = Path(__file__).resolve().parent
ENV_FILES = (EXPERIMENT_DIR / ".env", EXPERIMENT_DIR.parents[1] / ".env")


class ExperimentError(RuntimeError):
    pass


def load_environment() -> None:
    """Priority: existing environment > experiment .env > repository .env."""
    try:
        for path in ENV_FILES:
            load_dotenv(dotenv_path=path, override=False, encoding="utf-8")
    except (OSError, UnicodeError):
        raise ExperimentError("无法读取 .env；请检查文件权限和 UTF-8 编码") from None


def show(label: str, value: object) -> None:
    print(f"\n--- {label} ---")
    print(json.dumps(value, ensure_ascii=False, indent=2))


def parser(description: str) -> argparse.ArgumentParser:
    result = argparse.ArgumentParser(description=description)
    result.add_argument("--online", action="store_true", help="显式启用可能收费的 API")
    return result


def completion(content: str | None, *, calls: list[JSON] | None = None) -> JSON:
    message: JSON = {"role": "assistant", "content": content}
    if calls:
        message["tool_calls"] = calls
    return {"id": "mock-completion", "object": "chat.completion", "model": "mock-model",
            "choices": [{"index": 0, "message": message,
                         "finish_reason": "tool_calls" if calls else "stop"}],
            "usage": {"prompt_tokens": 20, "completion_tokens": 8, "total_tokens": 28}}


def mock_handler(request: httpx.Request) -> httpx.Response:
    body = json.loads(request.content)
    messages = body["messages"]
    if body.get("stream"):
        events = [
            {"choices": [{"index": 0, "delta": {"role": "assistant"}, "finish_reason": None}]},
            *[{"choices": [{"index": 0, "delta": {"content": text}, "finish_reason": None}]}
              for text in ("你好", "，世界！")],
            {"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]},
            {"choices": [], "usage": {"prompt_tokens": 10, "completion_tokens": 4, "total_tokens": 14}},
        ]
        sse = "".join("data: " + json.dumps(event, ensure_ascii=False) + "\n\n" for event in events)
        return httpx.Response(200, text=sse + "data: [DONE]\n\n", headers={"content-type": "text/event-stream"})
    if messages[-1]["role"] == "tool":
        return httpx.Response(200, json=completion("本地计算结果是 42。"))
    if body.get("tools"):
        calls = [{"id": "call-add", "type": "function", "function": {
            "name": "add", "arguments": '{"a": 19, "b": 23}'}}]
        return httpx.Response(200, json=completion(None, calls=calls))
    if "代号" in messages[-1]["content"]:
        remembered = any("蓝鲸" in (m.get("content") or "") for m in messages[:-1])
        return httpx.Response(200, json=completion("蓝鲸" if remembered else "没有提供代号。"))
    return httpx.Response(200, json=completion("你好！这是本地模拟响应。"))


class ChatClient:
    def __init__(self, online: bool = False, *, call_limit: int = 3,
                 transport: httpx.BaseTransport | None = None) -> None:
        self.online = online
        self.call_limit = call_limit
        self.calls = 0
        self.model = os.environ.get("LLM_MODEL", "") if online else "mock-model"
        base = os.environ.get("LLM_BASE_URL", "https://api.openai.com/v1") if online else "https://mock.invalid/v1"
        key = os.environ.get("LLM_API_KEY", "") if online else "mock-key"
        parts = urlsplit(base)
        if parts.scheme != "https" or not parts.hostname or parts.username or parts.password or parts.query or parts.fragment:
            raise ExperimentError("LLM_BASE_URL 必须是无凭证、查询参数和片段的 HTTPS URL")
        if online and (not key or not self.model):
            raise ExperimentError("在线模式需要 LLM_API_KEY 和 LLM_MODEL")
        self.url = base.rstrip("/") + "/chat/completions"
        self.http = httpx.Client(
            transport=transport if transport is not None else (None if online else httpx.MockTransport(mock_handler)),
            headers={"Authorization": f"Bearer {key}"}, timeout=httpx.Timeout(15),
            follow_redirects=False, trust_env=False,
        )

    def __enter__(self) -> ChatClient:
        return self

    def __exit__(self, *args: object) -> None:
        self.http.close()

    def payload(self, messages: list[JSON], **extra: object) -> JSON:
        return {"model": self.model, "messages": messages, "max_tokens": 128, **extra}

    @contextmanager
    def response(self, payload: JSON) -> Iterator[httpx.Response]:
        if self.calls >= self.call_limit:
            raise ExperimentError("达到请求次数上限；不会重试")
        self.calls += 1
        # Deliberately log public experiment body only, never authentication headers.
        show("请求（Authorization 已省略）", payload)
        started = monotonic()
        try:
            with self.http.stream("POST", self.url, json=payload) as response:
                if response.status_code != 200:
                    raise ExperimentError(f"HTTP {response.status_code}；响应体省略；不会重试")
                response.extensions["lab_started"] = started
                yield response
        except httpx.HTTPError as exc:
            raise ExperimentError(f"网络失败：{type(exc).__name__}；不会重试") from None
        finally:
            show("调用指标", {"model": self.model, "calls": self.calls,
                 "elapsed_s": round(monotonic() - started, 6), "mode": "online" if self.online else "mock"})

    def complete(self, messages: list[JSON], **extra: object) -> JSON:
        with self.response(self.payload(messages, **extra)) as response:
            raw = bytearray()
            for part in bounded_bytes(response):
                raw.extend(part)
        try:
            result = json.loads(raw)
            message(result)
        except (ValueError, TypeError, KeyError, IndexError):
            raise ExperimentError("无效的 Chat Completions 响应") from None
        show("完整响应", result)
        return result


def bounded_bytes(response: httpx.Response) -> Iterator[bytes]:
    size = 0
    started = response.extensions.get("lab_started", monotonic())
    for part in response.iter_bytes():
        size += len(part)
        if size > MAX_BYTES:
            raise ExperimentError("响应超过大小上限")
        if monotonic() - started > 45:
            raise ExperimentError("响应超过总时间预算（45 秒；逐 chunk 检查）")
        yield part


def message(response: JSON) -> JSON:
    if not isinstance(response, dict):
        raise ValueError("response must be an object")
    choices = response.get("choices")
    if not isinstance(choices, list) or len(choices) != 1 or not isinstance(choices[0], dict):
        raise ValueError("expected one choice")
    choice = choices[0]
    value = choice.get("message")
    if not isinstance(value, dict) or value.get("role") != "assistant":
        raise ValueError("expected assistant message")
    if value.get("content") is not None and not isinstance(value["content"], str):
        raise ValueError("invalid content")
    if choice.get("finish_reason") not in ("stop", "tool_calls", "length", "content_filter"):
        raise ValueError("missing finish_reason")
    return value


def run(main: Callable[[], None]) -> None:
    try:
        load_environment()
        main()
    except KeyboardInterrupt:
        raise SystemExit("已取消；连接已关闭") from None
    except ExperimentError as exc:
        raise SystemExit(str(exc)) from None
