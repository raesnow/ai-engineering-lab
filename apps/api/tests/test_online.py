import asyncio
import json
from functools import partial
from pathlib import Path
from unittest.mock import Mock

import httpx
import pytest
from fastapi.testclient import TestClient

from lab_api.chat import stream
from lab_api.main import app
from lab_api.online import settings


@pytest.fixture(autouse=True)
def provider(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Mock:
    config = tmp_path / ".env"
    config.write_text("LLM_API_KEY=fixture\nLLM_MODEL=test\nLLM_BASE_URL=https://mock.invalid/v1\n")
    monkeypatch.setattr("lab_api.online.ENV_FILE", config)
    for name in ("LLM_MODEL", "LLM_API_KEY", "LLM_BASE_URL"):
        monkeypatch.delenv(name, raising=False)
    handler = Mock()
    monkeypatch.setattr(httpx, "AsyncClient", partial(
        httpx.AsyncClient, transport=httpx.MockTransport(handler)
    ))
    return handler


def chunk(reason: str | None = None, **delta: object) -> str:
    data = {"choices": [{"index": 0, "delta": delta, "finish_reason": reason}]}
    return "data: " + json.dumps(data, ensure_ascii=False) + "\r\n\r\n"


DONE = "data: [DONE]\n\n"


def response(data: str) -> httpx.Response:
    return httpx.Response(200, text=data, headers={"content-type": "text/event-stream; charset=utf-8"})


def chat(message: str = "你好") -> list[dict[str, object]]:
    with TestClient(app) as client:
        result = client.post("/api/chat", json={"mode": "online", "message": message})
    assert result.status_code == 200
    return [json.loads(line) for line in result.iter_lines()]


def test_text(provider: Mock, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LLM_MODEL", "override")
    provider.return_value = response(": ping\n\n" + chunk(content="哈") + chunk("stop", content="哈")
                                     + 'data: {"choices":[]}\n\n' + DONE)
    events = chat()
    assert [e["type"] for e in events] == ["delta", "delta", "done"]
    assert [e["text"] for e in events[:-1]] == ["哈", "哈"]
    request = provider.call_args.args[0]
    assert request.url == "https://mock.invalid/v1/chat/completions"
    assert request.headers["authorization"] == "Bearer fixture"
    assert json.loads(request.content) == {
        "stream": True, "model": "override", "max_tokens": 1024,
        "messages": [{"role": "user", "content": "你好"}],
    }


def test_add(provider: Mock) -> None:
    first = {"index": 0, "id": "c1", "type": "function",
             "function": {"name": "add", "arguments": '{"a":23,'}}
    last = {"index": 0, "function": {"arguments": '"b":19}'}}
    provider.side_effect = [
        response(chunk(tool_calls=[first]) + chunk("tool_calls", tool_calls=[last]) + DONE),
        response(chunk("stop", content="42") + DONE),
    ]
    events = chat("23 + 19")
    assert [e["type"] for e in events] == ["tool_call", "tool_result", "delta", "done"]
    assert events[1]["result"] == 42
    assert provider.call_count == 2
    payload = json.loads(provider.call_args.args[0].content)
    assert "tools" not in payload
    assert payload["messages"][-1] == {"role": "tool", "tool_call_id": "c1", "content": '{"result": 42}'}


@pytest.mark.parametrize("name,args", [("run", "{}"), ("add", '{"a":true,"b":1}'),
                                        ("add", '{"a":10000,"b":1}')])
def test_tool_denied(provider: Mock, name: str, args: str) -> None:
    call = {"index": 0, "id": "c1", "function": {"name": name, "arguments": args}}
    provider.return_value = response(chunk("tool_calls", tool_calls=[call]) + DONE)
    assert [e["type"] for e in chat("1 + 2")] == ["error"]
    assert provider.call_count == 1


@pytest.mark.parametrize("tail", ["", DONE, chunk("length") + DONE, chunk("stop") + chunk("stop") + DONE,
                                  'data: {"error":"private"}\n\n', "data: private\n\n"])
def test_partial_failure(provider: Mock, tail: str) -> None:
    provider.return_value = response(chunk(content="部分") + tail)
    events = chat()
    assert [e["type"] for e in events] == ["delta", "error"]
    assert "private" not in str(events)


def test_errors(provider: Mock) -> None:
    provider.side_effect = [httpx.Response(401, text="private"), httpx.ReadTimeout("private")]
    for expected in ("401", "超时"):
        event, = chat()
        assert event["type"] == "error" and expected in event["message"]
        assert "private" not in event["message"]
    assert provider.call_count == 2


def test_mode_and_configuration(provider: Mock, monkeypatch: pytest.MonkeyPatch) -> None:
    assert all(settings())
    monkeypatch.setenv("LLM_API_KEY", "")
    assert chat()[0]["type"] == "error"
    with TestClient(app) as client:
        for extra in ({"mode": "other"}, {"mode": "online", "url": "https://invalid"}):
            assert client.post("/api/chat", json={"message": "test", **extra}).status_code == 422
    provider.assert_not_called()


def test_cancel_closes_provider(provider: Mock) -> None:
    class SlowStream(httpx.AsyncByteStream):
        closed = False

        async def __aiter__(self):
            data = chunk(content="你").encode()
            split = data.index("你".encode()) + 1
            yield data[:split]
            yield data[split:]
            await asyncio.sleep(10)

        async def aclose(self) -> None:
            self.closed = True

    source = SlowStream()
    provider.return_value = httpx.Response(200, stream=source, headers={"content-type": "text/event-stream"})

    async def run() -> None:
        events = stream("hello", "online")
        assert json.loads(await anext(events))["text"] == "你"
        pending = asyncio.create_task(anext(events))
        await asyncio.sleep(0)
        pending.cancel()
        with pytest.raises(asyncio.CancelledError):
            await pending
        assert source.closed

    asyncio.run(run())
