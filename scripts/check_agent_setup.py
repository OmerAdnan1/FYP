"""Check that the agent setup is consistent. Runs in pre-commit.

- Every shared skill in .agents/skills has a name and description, and a
  Claude Code pointer in .claude/skills with the same name.
- Every Claude pointer has a shared skill behind it.
- AGENTS.md stays under Codex's 32 KiB limit.
"""

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SHARED = ROOT / ".agents" / "skills"
CLAUDE = ROOT / ".claude" / "skills"
AGENTS_MD_LIMIT = 32 * 1024


def frontmatter(skill_file: Path) -> dict[str, str]:
    match = re.match(
        r"^---\n(.*?)\n---\n", skill_file.read_text(encoding="utf-8"), re.S
    )
    if not match:
        return {}
    fields = {}
    for line in match.group(1).splitlines():
        key, _, value = line.partition(":")
        fields[key.strip()] = value.strip()
    return fields


def main() -> int:
    errors = []
    shared = (
        {p.name for p in SHARED.iterdir() if p.is_dir()} if SHARED.exists() else set()
    )
    claude = (
        {p.name for p in CLAUDE.iterdir() if p.is_dir()} if CLAUDE.exists() else set()
    )

    for name in sorted(shared):
        fields = frontmatter(SHARED / name / "SKILL.md")
        if fields.get("name") != name:
            errors.append(f".agents/skills/{name}/SKILL.md: 'name' must be '{name}'")
        if not fields.get("description"):
            errors.append(f".agents/skills/{name}/SKILL.md: missing 'description'")
        if name not in claude:
            errors.append(
                f".claude/skills/{name}/SKILL.md is missing (pointer to the shared skill)"
            )

    for name in sorted(claude - shared):
        errors.append(
            f".claude/skills/{name} has no shared skill in .agents/skills/{name}"
        )

    for name in sorted(claude & shared):
        pointer = (CLAUDE / name / "SKILL.md").read_text(encoding="utf-8")
        if f".agents/skills/{name}/SKILL.md" not in pointer:
            errors.append(
                f".claude/skills/{name}/SKILL.md must point to .agents/skills/{name}/SKILL.md"
            )

    agents_md = ROOT / "AGENTS.md"
    if agents_md.exists() and agents_md.stat().st_size > AGENTS_MD_LIMIT:
        errors.append(
            "AGENTS.md is over 32 KiB; Codex will cut it off. Move detail into docs/context/."
        )

    for error in errors:
        print(error)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
