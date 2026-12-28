// PostToolUse hook for Edit/Write: formats the file that was just changed.
// - Python: ruff format + ruff check --fix, using the nearest pyproject.toml's
//   environment (same ruff version as CI). Leftover lint errors are shown to
//   Claude (exit 2) so it fixes them.
// - web/: prettier, if web has it installed.
// Silently does nothing when the tools aren't set up yet.
import { readFileSync, existsSync } from "node:fs";
import { spawnSync } from "node:child_process";
import path from "node:path";

const projectDir = path.resolve(process.env.CLAUDE_PROJECT_DIR || process.cwd());

// No shell: paths with spaces stay safe on every OS.
function run(cmd, args, cwd) {
  return spawnSync(cmd, args, { cwd, encoding: "utf8", timeout: 50_000 });
}

// Windows paths are case-insensitive (c:\ vs C:\).
const same = (p) => (process.platform === "win32" ? p.toLowerCase() : p);

// The uv workspace root (repo root) holds ruff and its config; fall back to the
// nearest pyproject.toml for code outside the workspace.
function nearestPyproject(file) {
  if (existsSync(path.join(projectDir, "pyproject.toml"))) return projectDir;
  let dir = path.dirname(file);
  while (same(dir).startsWith(same(projectDir))) {
    if (existsSync(path.join(dir, "pyproject.toml"))) return dir;
    const parent = path.dirname(dir);
    if (parent === dir) break;
    dir = parent;
  }
  return null;
}

let input;
try {
  input = JSON.parse(readFileSync(0, "utf8"));
} catch {
  process.exit(0);
}

const file = input?.tool_input?.file_path ? path.resolve(input.tool_input.file_path) : "";
if (!file || !existsSync(file)) process.exit(0);
const relative = path.relative(projectDir, file).split(path.sep).join("/");

if (file.endsWith(".py")) {
  const pyproject = nearestPyproject(file);
  if (!pyproject) process.exit(0);
  const format = run("uv", ["run", "--project", pyproject, "ruff", "format", file], pyproject);
  if (format.status !== 0) process.exit(0); // ruff not installed in this project yet
  // F401 (unused import) is left to pre-commit and CI: an import is often added one
  // edit before the code that uses it, and --fix would delete it in between.
  const check = run("uv", ["run", "--project", pyproject, "ruff", "check", "--fix", "--ignore", "F401", file], pyproject);
  if (check.status === 1) {
    console.error(`ruff found problems in ${relative} that it couldn't fix:\n${check.stdout}`);
    process.exit(2);
  }
  process.exit(0);
}

const webFile = /^web\/.+\.(ts|tsx|js|jsx|mjs|cjs|css|json)$/.test(relative);
const webDir = path.join(projectDir, "web");
const prettier = path.join(webDir, "node_modules", "prettier", "bin", "prettier.cjs");
if (webFile && existsSync(prettier)) {
  run(process.execPath, [prettier, "--write", file], webDir);
}
process.exit(0);
