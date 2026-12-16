import "./style.css";
import { renderMarkdown } from "./markdown";
import { readChat } from "./stream";

const form = document.querySelector("form")!;
const input = document.querySelector("textarea")!;
const send = document.querySelector<HTMLButtonElement>("#send")!;
const history = document.querySelector<HTMLElement>("#history")!;
const main = document.querySelector("main")!;
const mode = document.querySelector<HTMLSelectElement>("#mode")!;
const notice = document.querySelector<HTMLElement>("#notice")!;
const addition = document.querySelector<HTMLButtonElement>("#addition")!;

function updateMode() {
  const online = mode.value === "online";
  notice.textContent = online
    ? "当前消息将发送给模型服务商，可能产生费用 · 每轮最多两次调用"
    : "本地模拟回复 · 仅发送当前消息";
  document.getElementById("failure")!.hidden = online;
  addition.dataset.message = online ? "请调用 add 计算 23 + 19" : "23 + 19";
  for (const element of [mode, notice, document.getElementById("examples")!]) {
    element.classList.toggle("online", online);
  }
}

mode.value = "mock";
mode.addEventListener("change", updateMode);
updateMode();

let active: AbortController | undefined;

function updateButton() {
  mode.disabled = !!active;
  send.disabled = !active && !input.value.trim();
  send.textContent = active ? "停止 ■" : "发送 ↑";
  send.classList.toggle("stop", !!active);
}

function append(parent: HTMLElement, className: string, text = "") {
  const element = document.createElement("div");
  element.className = className;
  element.textContent = text;
  parent.append(element);
  return element;
}

async function submit(message: string) {
  if (!message || active) return;
  const online = mode.value === "online";
  const controller = new AbortController();
  active = controller;
  input.value = "";
  updateButton();
  document.getElementById("welcome")!.hidden = true;
  append(history, "user markdown").innerHTML = renderMarkdown(message);
  const reply = append(history, "reply");
  append(reply, "label", online ? "真实模型" : "模拟助手");
  let text = append(reply, "text markdown");
  let source = "";
  let frame: number | undefined;

  // Markdown delimiters can span chunks. Reparse only the current text block.
  function flush() {
    if (frame === undefined) return;
    cancelAnimationFrame(frame);
    frame = undefined;
    const follow = main.scrollHeight - main.scrollTop - main.clientHeight < 60;
    text.innerHTML = renderMarkdown(source);
    if (follow) main.scrollTop = main.scrollHeight;
  }

  let tool: HTMLElement | undefined;
  const status = append(history, "status", "正在连接…");
  status.setAttribute("role", "status");
  main.scrollTop = main.scrollHeight;

  const timeout = window.setTimeout(() => controller.abort("timeout"), online ? 65000 : 15000);
  try {
    const response = await fetch("/api/chat", {
      method: "POST",
      body: JSON.stringify({ message, mode: online ? "online" : "mock" }),
      headers: { "Content-Type": "application/json" },
      signal: controller.signal,
    });
    await readChat(response, (event) => {
      controller.signal.throwIfAborted();
      const follow = main.scrollHeight - main.scrollTop - main.clientHeight < 60;
      switch (event.type) {
        case "delta":
          source += event.text;
          frame ??= requestAnimationFrame(flush);
          status.textContent = "正在生成…";
          break;
        case "tool_call":
          flush();
          tool = append(reply, "tool", `add(${event.a}, ${event.b})`);
          status.textContent = "正在调用工具…";
          break;
        case "tool_result":
          tool!.append(` → ${event.result}`);
          flush();
          source = "";
          text = append(reply, "text markdown");
          status.textContent = "正在生成…";
          break;
      }
      if (follow) main.scrollTop = main.scrollHeight;
    });
    controller.signal.throwIfAborted();
    status.textContent = "已完成";
  } catch (error) {
    if (controller.signal.reason === "stop") {
      status.textContent = "已停止";
    } else {
      status.classList.add("error");
      status.textContent = controller.signal.reason === "timeout" ? "请求超时，请重新发送。"
        : error instanceof TypeError ? "连接失败，请检查本地服务。"
        : error instanceof Error ? error.message : "生成失败，请重试。";
    }
  } finally {
    flush();
    clearTimeout(timeout);
    active = undefined;
    updateButton();
  }
}

form.addEventListener("submit", (event) => {
  event.preventDefault();
  if (active) active.abort("stop");
  else void submit(input.value.trim());
});
input.addEventListener("input", updateButton);
input.addEventListener("keydown", (event) => {
  if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
    event.preventDefault();
    if (!active) form.requestSubmit();
  }
});
document.querySelectorAll<HTMLButtonElement>("[data-message]").forEach((button) => {
  button.onclick = () => void submit(button.dataset.message!);
});
