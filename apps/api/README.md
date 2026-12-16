# 最小 Python 后端

验证 Python 依赖安装、HTTP 服务和本地接口测试能否运行。提供 `GET /health` 和 `POST /api/chat`。

## 环境与依赖

Python 3.11+、uv；准确依赖版本见 `uv.lock`。
FastAPI 提供路由与接口文档，uvicorn 运行 ASGI 服务；pytest 运行测试，httpx 从测试依赖提升为运行依赖，支持异步流式 HTTP 与离线 MockTransport。python-dotenv 解析后端配置，避免自己处理引号和注释。
标准库 HTTP 服务也能实现这个接口，选用 FastAPI 为后续 API 实验提供最小基础，暂不添加数据库或模型 SDK。

## 运行与验证

从仓库根目录执行：

```sh
cd apps/api
uv sync --locked --group dev
uv run --locked uvicorn lab_api.main:app --app-dir src --host 127.0.0.1 --port 8000
```

另开终端验证 `curl http://127.0.0.1:8000/health`。
在 `apps/api` 运行 `uv run --locked pytest`，覆盖健康检查、未知路由、流式响应、参数校验、工具、异常和取消。
测试不启动监听端口，不使用真实凭证或在线模型。
仅真实模式读取本模块 `.env`。Ctrl+C 停止服务；需要重新安装时可手动删除本模块生成的 `.venv`、`.pytest_cache`。

## 范围

默认本地 Mock。接口没有鉴权，请只绑定回环地址，避免其他人使用你的额度。观察[事件协议](../../docs/adr/streaming-chat.md)可在另一个终端执行

```sh
curl -N -H 'Content-Type: application/json' -d '{"message":"23 + 19"}' http://127.0.0.1:8000/api/chat
```

## 实际验证（2026-12-02）

Darwin arm64，Python 3.13.3，uv 0.7.10；基于 `02a4caf` 工作区新增代码。
锁定安装成功；使用 `.venv/bin/python -m pytest`，2 个测试通过。
使用 `.venv/bin/python -m uvicorn lab_api.main:app --app-dir src --host 127.0.0.1 --port 8000` 启动后，curl 请求健康检查返回 `{"status":"ok"}`，服务随后停止。
Starlette TestClient 对 httpx 给出弃用提示，目前测试通过；后续更新测试客户端时需复核兼容性。
输入为本地固定请求，无随机过程和模型调用。

## 流式聊天验证（2026-12-16）

Darwin arm64，Python 3.13.3，基于 `18ae7b9` 工作区。使用 `.venv/bin/python -m pytest -q`，12 项通过，仍有 Starlette TestClient 的 httpx 弃用提示。输入为固定模拟消息，无随机过程。

## 真实模型

沿用 experiments/01-llm-api 的 OpenAI 兼容 Chat Completions 配置。若本模块尚无 .env，可在仓库根目录执行下列命令。已有配置时无需重复复制。

```sh
(umask 077 && cp -n experiments/01-llm-api/.env apps/api/.env)
```

也可按 [.env.example](.env.example) 设置 LLM_API_KEY、LLM_MODEL 和 LLM_BASE_URL。地址应为 HTTPS API 基址，后端自动追加 /chat/completions。进程环境变量优先于后端 .env，文件每次在线请求时读取，复制后与实验配置互相独立。

网页选择「真实模型」后发送，或向 /api/chat 提交 `{"mode":"online","message":"你好"}`。这会外发当前消息并可能收费。普通聊天仅调用一次。带有独立单词 add 或数字加法表达式时向模型提供 add 工具，模型选择调用后会再请求一次生成最终回答。每次最多 1024 个输出 token，无自动重试。不要输入密钥或敏感数据。

2026-12-16 在 Darwin arm64、Python 3.13.3 上用离线 HTTP 测试替身验证，后端 26 项通过。未调用真实供应商，密钥有效性、模型能力与费用待在线确认。
