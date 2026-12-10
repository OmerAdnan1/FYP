# Skill packs: setup, start to finish

Follow it top to bottom. Each step says what to type, what you should see, and what to do if you don't. Tick the boxes as you go.

The four packs are Matt Pocock's skills, pstack, the Karpathy guidelines and gstack. Why we use them and which skill runs when: `skill-workflow.md`.

---

## Part A: Install the plugins (about 5 minutes)

### A1. Close Claude Code
- [ ] In the Claude Code window, type `/exit` and press Enter (or press Ctrl+C twice).

You should see your normal terminal prompt again.

### A2. Check you are on the right branch
Until PR #25 is merged, the plugin settings exist only on the `chore/skill-packs` branch.

- [ ] Run these in the same terminal:
  ```powershell
  cd C:\work\FYP
  git switch chore/skill-packs
  git pull
  git branch --show-current
  ```

You should see `chore/skill-packs`.

**If** `git switch` complains about uncommitted changes, stop and ask in Claude (A3) before doing anything else.

**After #25 is merged**, use `dev` instead of `chore/skill-packs` (teammates: always use `dev`).

### A3. Start Claude Code again, in the same conversation
- [ ] Run:
  ```powershell
  claude --continue
  ```

`--continue` reopens the last conversation in this folder, so Claude still knows what you were doing. You can just type "done A3" and it will carry on with you.

### A4. Accept the prompts
When Claude Code starts, it may ask:
1. **"Do you trust the files in this folder?"** Choose **Yes**.
2. **Install marketplaces / plugins from project settings** (mattpocock, gstack, pstack-claude, karpathy-skills). Choose **Yes / Install** for all four.

**If** you see no plugin prompt, that's fine: do A5, and A6 will tell you whether they're installed.

### A5. Check the plugins are installed
- [ ] In Claude Code, type:
  ```
  /plugin
  ```
- [ ] Open the **Installed** tab. You should see all four:
  - `mattpocock-skills` (from `mattpocock`)
  - `pstack` (from `pstack-claude`)
  - `andrej-karpathy-skills` (from `karpathy-skills`)
  - `gstack` (from `gstack`)
- [ ] Press Esc to leave.

### A6. If any are missing, install them by hand
Type these in Claude Code, one line at a time. Skip the ones already installed.

```
/plugin marketplace add mattpocock/skills
/plugin install mattpocock-skills@mattpocock

/plugin marketplace add michael-denyer/pstack-claude
/plugin install pstack@pstack-claude

/plugin marketplace add forrestchang/andrej-karpathy-skills
/plugin install andrej-karpathy-skills@karpathy-skills

/plugin marketplace add garrytan/gstack
/plugin install gstack@gstack
```

Then run `/exit`, `claude --continue` again, and repeat A5.

**If** you get an error about a version or a "ref", update Claude Code with `claude update` in the terminal, then retry.

### A7. Quick test
- [ ] In Claude Code, type `/` and start typing `grill`. You should see `mattpocock-skills:grill-with-docs` in the list.
- [ ] Type `/` and start typing `architect`. You should see `pstack:architect`.

Part A is done. Matt's skills, pstack and the Karpathy guidelines now work.

---

## Part B: Finish gstack (about 10 minutes, optional)

gstack's plugin is only an installer; its real skills are built on your machine. Only `qa` (web testing) in our workflow needs it, and only once `web/` exists. You can do this later.

### B1. Install Bun
- [ ] In a **terminal** (not Claude Code), run:
  ```powershell
  winget install Oven-sh.Bun
  ```
- [ ] Close the terminal, open a new one, and run:
  ```powershell
  bun --version
  ```

You should see a version of **1.4.2 or higher**.

**If** `bun` is "not recognized", sign out of Windows and back in, or restart, then try again.

### B2. Run gstack's setup
- [ ] Start Claude Code (`cd C:\work\FYP` then `claude --continue`) and type:
  ```
  /gstack:gstack-setup
  ```
- [ ] Let it run. It clones gstack into `C:\Users\<you>\.claude\skills\gstack` and builds it. Say yes when it asks.

When it finishes, it should run `gstack-doctor` and report no problems.

### B3. Restart
- [ ] `/exit`, then `claude --continue`. Type `/` and start typing `qa`. You should see gstack's `qa`.

### B4. Keep only the gstack skills we use
gstack's setup also installs planning, review and `gstack-ship` skills that our workflow doesn't use (`skill-workflow.md`), and a hook that repeats our own force-push and `rm -rf` guard.
- [ ] In a **Git Bash** terminal:
  ```bash
  ~/.claude/skills/gstack/bin/gstack-config set destructive_guard off
  mkdir -p ~/.gstack/unlinked-skills
  cd ~/.claude/skills && mv autoplan gstack-ship office-hours plan-ceo-review plan-eng-review review ~/.gstack/unlinked-skills/
  ```
Left: `qa`, `careful`, `freeze`, `unfreeze`. Re-running gstack's `./setup` or `/gstack-upgrade` puts the others back; repeat this step after it.

### B5. Remove duplicate plugins
If `/plugin` shows any of these as installed, remove them (they repeat skills we already have):
```
/plugin uninstall mattpocock-skills@claude-plugins-official
/plugin uninstall code-review@anthropic-plugin-directory
/plugin uninstall code-simplifier@anthropic-plugin-directory
```
Then make sure the pinned Matt copy is installed: `/plugin install mattpocock-skills@mattpocock`.

---

## Part C: Get PR #25 merged (on GitHub)

### C1. Read it
- [ ] Open https://github.com/OmerAdnan1/FYP/pull/25 and read `docs/context/skill-workflow.md` in **Files changed**.

### C2. Mark it ready and ask for approval
- [ ] Click **Ready for review**.
- [ ] Ask Saad and Khazin to approve. It changes the shared `.claude/` and `CLAUDE.md`, so the team has to agree. Tell them to follow Part A of this file afterwards.

### C3. Merge it
- [ ] When it shows an approval and green checks, click **Merge pull request**. Only a person merges.

### C4. Move back to `dev`
- [ ] In a terminal:
  ```powershell
  cd C:\work\FYP
  git switch dev
  git pull
  ```

The plugins stay installed. From now on their settings come from `dev`.

---

## Part D: Start work with the new workflow

- [ ] `claude --continue` (or `claude` for a fresh session), then type for example:
  ```
  start M2 apply_changes
  ```

Claude then follows `skill-workflow.md`:
1. Issue and branch.
2. `grill-with-docs`, with a few questions for you.
3. `architect`.
4. The plan goes in `docs/plans/` and Claude **stops**. You read it and say "approved".
5. `implement`: test first, then one `code-review`, then `verify`.
6. A draft PR written with Matt's `pr`.
7. `babysit` watches it. You merge.

---

## Teammates (Saad, Khazin)
After #25 is merged: `git switch dev`, `git pull`, then do Part A (use `dev` instead of `chore/skill-packs` in A2, and plain `claude` in A3). Part B is optional.
