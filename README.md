# AI Engineering Lab
以 Python 和 TypeScript 为主的 AI 全栈工程实验室。既研究大模型原理，也逐步实现可靠的 Agent 应用，不以打造商业框架为目标。

## 学习目标
- 理解模型调用、推理、工具执行、上下文管理与 RAG。
- 实现流式交互、工具状态展示、会话持久化和任务取消。
- 建立 AI 评测、安全、可观测性与可靠性实践。
- 掌握 AI 辅助全栈开发和自动验证。

## 建议技术栈
| 层级 | 技术 |
|---|---|
| 后端 | Python、FastAPI、uv |
| 前端 | TypeScript、React、Next.js、pnpm |
| 接口契约 | OpenAPI 或版本化事件 Schema |
| 测试 | pytest、Vitest、Playwright |

## 目录说明
- apps/api：后端服务与测试。
- apps/web：Agent 交互界面与测试。
- packages：按需抽取的 Runtime、模型网关及共享类型。
- experiments：独立 AI 原理与技术实验。
- evaluation：评测集、回归测试、评估报告。
- examples：示例场景。
- deploy：部署配置。
- docs：架构、Spec、ADR。

## 快速开始
环境：Python 3.11+、uv、Node.js 22.12+、pnpm 11（当前配置版本 11.24.0）。
当前实现为 FastAPI + Vite + 原生 TypeScript 流式聊天，联调时同时启动两个服务，默认 Mock 无需密钥或外部服务。建议技术栈中的 React、Next.js 暂未引入。

在仓库根目录打开终端，启动后端：

```sh
cd apps/api
uv sync --locked --group dev
uv run --locked uvicorn lab_api.main:app --app-dir src --host 127.0.0.1 --port 8000
```

访问 `http://127.0.0.1:8000/health`，预期返回 `{"status":"ok"}`；接口文档位于 `http://127.0.0.1:8000/docs`。

另开终端，从仓库根目录启动前端：

```sh
cd apps/web
pnpm install --frozen-lockfile
pnpm dev
```

访问 `http://127.0.0.1:3000`，点击示例观察增量回复。输入 `23 + 19` 查看工具调用，输入 `/error` 模拟异常，生成时点击「停止」取消。右上角可从本地 Mock 切换到真实模型。真实模式读取后端 `apps/api/.env`，仅发送当前轮消息，可能产生费用。详见[验收步骤](docs/specs/streaming-chat.md)。

验证命令（分别从仓库根目录执行）：

```sh
cd apps/api
uv run --locked pytest
```

```sh
cd apps/web
pnpm test
pnpm typecheck
pnpm build
```

配置和依赖用途见 [后端说明](apps/api/README.md)、[前端说明](apps/web/README.md)。依赖锁文件纳入版本管理，本地环境和构建产物忽略。停止服务使用 Ctrl+C；聊天服务不读取根目录 `.env`。

## 实验入口

- [01 · LLM API](experiments/01-llm-api/README.md)：基础调用、多轮对话、Chat Template、SSE 流式输出、工具调用；默认离线 mock。

## 工程原则
复用成熟组件，避免过早微服务化；验证 AI 生成的代码；将权限、取消、评测、安全和可观测性纳入设计。所有实验只使用公开或模拟数据。
