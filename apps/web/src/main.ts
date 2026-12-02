import { greeting } from "./greeting";

const app = document.querySelector<HTMLElement>("#app");
if (!app) {
  throw new Error("页面缺少 #app 挂载点");
}

const title = document.createElement("h1");
title.textContent = "AI Engineering Lab";
const message = document.createElement("p");
message.textContent = greeting("TypeScript");
app.append(title, message);
