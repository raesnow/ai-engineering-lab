# 最小 TypeScript 页面

验证 TypeScript 开发服务、单元测试、严格类型检查和生产构建能否运行。聊天依赖本机 8000 端口的[后端](../api/README.md)，请先启动。

## 环境与依赖

Node.js 22.12+、pnpm 11.24.0；准确依赖版本见 `pnpm-lock.yaml`。
TypeScript 负责严格类型检查，Vite 提供开发服务与构建，Vitest 运行测试。运行时使用 markdown-it 解析 Markdown，避免手写正则处理嵌套列表和跨块语法。@types/markdown-it 仅用于开发期类型检查。
当前无需组件框架，采用原生 DOM；后续有实际交互需求时再决定是否引入 React。
本模块 `.npmrc` 指向官方 npm 源，不修改全局配置。
`pnpm-workspace.yaml` 只允许 esbuild 的安装脚本，以完成构建工具初始化。

## 运行与验证

从仓库根目录执行：

```sh
cd apps/web
pnpm install --frozen-lockfile
pnpm dev
```

打开 `http://127.0.0.1:3000`，按[验收步骤](../../docs/specs/streaming-chat.md)体验流式聊天。
在 `apps/web` 执行：

```sh
pnpm test
pnpm typecheck
pnpm build
pnpm preview
```

测试覆盖跨块解码、事件校验、异常和提前断流；构建输出到 `dist`，preview 供本地预览。dev 和 preview 使用同一端口，请先停止其中一个再启动另一个。
端口通过脚本指定，端口占用时明确失败；前端无需配置密钥。右上角可选本地 Mock 或真实模型，刷新恢复 Mock。生成时切换被锁定，停止后可切换。真实模式下点击示例也会发送消息，可能产生费用。Ctrl+C 停止服务；`node_modules`、`dist` 是可重新生成的本地产物。

## 范围

单元测试在 Node 环境运行。Vite 代理 /api 到本地后端，页面只保留当前会话的展示记录。

## 实际验证（2026-12-02）

Darwin arm64，Node.js 22.23.2，pnpm 11.24.0；基于 `02a4caf` 工作区新增代码。
`pnpm install --frozen-lockfile`、`pnpm test`（3 个测试）、`pnpm typecheck`、`pnpm build` 均成功。
实际启动 `pnpm dev` 后，curl 请求首页和 `/src/main.ts` 均成功，脚本返回转换后的 JavaScript；服务随后停止。未执行浏览器视觉检查或 `pnpm preview`。
输入为固定字符串，无随机过程和外部数据。

## 流式聊天验证（2026-12-16）

Darwin arm64，基于 `18ae7b9` 工作区，沿用本地依赖。Vitest 14 项、类型检查、生产构建通过。Playwright 本机联调验证了加法结果 42、异常保留文本、停止增量、参数超限、重新发送和模拟 15 秒超时后恢复发送。未连接在线模型。

## Markdown 显示

用户消息和两种模式的助手回复均支持标题、粗体、斜体、删除线、列表、引用、表格、链接和代码块。发送给后端的仍是原始文本。工具和错误信息保持纯文本。仅允许 HTTP(S) 链接，原始 HTML 按文本显示，图片只显示说明。

在 Mock 模式粘贴以下内容发送，用户消息应出现标题、列表、粗体和行内代码。

```md
## 测试
- **增量**显示
- 行内代码 `print(42)`
```

2026-12-16 验证通过。Vitest 19 项、类型检查和构建成功。Playwright 在 375 像素视口用模拟流检查了跨块粗体、工具前后排版、长代码、表格、取消和异常保留，无需在线调用。
