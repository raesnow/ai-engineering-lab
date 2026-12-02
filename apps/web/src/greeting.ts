export function greeting(name: string): string {
  return `你好，${name.trim() || "世界"}！`;
}
