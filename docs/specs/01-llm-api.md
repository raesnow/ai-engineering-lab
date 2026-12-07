# 01 LLM API 实验需求

来源：用户提供的五项实验截图（2026-12-07）。实现目录：`experiments/01-llm-api`。

## 范围与验收

1. `basic_completion.py`：使用 httpx 直接调用 OpenAI Compatible Chat Completions，打印请求体与完整响应，观察 usage、choices、finish_reason；不打印密钥。
2. `multi_turn.py`：相同追问分别带历史和不带历史，输出对照；最多三次请求。
3. `chat_template.py`：对相同 messages 调用 apply_chat_template；支持 Qwen / TinyLlama 两个模型家族的真实 Tokenizer，另设明确标识的离线教学 fixture。真实模式不加载权重或远程代码。
4. `streaming.py`：打印原始 SSE 行，聚合文本 Delta，记录首个非空文本 Delta 延迟和总耗时；保留 usage 和结束原因，流中断不得报成功。
5. `tool_calling.py`：通过一次无副作用本地整数加法，演示模型请求、白名单校验、执行、tool_call_id 回传和最终回答；最多两次模型请求。

## 约束

- 默认离线 mock，真实 API 必须显式 `--online`，下载 Tokenizer 必须显式 `--real --download`。
- 五个脚本自动读取实验目录与仓库根目录的 `.env`，优先级为已有环境变量 > 实验目录文件 > 仓库根目录文件；文件缺失允许继续，加载不触发在线请求。
- 独立 pyproject.toml 与 uv.lock；中文 README 提供配置、运行、观察、限制和清理方法。
- 不重试、不自动循环；限制 token、调用次数、超时和输出大小。工具只执行固定白名单纯函数。
- pytest 不依赖真实模型服务或凭证，检查正常流程、超时、流中断、取消、重复内容/结束、工具失败与权限拒绝。
- 不涉及前后端事件或跨模块设计，不修改 apps 和共享契约。
