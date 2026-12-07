# 01 · LLM API 五个小实验

## 问题与假设

按截图实现五个独立脚本，用最小 HTTP 请求观察传统 Chat Completions API。

| 实验 | 脚本 | 假设与预期 | 建议用时 |
| --- | --- | --- | --- |
| 基础调用 | `basic_completion.py` | 完整响应包含 choices、finish_reason，通常有 usage | 15 min |
| 多轮对话 | `multi_turn.py` | 服务端不会凭空保存当前请求未提供的历史；携带历史能提供代号线索 | 10 min |
| Chat Template | `chat_template.py` | 相同 messages 在不同模板下序列化不同 | 20 min |
| Streaming | `streaming.py` | SSE 的非空文本 Delta 可以顺序拼接，结束与 usage 是独立信息 | 20 min |
| Tool Calling（选做） | `tool_calling.py` | 模型提出调用，由本地校验、执行、回传，第二次请求才生成最终回答 | 25 min |

默认 mock 是确定性的协议演示，不代表真实模型能力；必须实验约 65 分钟，全部约 90 分钟，不含环境安装。

## 环境与依赖

- 日期：2026-12-07；验证环境：macOS / Darwin arm64、Python 3.13.3；要求 Python 3.11+、uv。
- 起始代码版本：`622d600`；本次新增代码尚未提交。精确依赖和平台分支见同目录 `uv.lock`。
- `httpx`：直接发送 HTTP、读取 SSE、使用 MockTransport；不用 OpenAI SDK，便于看到原始协议。`requests` 可替代同步 HTTP，但这里不重复引入。
- `python-dotenv`：解析 `.env` 的引号、注释与 export 语法，避免手写解析器；也可用 `uv --env-file` 注入，但自动加载使直接运行 Python 时也生效。
- 可选 `transformers` 与 `jinja2`：真实 `apply_chat_template` API；不安装 PyTorch，不下载模型权重。手拼字符串可说明格式，但不能验证 Tokenizer 的模板行为。
- `pytest`：开发依赖。API 测试没有网络请求、真实密钥或在线费用。
- 输入都是代码中的公开教学文本；每个对话 1–5 条消息，`max_tokens=128`。mock 不使用随机数；在线未设 seed，不能假设确定性。

## 运行步骤

从仓库根目录进入实验目录。五个脚本启动时自动读取实验目录与仓库根目录的 `.env`，路径相对于脚本位置定位，不受运行目录影响。优先级：**已有环境变量 > 实验目录 `.env` > 仓库根目录 `.env`**；缺失文件不报错，不覆盖已有值（包括空字符串）。配置加载本身不会启用在线调用。

```sh
cd experiments/01-llm-api
uv sync --locked --extra templates --group dev
uv run --locked python basic_completion.py
uv run --locked python multi_turn.py
uv run --locked python chat_template.py
uv run --locked python streaming.py
uv run --locked python tool_calling.py
uv run --locked pytest
```

只做 API 实验可不装模板 extra：`uv sync --locked --group dev`；此时不运行模板脚本，测试中排除模板检查：`uv run --locked pytest -k 'not template'`。

### 使用真实 Tokenizer

默认教学模式构造两个微型 Tokenizer，调用真正的 `apply_chat_template`，比较 ChatML 风格与 role tags 风格。它们是合成 fixture，**不是两种真实模型 Tokenizer 的实测**，不应据此比较词表、token 数或模型质量。

截图要求的两种真实模型使用固定的 Qwen 与 TinyLlama Tokenizer：

```sh
# 缓存已有文件时完全离线；缺失会明确失败
uv run --locked python chat_template.py --real
# 自行决定下载后再执行，仅拉 Tokenizer 配置和词表
uv run --locked python chat_template.py --real --download
```

真实模式禁用远程代码；不加载模型。Hub 默认缓存位于用户 Hugging Face 缓存；可通过 `HF_HOME` 指定本机隔离目录。脚本输出相同 messages、模板结果和 repr，保留换行与控制标记。模型仓库未固定 revision，复现实测时还需记录实际 Hub commit。下载不是 API 模型调用，但需要网络和磁盘空间。

### 使用真实兼容 API（可能收费）

检查服务商支持 Chat Completions、`max_tokens`、流式 usage 和 function tools。确认目标、模型与费用后，在实验目录 `.env` 中填写（可参考 `.env.example`，不要提交真实密钥）：

```dotenv
LLM_API_KEY=你的密钥
LLM_MODEL=你的模型标识
LLM_BASE_URL=https://你的服务地址/v1
```

然后在实验目录执行，无需额外 `--env-file`：

```sh
uv run --locked python basic_completion.py --online
# 其他 API 脚本同样显式添加 --online
```

仍可通过 shell 的 export 覆盖 `.env`。如果配置没有更新，检查 shell 是否已设置同名变量；已有空值也会保留。读取配置使用 UTF-8，读取失败会停止并显示不含配置值的错误。

代码不会自动连接或调用真实 API。URL 必须是 HTTPS，无内嵌凭证；只请求配置的 origin，不跟随重定向、不读取环境代理。不要使用真实业务或个人信息替换教学文本：实验会打印完整请求 body、响应和原始 SSE；Authorization 不打印，HTTP 错误体省略。

单次运行请求上限：基础/流式 1 次、多轮 3 次、工具 2 次；自动重试次数为 0。每次请求最多生成 128 tokens，读取超时 15 秒，逐 chunk 检查 45 秒总预算（并非硬实时截止）；解码后响应限制 1 MB。Ctrl+C 中止并关闭资源，无自动续传。服务端实际计费取决于供应商，代码没有货币额度拦截；需在服务端设置费用限制。`usage` 和耗时会输出，但不计算未知价格。

这是一组机制实验，不是在线评测框架；若做在线评测，另行固定数据集、prompt 版本、模型 revision、参数、调用/费用上限，并记录输入输出 token、价格、总费用与延迟。不要用本地 mock 的 token 与延迟估算真实成本。

## 观察与结论

实际验证：50 项 pytest 检查全部通过（1.52 秒），包括 `.env` 优先级、可选文件、从其他目录启动、编码错误与密钥不输出；五个脚本均已以默认离线方式运行，退出码均为 0。初次取消测试因空消息输入失败，修正为合法教学请求后通过；分块测试曾误用 Response 上下文接口，改为显式 closing 后通过。观察到：多轮对照输出“蓝鲸”与“没有提供代号”；流式拼接“你好，世界！”，含 stop、usage 和延迟；工具结果 42，携带 assistant.tool_calls 和对应 tool_call_id 回传。

注意：流式 `first_text_delta_s` 从发起请求前计时，到第一个非空 content；一次 Delta 可能包含多个 token，因此它只是 TTFT 的近似。原始 SSE 打印也会影响耗时，不是性能基准。usage 可以缺失；finish_reason 为 length/content_filter 时保留该状态，不能视为完整答案。未收到 `[DONE]`、异常 JSON、重复终止事件、结束后的文本均失败，不静默宣称成功。

普通 content 没有可靠唯一事件 ID，不能按内容去重；相邻“哈”“哈”必须保留。completion id 在多个 chunk 中相同，也不能用于去重。此实验不实现 SSE 重连或重放；只支持单 choice 文本和 LF/CRLF，不处理流式工具调用。

工具只允许固定整数加法，校验名称、调用 ID、参数键、类型、范围和大小；禁用 eval、shell、文件写入、网络工具与任意函数查找。异常调用停止，不循环重试；工具示例最多一次调用。普通回答的 length/content_filter 会在完整响应中显示，工具最终回答则要求 stop。

在线 API 与真实 Hub Tokenizer 对比未在本次验证中执行，避免自动使用凭证、网络下载模型资产或产生模型费用。兼容服务对参数的支持可能不同；真实回答也可能拒绝工具调用或不按预期回忆代号，这些都应作为观察记录，而非改写为成功。

## 清理

Ctrl+C 退出即可，无后台进程。需要清理时仅删除本实验生成的 `.venv`、`.pytest_cache`、`__pycache__` 和自行指定的 tokenizer 缓存；不要删除共享缓存或锁文件。生成物已由仓库 `.gitignore` 排除。