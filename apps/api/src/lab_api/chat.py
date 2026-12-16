"""Versioned, request-scoped stream for the local chat UI."""

import asyncio
import json
import re
from collections.abc import AsyncIterator
from contextlib import aclosing
from typing import Literal

import httpx
from pydantic import BaseModel, ConfigDict, Field

from .online import OnlineError, online

Mode = Literal["mock", "online"]


class ChatRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    mode: Mode = "mock"
    message: str = Field(min_length=1, max_length=1000)


def add(a: int, b: int) -> int:
    if max(abs(a), abs(b)) > 9999:
        raise ValueError("operand out of range")
    return a + b


async def generate(message: str) -> AsyncIterator[dict[str, object]]:
    match = re.fullmatch(r"(?:计算\s*)?(-?[0-9]{1,9})\s*\+\s*(-?[0-9]{1,9})[？?]?", message)
    if match:
        a, b = map(int, match.groups())
        yield {"type": "delta", "text": "我来算一下。"}
        yield {"type": "tool_call", "name": "add", "a": a, "b": b}
        await asyncio.sleep(1)
        try:
            result = add(a, b)
        except ValueError:
            yield {"type": "error", "message": "加法失败，请输入绝对值不超过 9999 的整数。"}
            return
        yield {"type": "tool_result", "result": result}
        answer = f"\n计算结果为 {a} + {b} = {result}。"
    elif message == "/error":
        yield {"type": "delta", "text": "这段文字在异常发生前已经送达。"}
        await asyncio.sleep(0.8)
        raise RuntimeError("simulated failure")
    elif "流式" in message:
        answer = ("流式输出就像看着对方打字。\n\n服务器每生成一小段文字，就立即发给浏览器。"
                  "浏览器按顺序把它们拼在一起，所以你可以边生成边阅读，也可以随时停止。")
    else:
        answer = f"收到你的消息：「{message}」\n\n这是本地模拟回复。试试输入 23 + 19，我会调用加法工具。"

    size = max(3, len(answer) // 36)
    for offset in range(0, len(answer), size):
        await asyncio.sleep(0.12)
        yield {"type": "delta", "text": answer[offset:offset + size]}
    yield {"type": "done"}


async def stream(message: str, mode: Mode = "mock") -> AsyncIterator[bytes]:
    seq = 0

    def encode(event: dict[str, object]) -> bytes:
        return (json.dumps({"v": 1, "seq": seq, **event}, ensure_ascii=False) + "\n").encode()

    try:
        source = online(message) if mode == "online" else generate(message)
        async with aclosing(source), asyncio.timeout(60):
            async for event in source:
                if seq >= 4095:
                    raise OnlineError("事件数量超限。")
                yield encode(event)
                seq += 1
    except OnlineError as exc:
        yield encode({"type": "error", "message": str(exc)})
    except (TimeoutError, httpx.TimeoutException):
        yield encode({"type": "error", "message": "模型请求超时，请重新发送。"})
    except httpx.HTTPError:
        yield encode({"type": "error", "message": "无法连接模型服务，请检查网络。"})
    except Exception:
        # Cancellation propagates (CancelledError inherits from BaseException).
        yield encode({"type": "error", "message": "生成中断，请重新发送。"})
