# 最小 Python 后端

验证 Python 依赖安装、HTTP 服务和本地接口测试能否运行。仅提供 `GET /health`，预期返回 HTTP 200 和 `{"status":"ok"}`，其他路径返回 404。

## 环境与依赖

Python 3.11+、uv；准确依赖版本见 `uv.lock`。
FastAPI 提供路由与接口文档，uvicorn 运行 ASGI 服务；pytest 运行测试，httpx 支持 TestClient 的内存请求。
标准库 HTTP 服务也能实现这个接口，选用 FastAPI 为后续 API 实验提供最小基础，暂不添加数据库或模型 SDK。

## 运行与验证

从仓库根目录执行：

```sh
cd apps/api
uv sync --locked --group dev
uv run --locked uvicorn lab_api.main:app --app-dir src --host 127.0.0.1 --port 8000
```

另开终端验证 `curl http://127.0.0.1:8000/health`。
在 `apps/api` 运行 `uv run --locked pytest`，覆盖健康检查和未知路由。
测试不启动监听端口，不使用真实凭证或在线模型。
启动参数直接通过命令行配置，不自动读取 `.env`。Ctrl+C 停止服务；需要重新安装时可手动删除本模块生成的 `.venv`、`.pytest_cache`。

## 范围

这是启动冒烟测试，不涉及模型行为、超时重试、鉴权或事件协议。后续按具体实验增加功能和对应验证。

## 实际验证（2026-12-02）

Darwin arm64，Python 3.13.3，uv 0.7.10；基于 `02a4caf` 工作区新增代码。
锁定安装成功；使用 `.venv/bin/python -m pytest`，2 个测试通过。
使用 `.venv/bin/python -m uvicorn lab_api.main:app --app-dir src --host 127.0.0.1 --port 8000` 启动后，curl 请求健康检查返回 `{"status":"ok"}`，服务随后停止。
Starlette TestClient 对 httpx 给出弃用提示，目前测试通过；后续更新测试客户端时需复核兼容性。
输入为本地固定请求，无随机过程和模型调用。
