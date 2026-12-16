import { expect, it, vi } from "vitest";
import { readChat } from "../src/stream";

function line(seq: number, type: string, fields: Record<string, unknown> = {}) {
  return JSON.stringify({ v: 1, seq, type, ...fields }) + "\n";
}

const delta = line(0, "delta", { text: "你好" });
const call = line(1, "tool_call", { name: "add", a: 2, b: 3 });

it("decodes split UTF-8 and coalesced events in order", async () => {
  const bytes = new TextEncoder().encode(delta + call + line(2, "tool_result", { result: 5 }) + line(3, "done"));
  const response = new Response(new ReadableStream({
    start(controller) {
      const split = bytes.findIndex(byte => byte > 127) + 1;
      controller.enqueue(bytes.slice(0, split));
      controller.enqueue(bytes.slice(split));
      controller.close();
    },
  }));
  const receive = vi.fn();
  await readChat(response, receive);
  expect(receive.mock.calls).toEqual([
    [{ type: "delta", text: "你好" }],
    [{ type: "tool_call", name: "add", a: 2, b: 3 }],
    [{ type: "tool_result", result: 5 }],
  ]);
});

it.each([
  [delta, "提前中断"],
  [delta + delta, "顺序"],
  [line(0, "done", { v: 2 }), "版本"],
  [line(0, "delta", { text: 1 }), "无效"],
  [delta + call + line(2, "done"), "工具"],
  [line(0, "tool_result", { result: 4 }), "工具"],
  [line(0, "tool_call", { name: "exec", a: 1, b: 2 }), "无效"],
  ["bad\n", "解析"],
  [delta + line(1, "error", { message: "模拟失败" }), "模拟失败"],
])("rejects invalid or failed response %s", async (body, reason) => {
  await expect(readChat(new Response(body), vi.fn())).rejects.toThrow(reason);
});

it("reports HTTP errors", async () => {
  await expect(readChat(new Response(null, { status: 503 }), vi.fn())).rejects.toThrow("503");
});

it("accepts longer online streams without dropping repeated tokens", async () => {
  const receive = vi.fn();
  const body = Array.from({ length: 1024 }, (_, i) => line(i, "delta", { text: "哈" })).join("");
  await readChat(new Response(body + line(1024, "done")), receive);
  expect(receive).toHaveBeenCalledTimes(1024);
});
