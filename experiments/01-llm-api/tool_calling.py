"""实验五：只允许执行无副作用的本地加法，最多两次模型请求。"""
from __future__ import annotations

import json

from common import ChatClient, ExperimentError, JSON, message, parser, run, show

TOOLS: list[JSON] = [{"type": "function", "function": {
    "name": "add", "description": "将两个绝对值不超过 1000000 的整数相加，无副作用。",
    "parameters": {"type": "object", "properties": {
        "a": {"type": "integer", "minimum": -1000000, "maximum": 1000000},
        "b": {"type": "integer", "minimum": -1000000, "maximum": 1000000}},
        "required": ["a", "b"], "additionalProperties": False}}}]


def execute_tool(call: JSON) -> JSON:
    # Fail closed: model output is data, never Python source, a path or a command.
    if not isinstance(call, dict) or call.get("type") != "function":
        raise ExperimentError("拒绝：不是 function 调用")
    call_id = call.get("id")
    function = call.get("function")
    if not isinstance(call_id, str) or not call_id or len(call_id) > 200:
        raise ExperimentError("无效 tool_call_id")
    if not isinstance(function, dict) or function.get("name") != "add":
        raise ExperimentError("权限拒绝：工具不在白名单")
    raw = function.get("arguments")
    if not isinstance(raw, str) or len(raw) > 1000:
        raise ExperimentError("工具参数过长或类型不符")
    try:
        args = json.loads(raw)
    except ValueError:
        raise ExperimentError("工具参数不是合法 JSON") from None
    if not isinstance(args, dict) or set(args) != {"a", "b"}:
        raise ExperimentError("工具参数必须且仅包含 a、b")
    if any(type(value) is not int or abs(value) > 1_000_000 for value in args.values()):
        raise ExperimentError("工具参数必须是范围内的整数")
    return {"role": "tool", "tool_call_id": call_id,
            "content": json.dumps({"result": args["a"] + args["b"]})}


def main() -> None:
    args = parser(__doc__).parse_args()
    with ChatClient(args.online, call_limit=2) as client:
        messages: list[JSON] = [{"role": "user", "content": "请调用 add 计算 19 + 23，再告诉我结果。"}]
        first = client.complete(messages, tools=TOOLS, tool_choice="auto", parallel_tool_calls=False)
        assistant = message(first)
        calls = assistant.get("tool_calls")
        if first["choices"][0]["finish_reason"] != "tool_calls" or not isinstance(calls, list) or len(calls) != 1:
            raise ExperimentError("预期恰好一次工具调用；停止，避免自动循环")
        result = execute_tool(calls[0])
        show("本地工具结果", result)
        messages.extend([assistant, result])
        final = client.complete(messages)
        if final["choices"][0]["finish_reason"] != "stop" or message(final).get("tool_calls"):
            raise ExperimentError("最终回答未正常结束；不会继续调用")
        show("最终回答", message(final)["content"])


if __name__ == "__main__":
    run(main)
