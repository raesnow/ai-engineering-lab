# 最小 TypeScript 页面

验证 TypeScript 开发服务、单元测试、严格类型检查和生产构建能否运行。页面显示项目名称和问候语，独立于后端运行。

## 环境与依赖

Node.js 22.12+、pnpm 11.24.0；准确依赖版本见 `pnpm-lock.yaml`。
TypeScript 负责严格类型检查，Vite 提供开发服务与构建，Vitest 运行测试。所有依赖均为开发依赖，页面没有额外运行时库。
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

打开 `http://127.0.0.1:3000`，预期显示 `AI Engineering Lab` 和 `你好，TypeScript！`。
在 `apps/web` 执行：

```sh
pnpm test
pnpm typecheck
pnpm build
pnpm preview
```

测试覆盖正常名称、两端空白和空白名称；构建输出到 `dist`，preview 供本地预览。dev 和 preview 使用同一端口，请先停止其中一个再启动另一个。
端口通过脚本指定，端口占用时明确失败；无需环境变量、密钥或网络 API。Ctrl+C 停止服务；`node_modules`、`dist` 是可重新生成的本地产物。

## 范围

单元测试在 Node 环境运行，尚无浏览器端到端测试或前后端联调。后续随交互流程增加验证。

## 实际验证（2026-12-02）

Darwin arm64，Node.js 22.23.2，pnpm 11.24.0；基于 `02a4caf` 工作区新增代码。
`pnpm install --frozen-lockfile`、`pnpm test`（3 个测试）、`pnpm typecheck`、`pnpm build` 均成功。
实际启动 `pnpm dev` 后，curl 请求首页和 `/src/main.ts` 均成功，脚本返回转换后的 JavaScript；服务随后停止。未执行浏览器视觉检查或 `pnpm preview`。
输入为固定字符串，无随机过程和外部数据。
