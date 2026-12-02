# 初始化说明

根 README 原样取自 Notion 项目页：
https://app.notion.com/p/42aa872bb7518169b610eba4635b7ea8?pvs=204

本次只创建目录、中文文档和最小配置；没有实现服务或算法，没有安装依赖、运行模型、创建 Git 仓库、提交或推送。
空目录用 .gitkeep 占位；新增实际文件后可以删除对应占位文件。不得把目录骨架视为功能已完成。
实验记录参考 experiment-record.md。
根 .env.example 只是模板，不自动加载；依赖锁文件应在首次实际解析后生成并提交。

## 当前状态（2026-12-02）
- 后端：已添加 FastAPI `/health`、pytest 测试与 `uv.lock`，安装使用 `uv sync --locked --group dev`。
- 前端：已添加 Vite + 原生 TypeScript 页面、Vitest、严格类型检查与 pnpm 锁文件；安装使用 `pnpm install --frozen-lockfile`。暂未引入 React/Next.js。
- 具体运行与验证命令见根 README 和各模块 README；上文记录的是最初目录初始化时的状态。
- packages、evaluation、deploy 与 workflows 均为目录占位，尚无运行或部署流程。
