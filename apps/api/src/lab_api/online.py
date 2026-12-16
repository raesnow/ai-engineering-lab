"""OpenAI-compatible Chat Completions over SSE. No provider data in logs."""

import json
import os
import re
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

import httpx
from dotenv import dotenv_values
from pydantic import BaseModel, ConfigDict, Field

ENV_FILE = Path(__file__).resolve().parents[2] / ".env"


class OnlineError(Exception):
    """Only fixed public messages may be forwarded to the browser."""


def settings() -> tuple[str, str, str]:
    config = dotenv_values(ENV_FILE, interpolate=False)

    def get(name: str) -> str:
        return (os.environ.get(name, config.get(name)) or "").strip()

    base, key, model = get("LLM_BASE_URL"), get("LLM_API_KEY"), get("LLM_MODEL")
    try:
        parts = urlsplit(base)
        _ = parts.port
        if (parts.scheme != "https" or not parts.hostname or parts.username is not None
                or parts.query or parts.fragment or "\\" in base or not key or not model):
            raise ValueError
    except ValueError:
        raise OnlineError("请检查后端 .env 中的 HTTPS 地址、模型和密钥。") from None
    return base.rstrip("/") + "/chat/completions", key, model


class AddArgs(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    a: int = Field(ge=-9999, le=9999)
    b: int = Field(ge=-9999, le=9999)


class FunctionDelta(BaseModel):
    name: str | None = None
    arguments: str | None = None


class CallDelta(BaseModel):
    index: Literal[0]
    id: str | None = None
    type: Literal["function"] | None = None
    function: FunctionDelta | None = None


class Delta(BaseModel):
    content: str | None = None
    tool_calls: list[CallDelta] | None = Field(default=None, max_length=1)


class Choice(BaseModel):
    index: Literal[0]
    delta: Delta
    finish_reason: str | None = None


class Chunk(BaseModel):
    choices: list[Choice] = Field(max_length=1)
    error: None = None


async def sse(response: httpx.Response) -> AsyncIterator[str]:
    pending = bytearray()
    lines: list[str] = []
    size = 0
    async for block in response.aiter_bytes():
        size += len(block)
        if size > 1_000_000:
            raise OnlineError("模型响应超过大小限制。")
        pending.extend(block)
        while (end := pending.find(b"\n")) >= 0:
            line = pending[:end].decode().removesuffix("\r")
            del pending[:end + 1]
            if line.startswith("data:"):
                lines.append(line[5:].removeprefix(" "))
            elif not line and lines:
                yield "\n".join(lines)
                lines.clear()
    raise OnlineError("模型流提前中断，请重新发送。")


async def online(message: str) -> AsyncIterator[dict[str, object]]:
    url, key, model = settings()
    messages: list[dict[str, object]] = [{"role": "user", "content": message}]
    # Keep plain chat compatible with providers without function calling.
    allow_add = bool(re.search(r"\badd\b|[0-9]\s*\+\s*-?[0-9]", message, re.I))
    async with httpx.AsyncClient(
        headers={"Authorization": f"Bearer {key}", "Accept": "text/event-stream"},
        timeout=20, follow_redirects=False, trust_env=False,
    ) as client:
        for turn in range(2):
            body: dict[str, object] = {
                "model": model, "messages": messages, "stream": True, "max_tokens": 1024,
            }
            if turn == 0 and allow_add:
                body["tools"] = [{"type": "function", "function": {
                    "name": "add", "description": "将两个整数相加",
                    "parameters": AddArgs.model_json_schema(),
                }}]
            finish = None
            text = call_id = name = args = ""
            async with client.stream("POST", url, json=body) as response:
                if response.status_code != 200:
                    raise OnlineError(f"模型服务返回 HTTP {response.status_code}，请检查配置或额度。")
                if response.headers.get("content-type", "").split(";")[0].strip() != "text/event-stream":
                    raise OnlineError("模型服务未返回 SSE 流。")
                async for data in sse(response):
                    if data == "[DONE]":
                        break
                    chunk = Chunk.model_validate_json(data)
                    if not chunk.choices:
                        continue
                    if finish is not None:
                        raise OnlineError("模型重复发送结束事件。")
                    choice = chunk.choices[0]
                    delta, finish = choice.delta, choice.finish_reason
                    if delta.content:
                        text += delta.content
                        if len(text) > 32768:
                            raise OnlineError("模型输出过长。")
                        for start in range(0, len(delta.content), 1024):
                            yield {"type": "delta", "text": delta.content[start:start + 1024]}
                    if delta.tool_calls:
                        if "tools" not in body:
                            raise OnlineError("本轮未授权工具调用。")
                        call = delta.tool_calls[0]
                        call_id += call.id or ""
                        if call.function:
                            name += call.function.name or ""
                            args += call.function.arguments or ""
                        if len(call_id) > 200 or len(args) > 1000 or len(name) > 3:
                            raise OnlineError("工具调用无效或超限。")

            if finish == "stop" and text and not (name or call_id or args):
                yield {"type": "done"}
                return
            if finish == "length":
                raise OnlineError("已达到模型输出上限，回复不完整。")
            if finish != "tool_calls" or name != "add" or not call_id or turn != 0:
                raise OnlineError("模型回复未正常结束或请求了不支持的工具。")
            try:
                operands = AddArgs.model_validate_json(args)
            except ValueError:
                raise OnlineError("加法工具需要两个绝对值不超过 9999 的整数。") from None
            yield {"type": "tool_call", "name": "add", **operands.model_dump()}
            result = operands.a + operands.b
            yield {"type": "tool_result", "result": result}
            messages.extend([
                {"role": "assistant", "content": text or None, "tool_calls": [
                    {"id": call_id, "type": "function", "function": {"name": name, "arguments": args}}
                ]},
                {"role": "tool", "tool_call_id": call_id, "content": json.dumps({"result": result})},
            ])
