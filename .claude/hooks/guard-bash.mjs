// PreToolUse hook for Bash and PowerShell: blocks commands that break the repo's
// git and secrets rules (AGENTS.md "Git and safety"). Exit code 2 blocks the
// command and shows the reason to Claude. Everything else is allowed.
import { readFileSync } from "node:fs";

const RULES = [
  // --force, --force-with-lease, -f, and the "+branch" spelling of a force-push.
  [/\bgit\s+push\b[^|;&]*\s(--force(-with-lease|-if-includes)?(=\S+)?|-f)(\s|$)/, "Force-push is not allowed. Use a normal push, or ask the user."],
  [/\bgit\s+push\b[^|;&]*\s\+\S/, "Force-push (+branch) is not allowed. Use a normal push, or ask the user."],
  [/\bgit\s+push\b[^|;&]*\s(origin\s+)?(\S+:)?(refs\/heads\/)?(main|dev)(\s|$)/, "Pushing to main or dev directly is not allowed. Push your feature branch and open a PR."],
  [/--no-verify\b/, "Skipping git hooks (--no-verify) is not allowed. Fix what the hook reports."],
  [/\bgit\s+commit\b[^|;&]*\s-[aqsv]*n[a-z]*(\s|$)/, "Skipping git hooks (commit -n) is not allowed. Fix what the hook reports."],
  [/\bgh\s+pr\s+(merge|review\s+[^|;&]*--approve)\b/, "Agents never merge or approve PRs. A person does."],
  [/\bgit\s+reset\s+[^|;&]*--hard\b/, "git reset --hard throws away work. Ask the user to run it if they really want to."],
  [/\bgit\s+clean\s+[^|;&]*-[a-zA-Z]*f/, "git clean -f deletes untracked files. Ask the user to run it if they really want to."],
  [/\bgit\s+(checkout|restore)\s+(--\s+)?\.(\s|$)/, "This discards all uncommitted changes. Ask the user first."],
  [/\brm\s+-[a-zA-Z]*r[a-zA-Z]*\s+(-[a-zA-Z]+\s+)*("|')?(\/|~|\.|\*|\$HOME)("|')?(\s|$)/, "Recursive delete of a top-level path is not allowed."],
  [/\bdocker\s+compose\s+[^|;&]*down\b[^|;&]*(-v|--volumes)\b/, "This deletes the local database volumes. Ask the user first."],
  [/(^|[\s"'=/\\<>(])\.env(\.(?!example\b)[\w-]+)?(?=$|[\s"'|;&)>])/, "Reading or writing .env files is not allowed. Ask the user to change secrets themselves."],
  [/\b(printenv|Get-ChildItem\s+env:|gci\s+env:|ls\s+env:)/i, "Printing environment variables can expose secrets."],
];

let input;
try {
  input = JSON.parse(readFileSync(0, "utf8"));
} catch {
  process.exit(0); // Not our input format: don't get in the way.
}

const command = input?.tool_input?.command ?? "";
for (const [pattern, reason] of RULES) {
  if (pattern.test(command)) {
    console.error(`Blocked by .claude/hooks/guard-bash.mjs: ${reason}`);
    process.exit(2);
  }
}
process.exit(0);
