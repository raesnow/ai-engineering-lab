# 初始化说明

根 README 原样取自 Notion 项目页：
https://app.notion.com/p/42aa872bb7518169b610eba4635b7ea8?pvs=204

本次只创建目录、中文文档和最小配置；没有实现服务或算法，没有安装依赖、运行模型、创建 Git 仓库、提交或推送。
空目录用 .gitkeep 占位；新增实际文件后可以删除对应占位文件。不得把目录骨架视为功能已完成。
实验记录参考 experiment-record.md。
根 .env.example 只是模板，不自动加载；依赖锁文件应在首次实际解析后生成并提交。

## 后续启用
- 后端：进入 apps/api 后使用 `uv sync --group dev`；添加实际代码和测试后使用 `uv run pytest`。当前无测试，不能报告测试通过。
- 前端：apps/web/package.json 仅声明私有包；尚未选择或安装 React/Next.js，也未添加 src 代码、TypeScript 配置与启动/测试脚本。首次实现时再添加依赖、pnpm 版本和锁文件。
- packages、evaluation、deploy 与 workflows 均为目录占位，尚无运行或部署流程。
