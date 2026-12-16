type ChatEvent =
  | { type: "delta"; text: string }
  | { type: "tool_call"; name: "add"; a: number; b: number }
  | { type: "tool_result"; result: number }
  | { type: "error"; message: string }
  | { type: "done" };

function integer(value: unknown): value is number {
  return typeof value === "number" && Number.isSafeInteger(value);
}

function parse(line: string, seq: number): ChatEvent {
  let data: unknown;
  try {
    data = JSON.parse(line);
  } catch {
    throw new Error("无法解析响应。");
  }
  if (!data || typeof data !== "object" || !("v" in data) || data.v !== 1 ||
      !("seq" in data) || data.seq !== seq || !("type" in data)) {
    throw new Error("事件版本或顺序错误。");
  }
  const { type } = data;
  switch (type) {
    case "delta":
      if ("text" in data && typeof data.text === "string") return { type, text: data.text };
      break;
    case "tool_call":
      if ("name" in data && data.name === "add" &&
          "a" in data && integer(data.a) && "b" in data && integer(data.b)) {
        return { type, name: data.name, a: data.a, b: data.b };
      }
      break;
    case "tool_result":
      if ("result" in data && integer(data.result)) return { type, result: data.result };
      break;
    case "error":
      if ("message" in data && typeof data.message === "string" && data.message) {
        return { type, message: data.message };
      }
      break;
    case "done":
      return { type };
  }
  throw new Error("无效的聊天事件。");
}

export async function readChat(
  response: Response,
  onEvent: (event: Exclude<ChatEvent, { type: "done" | "error" }>) => void,
): Promise<void> {
  if (!response.ok) throw new Error(`请求失败（HTTP ${response.status}）。`);
  if (!response.body) throw new Error("响应为空。");
  const reader = response.body.pipeThrough(new TextDecoderStream("utf-8", { fatal: true })).getReader();
  let buffer = "";
  let seq = 0;
  let tool: "idle" | "running" | "finished" = "idle";
  try {
    while (true) {
      const { value, done } = await reader.read();
      if (done) throw new Error("连接提前中断，请重新发送。");
      buffer += value;
      let end: number;
      while ((end = buffer.indexOf("\n")) >= 0) {
        if (end > 8192 || seq >= 4096) throw new Error("响应过长。");
        const event = parse(buffer.slice(0, end), seq++);
        buffer = buffer.slice(end + 1);
        if (event.type === "error") throw new Error(event.message);
        if (event.type === "tool_call" && tool !== "idle" ||
            event.type === "tool_result" && tool !== "running" ||
            event.type === "done" && tool === "running") {
          throw new Error("工具事件顺序错误。");
        }
        if (event.type === "done") return;
        if (event.type === "tool_call") tool = "running";
        if (event.type === "tool_result") tool = "finished";
        onEvent(event);
      }
      if (buffer.length > 8192) throw new Error("响应过长。");
    }
  } finally {
    await reader.cancel().catch(() => {});
    reader.releaseLock();
  }
}
