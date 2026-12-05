import { execFileSync } from "node:child_process";
import { resolve } from "node:path";

// The repository root, where docker-compose.yml is. COMPOSE_PROJECT_NAME, if set, picks the
// stack (`make e2e` sets its own, so a developer's data is never touched).
export const ROOT = resolve(__dirname, "..");

/** Run `python -m app.manage …` in the api container; `input` goes to its standard input. */
export function manage(args: string[], input?: string): Buffer {
  return execFileSync("docker", ["compose", "exec", "-T", "api", "python", "-m", "app.manage", ...args], {
    cwd: ROOT,
    input,
    stdio: ["pipe", "pipe", "pipe"],
    maxBuffer: 64 * 1024 * 1024,
  });
}

/** A synthetic branch file for one week, made by the seed generator (never a real one, NN-11). */
export function sampleFile(branch: string, week: string): { name: string; mimeType: string; buffer: Buffer } {
  const buffer = execFileSync("docker", ["compose", "exec", "-T", "api", "python", "-m", "app.manage", "sample-file", branch, week], {
    cwd: ROOT,
    stdio: ["ignore", "pipe", "ignore"],
    maxBuffer: 64 * 1024 * 1024,
  });
  const name = `${branch}-${week}.xlsx`;
  return { name, mimeType: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", buffer };
}
