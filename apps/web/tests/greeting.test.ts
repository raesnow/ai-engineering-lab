import { describe, expect, it } from "vitest";
import { greeting } from "../src/greeting";

describe("greeting", () => {
  it("greets the supplied name", () => {
    expect(greeting("TypeScript")).toBe("你好，TypeScript！");
  });

  it("trims surrounding whitespace", () => {
    expect(greeting("  Python  ")).toBe("你好，Python！");
  });

  it("uses a default for a blank name", () => {
    expect(greeting("   ")).toBe("你好，世界！");
  });
});
