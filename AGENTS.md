# AGENTS.md: rules for Codex in this repository

Codex works here as the feature pipeline's developer or reviewer. The rules live in `CLAUDE.local.md` (gitignored, so a worktree lacks it); this file only points at them.

1. Read `CLAUDE.local.md` before you change anything. Where this checkout has none, it sits in the main checkout (the first path `git worktree list` prints); read it there. Where you cannot read it, stop and say so in your last line; do not guess its rules. Where you change a file in a folder with its own `CLAUDE.md`, read that one too. Where `CLAUDE.md` or `CLAUDE.local.md` names a skill under `.claude/skills/` for the files you change, read that skill's `SKILL.md` too.
2. Change only the files the step or the findings in your prompt name.
3. Never edit an instruction file: any `CLAUDE.md`, `AGENTS.md`, `CLAUDE.local.md`, anything under `.claude/`. The wrapper restores such a change and reports it.
4. Never run `git commit`, `git push`, a deploy or a publish command, and never use the network. The caller commits, merges and pushes; push and deploy stay behind the release gate.
5. End with one line per change you made.
