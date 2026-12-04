import { readdirSync, readFileSync, statSync } from "node:fs";
import { join, relative } from "node:path";
import { describe, expect, it } from "vitest";

// NN-2: CSS logical properties only. A physical property is a bug that only shows in
// Arabic, so it is caught here rather than by the client.
const ROOT = join(__dirname, "..");
const SCANNED = ["app", "src"];
const PHYSICAL = [
  /\b(?:margin|padding|border|inset)-(?:left|right)\b/,
  /(?:^|[\s;{])(?:left|right)\s*:/,
  /text-align\s*:\s*(?:left|right)\b/,
  /float\s*:\s*(?:left|right)\b/,
  /\b(?:ml|mr|pl|pr|left|right)-(?:\d|auto|px|\[)/, // Tailwind physical utilities
];

function files(dir: string): string[] {
  return readdirSync(dir).flatMap((name) => {
    const path = join(dir, name);
    if (statSync(path).isDirectory()) return files(path);
    return /\.(css|tsx?)$/.test(name) && !name.endsWith(".test.ts") ? [path] : [];
  });
}

function withoutComments(source: string): string {
  return source.replace(/\/\*[\s\S]*?\*\//g, "").replace(/(^|[^:])\/\/.*$/gm, "$1");
}

describe("no physical CSS properties (NN-2)", () => {
  const sources = SCANNED.flatMap((dir) => files(join(ROOT, dir)));

  it("scans the stylesheets and components", () => {
    expect(sources.some((path) => path.endsWith("globals.css"))).toBe(true);
  });

  it.each(sources.map((path) => [relative(ROOT, path), path]))("%s", (_name, path) => {
    const lines = withoutComments(readFileSync(path, "utf-8")).split("\n");
    const offending = lines.filter((line) => PHYSICAL.some((rule) => rule.test(line)));
    expect(offending).toEqual([]);
  });
});
