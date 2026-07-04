---
name: upgrade-ai-tools
description: Upgrade installed AI developer tools, agent CLIs, desktop apps, IDEs, and Codex/agent skills across macOS, Windows, and Linux-style CLI environments. Use when the user asks to update, upgrade, refresh, or audit AI software such as Claude Code, Codex, Devin, Windsurf, Cursor, Antigravity, Gemini CLI, Aider, Continue, Roo, Cline, or installed agent skills using direct app updaters, npm/pnpm/yarn, Homebrew, winget, scoop, choco, pipx, uv, cargo, VS Code extensions, or npx skills.
---

# Upgrade AI Tools

## Workflow

1. Run a dry-run inventory first:

```bash
python3 /Users/sym/.codex/skills/upgrade-ai-tools/scripts/upgrade_ai_tools.py
```

2. For the safest path, export a reviewed plan:

```bash
python3 /Users/sym/.codex/skills/upgrade-ai-tools/scripts/upgrade_ai_tools.py --plan-json ~/ai-upgrade-reports/plan.json
```

Review the plan JSON and Markdown report for duplicate package managers, unexpected commands, failures, and manual GUI updater steps.

3. If the reviewed plan is acceptable, execute only that plan:

```bash
python3 /Users/sym/.codex/skills/upgrade-ai-tools/scripts/upgrade_ai_tools.py --apply-plan ~/ai-upgrade-reports/plan.json
```

4. Run a post-upgrade verification pass:

```bash
python3 /Users/sym/.codex/skills/upgrade-ai-tools/scripts/upgrade_ai_tools.py --postcheck
```

5. If the request is low-risk and explicitly asks to upgrade now, direct apply is also available:

```bash
python3 /Users/sym/.codex/skills/upgrade-ai-tools/scripts/upgrade_ai_tools.py --apply
```

6. If the user names specific tools, pass them as a filter:

```bash
python3 /Users/sym/.codex/skills/upgrade-ai-tools/scripts/upgrade_ai_tools.py --apply --only "claude,codex,windsurf"
```

Use `--platform macos`, `--platform windows`, or `--platform linux` only when platform auto-detection is wrong or when producing a dry-run plan for another machine.

7. Read the generated Markdown report and summarize the outcome, including:
- upgraded tools
- tools already current or not found
- failed commands with exit codes
- manual steps needed for GUI-only updaters
- report file paths

## Safety Rules

- Upgrade only software that is already installed or explicitly requested by the user.
- Prefer each tool's installation source. Do not install a second copy from another manager unless the user asks.
- Use `--apply` only when the user requested an actual upgrade. Without `--apply`, the script only inventories and plans.
- Do not run destructive cleanup commands such as `brew cleanup`, package uninstalls, cache deletion, or config resets unless the user explicitly asks.
- If a command asks for interactive authentication, payment, license acceptance, or admin privileges, stop that command and report the manual action needed.
- Preserve raw command output in the report instead of hiding failures.

## Upgrade Sources

The script checks common installed sources:

- Homebrew formulae and casks for macOS CLI tools, apps, and IDEs.
- winget, scoop, and choco for Windows CLI tools and apps.
- Global npm, pnpm, and yarn packages for AI CLIs.
- pipx, uv tools, and cargo-installed CLIs.
- VS Code, Cursor, Windsurf, and other `code`-compatible extension CLIs when present.
- Agent skills under common Codex/Claude skill directories, plus `npx skills` when available.
- Direct app updaters are reported as manual unless a known CLI updater is available.

## Reports

The script writes timestamped reports to:

```text
~/ai-upgrade-reports/
```

Use the Markdown report for the user-facing summary and JSON for exact command details.

## Extending

If a new AI tool has a stable package name or updater command, edit `scripts/upgrade_ai_tools.py` and add it to the relevant known-name set or command list. Keep the skill conservative: detect existing installations before upgrading.
