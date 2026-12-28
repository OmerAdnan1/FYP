// SessionStart hook: prints a short briefing that Claude Code adds to the
// conversation: current branch, its plan (status and Handoff notes) and
// uncommitted files. The same information lives in the repo, so Codex or a
// person gets it by reading the plan.
import { readdirSync, readFileSync, existsSync } from "node:fs";
import { execFileSync } from "node:child_process";
import path from "node:path";

const projectDir = process.env.CLAUDE_PROJECT_DIR || process.cwd();

function git(args) {
  try {
    // trimEnd only: `git status --short` lines start with a meaningful space.
    return execFileSync("git", args, { cwd: projectDir, encoding: "utf8" }).trimEnd();
  } catch {
    return "";
  }
}

function section(markdown, heading) {
  const start = markdown.indexOf(`\n## ${heading}`);
  if (start === -1) return "";
  const rest = markdown.slice(start + 1);
  const next = rest.indexOf("\n## ", 1);
  return (next === -1 ? rest : rest.slice(0, next)).trim();
}

const lines = ["Quorum session briefing (.claude/hooks/session-context.mjs):"];
const branch = git(["branch", "--show-current"]);
lines.push(`- Branch: ${branch || "(unknown)"}`);

if (branch === "main" || branch === "dev") {
  lines.push(`- You are on ${branch}. Don't change code here: start from an Issue, plan it, and work on feat/<issue>-<name>.`);
}

const issue = branch.match(/^[a-z]+\/(\d+)-/)?.[1];
const plansDir = path.join(projectDir, "docs", "plans");
if (issue && existsSync(plansDir)) {
  const planFile = readdirSync(plansDir).find((name) => name.startsWith(`${issue}-`) && name.endsWith(".md"));
  if (planFile) {
    const plan = readFileSync(path.join(plansDir, planFile), "utf8");
    const status = plan.match(/\*\*Status:\*\*\s*([^\n<]+)/)?.[1]?.trim() ?? "unknown";
    lines.push(`- Plan: docs/plans/${planFile} (Status: ${status})`);
    if (status === "Draft") lines.push("- The plan is not approved yet: don't write code until the user approves it.");
    const handoff = section(plan, "Handoff").split("\n").slice(0, 25).join("\n");
    if (handoff) lines.push("", handoff);
  } else {
    lines.push(`- No plan for Issue #${issue} yet. Write one before any code: steps 2 to 4 in docs/context/skill-workflow.md (not needed for a no-plan fix, doc or chore).`);
  }
}

const changed = git(["status", "--short"]).split("\n").filter(Boolean);
if (changed.length) {
  lines.push("", `Uncommitted files (${changed.length}):`, ...changed.slice(0, 15));
}

lines.push("", "Before starting: read docs/context/lessons.md. Follow AGENTS.md: plan first, tests with every change, verify before saying done.");
console.log(lines.join("\n"));
