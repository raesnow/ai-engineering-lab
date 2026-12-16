import { expect, it } from "vitest";
import { renderMarkdown } from "../src/markdown";

it("renders block and inline syntax including tables", () => {
  const html = renderMarkdown([
    "## 示例", "", "**粗体** *斜体* ~~删除~~ `code`", "下一行", "",
    "> 引用", "", "- 项目", "", "|列|", "|---|", "|值|",
  ].join("\n"));
  for (const tag of ["h2", "strong", "em", "s", "code", "br", "blockquote", "li", "table", "td"]) {
    expect(html).toContain(`<${tag}>`);
  }
});

it("keeps unfinished and completed fenced code literal", () => {
  for (const end of ["", "\n~~~"]) {
    const html = renderMarkdown("~~~html\n<div>**text**</div>" + end);
    expect(html).toContain('<pre><code class="language-html">');
    expect(html).toContain("&lt;div&gt;**text**&lt;/div&gt;");
  }
});

it("escapes raw HTML and renders image descriptions without fetching", () => {
  const html = renderMarkdown('<img src=x>\n\n![说明 <b>](https://example.org/a.png)');
  expect(html).not.toContain("<img");
  expect(html).toContain("&lt;img");
  expect(html).toContain("说明 &lt;b&gt;");
  expect(html).not.toContain("example.org");
});

it("only permits explicit HTTP(S) links", () => {
  const html = renderMarkdown("[示例](https://example.org)");
  expect(html).toContain('href="https://example.org"');
  expect(html).toContain('rel="noopener noreferrer"');
  for (const url of ["javascript:alert(1)", "data:text/html,hello", "//example.org", "/api/chat"]) {
    expect(renderMarkdown(`[链接](${url})`)).not.toContain("<a ");
  }
});
