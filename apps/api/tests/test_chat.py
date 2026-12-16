import asyncio
import json
from unittest.mock import AsyncMock

import pytest
from fastapi.testclient import TestClient

from lab_api.chat import stream
from lab_api.main import app


@pytest.mark.parametrize("message", ["", "  ", "a" * 1001, 42])
def test_invalid_input(message: object) -> None:
    with TestClient(app) as client:
        assert client.post("/api/chat", json={"message": message}).status_code == 422


@pytest.mark.parametrize("message", ["你好", "23 + 19", "10000 + 1", "/error", "exec(1)"])
def test_stream(message: str, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("lab_api.chat.asyncio.sleep", AsyncMock())
    with TestClient(app) as client:
        response = client.post("/api/chat", json={"message": message})
    assert response.headers["content-type"].startswith("application/x-ndjson")
    events = [json.loads(line) for line in response.iter_lines()]
    assert all(e["v"] == 1 and e["seq"] == i for i, e in enumerate(events))
    types = [e["type"] for e in events]
    assert types[0] == "delta"
    assert not {"done", "error"}.intersection(types[:-1])
    if message in ("/error", "10000 + 1"):
        assert types == (["delta", "error"] if message == "/error"
                         else ["delta", "tool_call", "error"])
        assert "simulated" not in events[-1]["message"]
        return
    assert types[-1] == "done" and types.count("delta") > 1
    text = "".join(e.get("text", "") for e in events)
    if message == "23 + 19":
        assert types[1:3] == ["tool_call", "tool_result"]
        assert events[1]["name"] == "add" and events[2]["result"] == 42
        assert "42" in text
    else:
        assert "tool_call" not in types and message in text


def test_cancel_during_tool_wait() -> None:
    async def run() -> None:
        events = stream("1 + 2")
        await anext(events)
        assert json.loads(await anext(events))["type"] == "tool_call"
        task = asyncio.create_task(anext(events))
        await asyncio.sleep(0)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        with pytest.raises(StopAsyncIteration):
            await anext(events)

    asyncio.run(run())
