from __future__ import annotations

import json
from contextlib import closing
from pathlib import Path

import httpx
import pytest

from common import ChatClient, ExperimentError, MAX_BYTES, completion, message
from streaming import aggregate, sse_data
from tool_calling import execute_tool


def event(content: str = "", finish: str | None = None) -> dict:
    return {"id": "same-completion-id", "choices": [{"index": 0, "delta": {"content": content}, "finish_reason": finish}]}


def lines(*events: object, done: bool = True) -> list[str]:
    result: list[str] = []
    for value in events:
        result.extend(["data: " + json.dumps(value), ""])
    if done:
        result.extend(["data: [DONE]", ""])
    return result


def call(name: str = "add", arguments: str = '{"a":19,"b":23}') -> dict:
    return {"id": "call-1", "type": "function", "function": {"name": name, "arguments": arguments}}


def test_mock_context_and_tool_protocol() -> None:
    with ChatClient(call_limit=5) as client:
        question = {"role": "user", "content": "代号是什么？"}
        history = [{"role": "user", "content": "代号蓝鲸"}]
        assert message(client.complete([*history, question]))["content"] == "蓝鲸"
        assert message(client.complete([question]))["content"] == "没有提供代号。"
        assistant = message(client.complete([question], tools=[{}]))
        result = execute_tool(assistant["tool_calls"][0])
        assert result["content"] == '{"result": 42}'
        final = client.complete([question, assistant, result])
        assert final["choices"][0]["finish_reason"] == "stop"


def test_client_call_limit_and_secret_not_logged(capsys: pytest.CaptureFixture) -> None:
    with ChatClient(call_limit=1) as client:
        client.complete([{"role": "user", "content": "Hello"}])
        with pytest.raises(ExperimentError, match="次数上限"):
            client.complete([])
    assert "Bearer" not in capsys.readouterr().out
    assert client.http.is_closed


@pytest.mark.parametrize("status", [401, 403, 429, 500])
def test_http_errors_no_retry(status: int, capsys: pytest.CaptureFixture) -> None:
    with ChatClient(transport=httpx.MockTransport(lambda r: httpx.Response(status, text="secret-server-message"))) as client:
        with pytest.raises(ExperimentError, match=f"HTTP {status}"):
            client.complete([])
        assert client.calls == 1
    assert "secret-server-message" not in capsys.readouterr().out


def test_timeout_no_retry() -> None:
    def fail(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("secret-url", request=request)
    with ChatClient(transport=httpx.MockTransport(fail)) as client:
        with pytest.raises(ExperimentError, match="ReadTimeout"):
            client.complete([])
        assert client.calls == 1
    assert client.http.is_closed


@pytest.mark.parametrize("body", [[], {}, {"choices": []}, {"choices": [{"message": {"role": "user"}}]}])
def test_invalid_response(body: object) -> None:
    with ChatClient(transport=httpx.MockTransport(lambda r: httpx.Response(200, json=body))) as client:
        with pytest.raises(ExperimentError, match="无效"):
            client.complete([])


def test_oversized_response() -> None:
    with ChatClient(transport=httpx.MockTransport(lambda r: httpx.Response(200, content=b"x" * (MAX_BYTES + 1)))) as client:
        with pytest.raises(ExperimentError, match="大小上限"):
            client.complete([])


def test_cancel_closes_stream_and_client() -> None:
    with pytest.raises(KeyboardInterrupt):
        with ChatClient() as client:
            with client.response(client.payload([{"role": "user", "content": "Hello"}])) as response:
                raise KeyboardInterrupt
    assert response.is_closed
    assert client.http.is_closed


def test_stream_aggregation_timing_repeated_content_and_usage() -> None:
    timestamps = iter([11.5, 13.0])
    result = aggregate(lines(event(), event("哈"), event("哈"), event(finish="stop"),
                             {"choices": [], "usage": {"total_tokens": 4}}),
                       10, clock=lambda: next(timestamps))
    assert result == {"text": "哈哈", "finish_reason": "stop", "usage": {"total_tokens": 4},
                      "first_text_delta_s": 1.5, "total_s": 3.0}


@pytest.mark.parametrize("data", [
    lines(event("partial"), done=False),
    lines(event("partial")),
    lines(event(finish="stop"), event("late")),
    lines(event(finish="stop"), event(finish="stop")),
    ["data: not-json", ""],
    lines({"error": {"message": "fail"}}),
    lines({"choices": [{"index": 0, "delta": {"content": 42}}]}),
    lines({"choices": [{"index": 0, "delta": {"tool_calls": [{}]}}]}),
])
def test_stream_failure_not_success(data: list[str]) -> None:
    with pytest.raises(ExperimentError):
        aggregate(data, 0)


def test_sse_multiline_comments_crlf_normalized_by_httpx() -> None:
    assert list(sse_data([": keepalive", "event: message", 'data: {"choices":', "data: []}", ""])) == ['{"choices":\n[]}']
    with pytest.raises(ExperimentError, match="缺少空行"):
        list(sse_data(["data: [DONE]"]))


def test_empty_and_truncated_generation() -> None:
    empty = aggregate(lines(event(finish="stop")), 0, clock=lambda: 1)
    assert empty["first_text_delta_s"] is None
    limited = aggregate(lines(event("part", "length")), 0, clock=lambda: 1)
    assert limited["finish_reason"] == "length"


@pytest.mark.parametrize("name,args", [
    ("shell", '{"a":1,"b":2}'), ("add", "not json"), ("add", "[]"),
    ("add", '{"a":true,"b":2}'), ("add", '{"a":1.5,"b":2}'),
    ("add", '{"a":1000001,"b":2}'), ("add", '{"a":1}'),
    ("add", '{"a":1,"b":2,"command":"delete"}'), ("add", "x" * 1001),
])
def test_tool_rejects_untrusted_output(name: str, args: str) -> None:
    with pytest.raises(ExperimentError):
        execute_tool(call(name, args))


@pytest.mark.parametrize("value", [{}, [], {"type": "function", "id": "", "function": {}}])
def test_invalid_tool_envelope(value: object) -> None:
    with pytest.raises(ExperimentError):
        execute_tool(value)  # type: ignore[arg-type]


def test_template_fixtures_apply_actual_transformers_api() -> None:
    from transformers import PreTrainedTokenizerFast
    from tokenizers import Tokenizer
    from tokenizers.models import WordLevel
    from chat_template import MESSAGES, TEMPLATES
    rendered = []
    for template in TEMPLATES.values():
        tokenizer = PreTrainedTokenizerFast(tokenizer_object=Tokenizer(WordLevel({"[UNK]": 0}, unk_token="[UNK]")),
                                           unk_token="[UNK]", chat_template=template)
        output = tokenizer.apply_chat_template(MESSAGES, tokenize=False, add_generation_prompt=True)
        assert "Hello" in output and "Explain chat templates" in output
        assert "\n" in output
        rendered.append(output)
    assert rendered[0] != rendered[1]


def test_split_utf8_crlf_and_size_limit() -> None:
    from streaming import response_lines

    class Chunks(httpx.SyncByteStream):
        def __iter__(self):
            raw = "data: 你好\r\n\r\n".encode()
            for value in raw:
                yield bytes([value])

    response = httpx.Response(200, stream=Chunks())
    with closing(response):
        assert list(response_lines(response)) == ["data: 你好", ""]
    with closing(httpx.Response(200, content=b"x" * (MAX_BYTES + 1))) as response:
        with pytest.raises(ExperimentError, match="大小上限"):
            list(response_lines(response))


@pytest.mark.parametrize("base", ["http://api.example/v1", "https://user:pass@api.example/v1",
                                  "https://api.example/v1?key=secret", "https://api.example/v1#fragment"])
def test_online_rejects_unsafe_url(monkeypatch: pytest.MonkeyPatch, base: str) -> None:
    monkeypatch.setenv("LLM_BASE_URL", base)
    monkeypatch.setenv("LLM_API_KEY", "test-only-not-a-real-key")
    monkeypatch.setenv("LLM_MODEL", "test-model")
    with pytest.raises(ExperimentError, match="HTTPS"):
        ChatClient(online=True)


def test_redirect_is_not_followed() -> None:
    with ChatClient(transport=httpx.MockTransport(lambda r: httpx.Response(302, headers={"Location": "https://other.invalid"}))) as client:
        with pytest.raises(ExperimentError, match="HTTP 302"):
            client.complete([])
        assert client.calls == 1


def test_total_time_budget(monkeypatch: pytest.MonkeyPatch) -> None:
    import common
    response = httpx.Response(200, content=b"ok")
    response.extensions["lab_started"] = 0
    monkeypatch.setattr(common, "monotonic", lambda: 46)
    with closing(response), pytest.raises(ExperimentError, match="总时间预算"):
        list(common.bounded_bytes(response))


@pytest.fixture
def env_files(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[Path, Path]:
    import common
    local = tmp_path / "experiment.env"
    root = tmp_path / "repo.env"
    monkeypatch.setattr(common, "ENV_FILES", (local, root))
    # Never load real credentials or mutate the caller's environment in tests.
    monkeypatch.setattr(common.os, "environ", {})
    return local, root


def test_dotenv_priority_and_syntax(env_files: tuple[Path, Path], monkeypatch: pytest.MonkeyPatch) -> None:
    import common
    local, root = env_files
    root.write_text("LLM_MODEL=root-model\nLLM_BASE_URL=https://root.invalid/v1\nLLM_API_KEY=root-test-key\n", encoding="utf-8")
    local.write_text("# 教学配置\nexport LLM_MODEL='local-model'\nLLM_API_KEY=local-test-key # 注释\n", encoding="utf-8")
    monkeypatch.setenv("LLM_API_KEY", "shell-test-key")
    common.load_environment()
    assert common.os.environ["LLM_API_KEY"] == "shell-test-key"
    assert common.os.environ["LLM_MODEL"] == "local-model"
    assert common.os.environ["LLM_BASE_URL"] == "https://root.invalid/v1"


@pytest.mark.parametrize("source", ["local", "root", "missing"])
def test_dotenv_optional_files(env_files: tuple[Path, Path], source: str) -> None:
    import common
    local, root = env_files
    if source != "missing":
        (local if source == "local" else root).write_text("LLM_MODEL=test-model\n", encoding="utf-8")
    common.load_environment()
    assert common.os.environ.get("LLM_MODEL") == (None if source == "missing" else "test-model")


def test_entrypoint_loads_before_client_from_any_cwd(env_files: tuple[Path, Path], tmp_path: Path,
                                                     monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture) -> None:
    import common
    local, _ = env_files
    local.write_text('LLM_API_KEY="synthetic-test-key"\nLLM_MODEL=file-model\nLLM_BASE_URL=https://test.invalid/v1\n', encoding="utf-8")
    outside = tmp_path / "unrelated"
    outside.mkdir()
    monkeypatch.chdir(outside)
    def handler(request: httpx.Request) -> httpx.Response:
        assert str(request.url) == "https://test.invalid/v1/chat/completions"
        assert request.headers["authorization"] == "Bearer synthetic-test-key"
        assert json.loads(request.content)["model"] == "file-model"
        return httpx.Response(200, json=completion("ok"))
    def main() -> None:
        with ChatClient(online=True, transport=httpx.MockTransport(handler)) as client:
            client.complete([{"role": "user", "content": "Hello"}])
    common.run(main)
    assert "synthetic-test-key" not in capsys.readouterr().out


def test_dotenv_invalid_encoding_has_safe_error(env_files: tuple[Path, Path], capsys: pytest.CaptureFixture) -> None:
    import common
    local, _ = env_files
    local.write_bytes(b"LLM_API_KEY=synthetic-secret\xff")
    with pytest.raises(SystemExit, match="UTF-8") as error:
        common.run(lambda: pytest.fail("should stop before main"))
    assert "synthetic-secret" not in str(error.value)
    assert "synthetic-secret" not in capsys.readouterr().err
