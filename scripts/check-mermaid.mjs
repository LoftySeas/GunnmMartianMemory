import { mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, relative, resolve } from "node:path";
import { spawnSync } from "node:child_process";
import { globSync } from "node:fs";

const root = resolve(import.meta.dirname, "..");
const markdown = [
  ...globSync("docs/**/*.md", { cwd: root }),
  "README.md",
  "README.zh-CN.md",
];
const temporary = mkdtempSync(join(tmpdir(), "gunnm-mermaid-"));
let count = 0;
try {
  for (const path of markdown) {
    const text = readFileSync(join(root, path), "utf8");
    const blocks = [...text.matchAll(/```mermaid\s*\n([\s\S]*?)```/g)];
    for (const match of blocks) {
      count += 1;
      const input = join(temporary, `${count}.mmd`);
      const output = join(temporary, `${count}.svg`);
      writeFileSync(input, match[1], "utf8");
      const cli = join(root, "node_modules", "@mermaid-js", "mermaid-cli", "src", "cli.js");
      const result = spawnSync(process.execPath, [cli, "-i", input, "-o", output, "-p", join(root, "scripts", "puppeteer-config.json"), "-q"], { encoding: "utf8" });
      if (result.status !== 0) {
        process.stderr.write(`Mermaid block ${count} failed in ${relative(root, join(root, path))}\n${result.error ?? ""}${result.stdout ?? ""}${result.stderr ?? ""}`);
        process.exit(result.status ?? 1);
      }
    }
  }
  process.stdout.write(`Rendered ${count} Mermaid blocks successfully.\n`);
} finally {
  rmSync(temporary, { recursive: true, force: true });
}
