# Upgrade AI Tools Skill

English | [中文](#中文)

An agent skill for auditing and upgrading installed AI developer tools, including CLIs, desktop apps, IDE extensions, and local agent skills. It detects existing installation sources first, then uses platform package managers such as Homebrew on macOS, winget/scoop/choco on Windows, npm/pnpm/yarn, pipx, uv, cargo, VS Code-compatible extension CLIs, or `npx skills` where appropriate. It writes Markdown and JSON reports under `~/ai-upgrade-reports/`.

## Install

Install globally for supported agents:

```bash
npx -y skills add holynova/upgrade-ai-tools -g --skill upgrade-ai-tools --agent '*'
```

List available skills:

```bash
npx -y skills add holynova/upgrade-ai-tools --list
```

Update later:

```bash
npx -y skills update -g upgrade-ai-tools
```

## Use

Ask your agent:

```text
Use $upgrade-ai-tools to upgrade my installed AI CLI tools, apps, IDEs, and agent skills, then write a report.
```

The bundled script defaults to dry run:

```bash
python3 upgrade-ai-tools/scripts/upgrade_ai_tools.py
python3 upgrade-ai-tools/scripts/upgrade_ai_tools.py --plan-json ~/ai-upgrade-reports/plan.json
python3 upgrade-ai-tools/scripts/upgrade_ai_tools.py --apply-plan ~/ai-upgrade-reports/plan.json
python3 upgrade-ai-tools/scripts/upgrade_ai_tools.py --postcheck
python3 upgrade-ai-tools/scripts/upgrade_ai_tools.py --apply
python3 upgrade-ai-tools/scripts/upgrade_ai_tools.py --apply --only "claude,codex,windsurf"
python3 upgrade-ai-tools/scripts/upgrade_ai_tools.py --platform windows
```

## Safety

- Upgrades only detected or explicitly requested tools.
- Defaults to dry run unless `--apply` is passed.
- Prefer `--plan-json`, agent review, then `--apply-plan` for higher-risk upgrades.
- Does not uninstall, clean caches, reset configs, or install duplicate package-manager copies.
- Reports commands, failures, and manual GUI updater steps.

## Test

```bash
python3 -m unittest discover -s tests -v
python3 -m py_compile upgrade-ai-tools/scripts/upgrade_ai_tools.py
python3 -m json.tool upgrade-ai-tools/references/ai-tool-packages.json >/dev/null
python3 -m json.tool upgrade-ai-tools/references/supported-agents.json >/dev/null
```

## 中文

这是一个用于审计并升级 AI 开发工具的 agent skill，覆盖 CLI、桌面 App、IDE 插件和本地 agent skills。它会先识别已有安装来源，再按平台使用 macOS 的 Homebrew、Windows 的 winget/scoop/choco、npm/pnpm/yarn、pipx、uv、cargo、VS Code 兼容插件命令或 `npx skills` 升级，并在 `~/ai-upgrade-reports/` 生成 Markdown 与 JSON 报告。

## 安装

全局安装到支持的 agents：

```bash
npx -y skills add holynova/upgrade-ai-tools -g --skill upgrade-ai-tools --agent '*'
```

查看仓库内可安装的 skills：

```bash
npx -y skills add holynova/upgrade-ai-tools --list
```

后续更新：

```bash
npx -y skills update -g upgrade-ai-tools
```

## 使用

对 agent 说：

```text
Use $upgrade-ai-tools to upgrade my installed AI CLI tools, apps, IDEs, and agent skills, then write a report.
```

脚本默认只做 dry run：

```bash
python3 upgrade-ai-tools/scripts/upgrade_ai_tools.py
python3 upgrade-ai-tools/scripts/upgrade_ai_tools.py --plan-json ~/ai-upgrade-reports/plan.json
python3 upgrade-ai-tools/scripts/upgrade_ai_tools.py --apply-plan ~/ai-upgrade-reports/plan.json
python3 upgrade-ai-tools/scripts/upgrade_ai_tools.py --postcheck
python3 upgrade-ai-tools/scripts/upgrade_ai_tools.py --apply
python3 upgrade-ai-tools/scripts/upgrade_ai_tools.py --apply --only "claude,codex,windsurf"
python3 upgrade-ai-tools/scripts/upgrade_ai_tools.py --platform windows
```

## 安全边界

- 只升级已经检测到或用户明确要求的工具。
- 默认 dry run，只有传入 `--apply` 才会执行升级。
- 高风险升级优先使用 `--plan-json`，由 agent 复核后再用 `--apply-plan` 执行。
- 不卸载软件、不清理缓存、不重置配置，也不跨包管理器重复安装。
- 报告会保留命令、失败信息和需要手动处理的 GUI 更新步骤。

## 测试

```bash
python3 -m unittest discover -s tests -v
python3 -m py_compile upgrade-ai-tools/scripts/upgrade_ai_tools.py
python3 -m json.tool upgrade-ai-tools/references/ai-tool-packages.json >/dev/null
python3 -m json.tool upgrade-ai-tools/references/supported-agents.json >/dev/null
```
