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
先初始化 apps/api、apps/web 和 experiments，其他目录随需求增加。各模块可运行后再补充依赖安装、启动与测试命令。使用 .env.example 声明所需配置，实际密钥只保存在本地。新建 ai-engineering-lab 仓库，按上述目录逐步初始化。若本地仍有旧实验代码，先检查 Git 状态及备份，再按需复用。

## 工程原则
复用成熟组件，避免过早微服务化；验证 AI 生成的代码；将权限、取消、评测、安全和可观测性纳入设计。所有实验只使用公开或模拟数据。
