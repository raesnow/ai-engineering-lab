"""实验四：原始 SSE、文本 Delta、首个非空文本 Delta 延迟。"""
from __future__ import annotations

import codecs
import json

import httpx
from collections.abc import Callable, Iterable, Iterator
from time import monotonic

from common import ChatClient, ExperimentError, JSON, MAX_BYTES, bounded_bytes, parser, run, show


def response_lines(response: httpx.Response) -> Iterator[str]:
    """Bound bytes before buffering even a single unterminated SSE line."""
    decoder = codecs.getincrementaldecoder("utf-8")(errors="strict")
    pending = ""
    try:
        for chunk in bounded_bytes(response):
            pending += decoder.decode(chunk)
            while "\n" in pending:
                line, pending = pending.split("\n", 1)
                yield line.removesuffix("\r")
        pending += decoder.decode(b"", final=True)
    except UnicodeDecodeError:
        raise ExperimentError("SSE 不是合法 UTF-8") from None
    if pending:
        yield pending.removesuffix("\r")


def sse_data(lines: Iterable[str]) -> Iterator[str]:
    """Blank lines delimit SSE events. Comments and metadata are not payloads."""
    data: list[str] = []
    size = 0
    for line in lines:
        print(f"SSE | {line}")
        size += len(line.encode("utf-8")) + 1
        if size > MAX_BYTES:
            raise ExperimentError("SSE 超过大小上限")
        if not line:
            if data:
                yield "\n".join(data)
                data = []
        elif line.startswith("data:"):
            value = line[5:]
            data.append(value[1:] if value.startswith(" ") else value)
    if data:
        raise ExperimentError("SSE 事件未结束（缺少空行）")


def aggregate(lines: Iterable[str], started: float, *, clock: Callable[[], float] = monotonic) -> JSON:
    text: list[str] = []
    first_delta: float | None = None
    finish: str | None = None
    usage: JSON | None = None
    for data in sse_data(lines):
        if data == "[DONE]":
            if finish is None:
                raise ExperimentError("收到 DONE，但缺少 finish_reason")
            return {"text": "".join(text), "finish_reason": finish, "usage": usage,
                    "first_text_delta_s": first_delta, "total_s": clock() - started}
        try:
            event = json.loads(data)
            if not isinstance(event, dict) or "error" in event:
                raise ValueError("invalid/error event")
            # Completion id repeats across chunks; it must NOT be used for deduplication.
            # This lab has no reconnect/replay; chunks have no guaranteed unique event id.
            choices = event["choices"]
            if not isinstance(choices, list) or len(choices) > 1:
                raise ValueError("expected n=1")
            if event.get("usage") is not None:
                if not isinstance(event["usage"], dict):
                    raise ValueError("invalid usage")
                usage = event["usage"]
            if not choices:
                continue
            choice = choices[0]
            if choice["index"] != 0 or finish is not None:
                raise ValueError("invalid or repeated terminal choice")
            delta = choice["delta"]
            if not isinstance(delta, dict) or delta.get("tool_calls"):
                raise ValueError("only text deltas supported")
            content = delta.get("content")
            if content is not None and not isinstance(content, str):
                raise ValueError("non-string content")
            if content:
                if first_delta is None:
                    first_delta = clock() - started
                text.append(content)
            reason = choice.get("finish_reason")
            if reason is not None:
                if reason not in ("stop", "length", "content_filter"):
                    raise ValueError("invalid finish_reason")
                finish = reason
        except (ValueError, TypeError, KeyError, IndexError):
            raise ExperimentError("无效 SSE JSON / 文本 chunk") from None
    raise ExperimentError("流中断：未收到 [DONE]；部分文本不能视为完成")


def main() -> None:
    args = parser(__doc__).parse_args()
    with ChatClient(args.online, call_limit=1) as client:
        payload = client.payload([{"role": "user", "content": "请用一句话介绍 SSE。"}],
                                 stream=True, stream_options={"include_usage": True})
        started = monotonic()
        with client.response(payload) as response:
            if "text/event-stream" not in response.headers.get("content-type", ""):
                raise ExperimentError("预期 text/event-stream 响应")
            result = aggregate(response_lines(response), started)
        show("聚合结果", result)


if __name__ == "__main__":
    run(main)
