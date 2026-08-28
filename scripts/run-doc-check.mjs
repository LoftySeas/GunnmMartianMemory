import { spawnSync } from "node:child_process";

const onWindows = process.platform === "win32";
const command = onWindows ? "py" : "python3";
const args = onWindows
  ? ["-3", "scripts/check_docs.py"]
  : ["scripts/check_docs.py"];

const result = spawnSync(command, args, { stdio: "inherit" });
if (result.error) {
  console.error(`Unable to start ${command}: ${result.error.message}`);
  process.exit(1);
}

process.exit(result.status ?? 1);
