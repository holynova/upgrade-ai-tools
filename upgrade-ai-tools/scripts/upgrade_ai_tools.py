#!/usr/bin/env python3
"""Inventory and upgrade installed AI developer tools and agent skills."""

from __future__ import annotations

import argparse
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Iterable


REFERENCE_DIR = Path(__file__).resolve().parents[1] / "references"

DEFAULT_AI_HINTS = {
    "aider",
    "aider-chat",
    "anthropic",
    "antigravity",
    "claude",
    "claude-code",
    "cline",
    "codeium",
    "codex",
    "continue",
    "cursor",
    "devin",
    "gemini",
    "openai",
    "roo",
    "roo-code",
    "windsurf",
}

DEFAULT_NPM_SCOPED_HINTS = {
    "@anthropic-ai/claude-code",
    "@google/gemini-cli",
    "@openai/codex",
}

DEFAULT_BREW_AI_CASKS = {
    "antigravity",
    "claude",
    "claude-code",
    "cursor",
    "devin",
    "windsurf",
}

DEFAULT_BREW_AI_FORMULAE = {
    "aider",
    "aider-chat",
    "claude",
    "claude-code",
    "codex",
    "devin",
    "gemini-cli",
    "openai",
}

DEFAULT_EXTENSION_HINTS = {
    "anthropic",
    "claude",
    "cline",
    "codeium",
    "continue",
    "cursor",
    "openai",
    "roo",
    "windsurf",
}


def load_json_reference(name: str) -> dict:
    path = REFERENCE_DIR / name
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def values_from_tools(config: dict, key: str) -> set[str]:
    values: set[str] = set()
    for tool in config.get("tools", []):
        raw_values = tool.get(key, [])
        if isinstance(raw_values, list):
            values.update(str(value).lower() for value in raw_values if value)
    return values


def load_tool_sets() -> tuple[set[str], set[str], set[str], set[str], set[str]]:
    config = load_json_reference("ai-tool-packages.json")
    aliases = values_from_tools(config, "aliases")
    npm = values_from_tools(config, "npm")
    formulae = values_from_tools(config, "homebrew_formulae")
    casks = values_from_tools(config, "homebrew_casks")
    extension_hints = set(str(value).lower() for value in config.get("extension_hints", []) if value)
    return (
        set(DEFAULT_AI_HINTS) | aliases | npm | formulae | casks,
        set(DEFAULT_NPM_SCOPED_HINTS) | npm,
        set(DEFAULT_BREW_AI_FORMULAE) | formulae,
        set(DEFAULT_BREW_AI_CASKS) | casks,
        set(DEFAULT_EXTENSION_HINTS) | extension_hints | aliases,
    )


def load_supported_agent_skill_dirs() -> list[Path]:
    config = load_json_reference("supported-agents.json")
    paths: list[Path] = []
    seen: set[Path] = set()
    for agent in config.get("agents", []):
        global_path = agent.get("global_path")
        if not global_path:
            continue
        path = Path(str(global_path).replace("~", str(Path.home()), 1))
        if path not in seen:
            seen.add(path)
            paths.append(path)
    return paths


AI_HINTS, NPM_SCOPED_HINTS, BREW_AI_FORMULAE, BREW_AI_CASKS, EXTENSION_HINTS = load_tool_sets()


@dataclass
class CommandResult:
    label: str
    command: list[str]
    returncode: int | None
    stdout: str = ""
    stderr: str = ""
    skipped: bool = False
    note: str = ""


@dataclass
class Context:
    apply: bool
    only: set[str]
    platform: str = "auto"
    results: list[CommandResult] = field(default_factory=list)
    findings: list[str] = field(default_factory=list)
    report_dir: Path = field(default_factory=lambda: Path.home() / "ai-upgrade-reports")


def have(command: str) -> bool:
    return shutil.which(command) is not None


def detect_host_platform() -> str:
    if sys.platform == "darwin":
        return "macos"
    if sys.platform.startswith("win"):
        return "windows"
    if sys.platform.startswith("linux"):
        return "linux"
    return "other"


def normalize_platform(value: str) -> str:
    if value == "auto":
        return detect_host_platform()
    return value


def matches_filter(value: str, only: set[str]) -> bool:
    if not only:
        return True
    lowered = value.lower()
    return any(item in lowered for item in only)


def shell_join(command: Iterable[str]) -> str:
    return " ".join(shlex.quote(part) for part in command)


def run(ctx: Context, label: str, command: list[str], *, mutate: bool = False, timeout: int = 900) -> CommandResult:
    if mutate and not ctx.apply:
        result = CommandResult(label=label, command=command, returncode=None, skipped=True, note="dry run")
        ctx.results.append(result)
        return result

    try:
        proc = subprocess.run(
            command,
            text=True,
            capture_output=True,
            timeout=timeout,
            env={**os.environ, "NONINTERACTIVE": "1", "HOMEBREW_NO_AUTO_UPDATE": "1"},
        )
        result = CommandResult(
            label=label,
            command=command,
            returncode=proc.returncode,
            stdout=proc.stdout[-12000:],
            stderr=proc.stderr[-12000:],
        )
    except subprocess.TimeoutExpired as exc:
        result = CommandResult(
            label=label,
            command=command,
            returncode=124,
            stdout=(exc.stdout or "")[-12000:] if isinstance(exc.stdout, str) else "",
            stderr=(exc.stderr or "")[-12000:] if isinstance(exc.stderr, str) else "",
            note="timed out",
        )
    except OSError as exc:
        result = CommandResult(label=label, command=command, returncode=127, stderr=str(exc))

    ctx.results.append(result)
    return result


def lines(text: str) -> list[str]:
    return [line.strip() for line in text.splitlines() if line.strip()]


def matching_names(items: Iterable[str], only: set[str]) -> list[str]:
    return sorted({item for item in items if is_ai_name(item) and matches_filter(item, only)})


def is_ai_name(name: str) -> bool:
    lowered = name.lower()
    return lowered in NPM_SCOPED_HINTS or any(hint in lowered for hint in AI_HINTS)


def parse_js_package_token(token: str) -> str:
    token = token.strip().strip("`-+| ")
    token = re.sub(r"^[├└─│\s]+", "", token)
    if "/node_modules/" in token:
        token = token.rsplit("/node_modules/", 1)[1]
    if not token or token.startswith("/"):
        return ""
    token = token.split()[0].strip()
    if token.startswith("@"):
        parts = token.split("@")
        if len(parts) >= 3:
            return "@" + parts[1]
        return token
    return token.split("@", 1)[0]


def detect_homebrew(ctx: Context) -> None:
    if ctx.platform != "macos":
        ctx.findings.append(f"Skipped Homebrew checks on {ctx.platform}.")
        return
    if not have("brew"):
        ctx.findings.append("Homebrew not found.")
        return

    formulae = lines(run(ctx, "brew list formulae", ["brew", "list", "--formula"], timeout=120).stdout)
    casks = lines(run(ctx, "brew list casks", ["brew", "list", "--cask"], timeout=120).stdout)
    matched_formulae = [name for name in formulae if name in BREW_AI_FORMULAE or is_ai_name(name)]
    matched_casks = [name for name in casks if name in BREW_AI_CASKS or is_ai_name(name)]
    matched_formulae = [name for name in matched_formulae if matches_filter(name, ctx.only)]
    matched_casks = [name for name in matched_casks if matches_filter(name, ctx.only)]

    if matched_formulae:
        ctx.findings.append("Homebrew formulae: " + ", ".join(sorted(matched_formulae)))
        run(ctx, "brew update", ["brew", "update"], mutate=True, timeout=1200)
        run(ctx, "brew upgrade formulae", ["brew", "upgrade", *sorted(matched_formulae)], mutate=True, timeout=1800)
    if matched_casks:
        ctx.findings.append("Homebrew casks: " + ", ".join(sorted(matched_casks)))
        run(ctx, "brew upgrade casks", ["brew", "upgrade", "--cask", *sorted(matched_casks)], mutate=True, timeout=1800)
    if not matched_formulae and not matched_casks:
        ctx.findings.append("No matching Homebrew AI formulae or casks found.")


def detect_npm_like(ctx: Context, manager: str, list_command: list[str], upgrade_template: list[str]) -> None:
    if not have(manager):
        ctx.findings.append(f"{manager} not found.")
        return

    listed = run(ctx, f"{manager} global list", list_command, timeout=180)
    packages: set[str] = set()
    for line in lines(listed.stdout):
        first = parse_js_package_token(line)
        if first and (first.startswith("@") or is_ai_name(first)):
            packages.add(first)
    packages = {pkg for pkg in packages if is_ai_name(pkg) and matches_filter(pkg, ctx.only)}

    if not packages:
        ctx.findings.append(f"No matching global {manager} AI packages found.")
        return

    ctx.findings.append(f"{manager} packages: " + ", ".join(sorted(packages)))
    for package in sorted(packages):
        run(ctx, f"{manager} upgrade {package}", [part.format(package=package) for part in upgrade_template], mutate=True)


def detect_python_tools(ctx: Context) -> None:
    if have("pipx"):
        output = run(ctx, "pipx list", ["pipx", "list", "--short"], timeout=120).stdout
        packages = [line.split()[0] for line in lines(output) if line.split()]
        matches = [pkg for pkg in packages if is_ai_name(pkg) and matches_filter(pkg, ctx.only)]
        if matches:
            ctx.findings.append("pipx packages: " + ", ".join(sorted(matches)))
            for package in sorted(matches):
                run(ctx, f"pipx upgrade {package}", ["pipx", "upgrade", package], mutate=True)
        else:
            ctx.findings.append("No matching pipx AI packages found.")
    else:
        ctx.findings.append("pipx not found.")

    if have("uv"):
        output = run(ctx, "uv tool list", ["uv", "tool", "list"], timeout=120).stdout
        packages = [line.split()[0] for line in lines(output) if line and not line.startswith("-")]
        matches = [pkg for pkg in packages if is_ai_name(pkg) and matches_filter(pkg, ctx.only)]
        if matches:
            ctx.findings.append("uv tools: " + ", ".join(sorted(matches)))
            for package in sorted(matches):
                run(ctx, f"uv tool upgrade {package}", ["uv", "tool", "upgrade", package], mutate=True)
        else:
            ctx.findings.append("No matching uv AI tools found.")
    else:
        ctx.findings.append("uv not found.")


def detect_cargo(ctx: Context) -> None:
    if not have("cargo"):
        ctx.findings.append("cargo not found.")
        return
    install_root = Path.home() / ".cargo" / ".crates.toml"
    if not install_root.exists():
        ctx.findings.append("No cargo install registry found.")
        return
    text = install_root.read_text(errors="replace")
    matches = sorted({line.split()[0].strip('"') for line in text.splitlines() if "=" in line and is_ai_name(line)})
    matches = [name for name in matches if matches_filter(name, ctx.only)]
    if not matches:
        ctx.findings.append("No matching cargo AI tools found.")
        return
    ctx.findings.append("cargo packages: " + ", ".join(matches))
    for package in matches:
        run(ctx, f"cargo install {package}", ["cargo", "install", package], mutate=True, timeout=1800)


def detect_extensions(ctx: Context) -> None:
    for cli in ["code", "cursor", "windsurf"]:
        if not have(cli):
            continue
        result = run(ctx, f"{cli} list extensions", [cli, "--list-extensions"], timeout=120)
        exts = [ext for ext in lines(result.stdout) if any(hint in ext.lower() for hint in EXTENSION_HINTS)]
        exts = [ext for ext in exts if matches_filter(ext, ctx.only)]
        if not exts:
            ctx.findings.append(f"No matching {cli} AI extensions found.")
            continue
        ctx.findings.append(f"{cli} extensions: " + ", ".join(sorted(exts)))
        for ext in sorted(exts):
            run(ctx, f"{cli} install extension {ext}", [cli, "--install-extension", ext, "--force"], mutate=True, timeout=600)


def detect_windows_package_managers(ctx: Context) -> None:
    if ctx.platform != "windows":
        ctx.findings.append(f"Skipped Windows package manager checks on {ctx.platform}.")
        return

    if have("winget"):
        output = run(ctx, "winget list", ["winget", "list"], timeout=300).stdout
        matches = matching_names((line.split()[0] for line in lines(output) if line.split()), ctx.only)
        if matches:
            ctx.findings.append("winget packages: " + ", ".join(matches))
            for package in matches:
                run(ctx, f"winget upgrade {package}", ["winget", "upgrade", package], mutate=True, timeout=1800)
        else:
            ctx.findings.append("No matching winget AI packages found.")
    else:
        ctx.findings.append("winget not found.")

    if have("scoop"):
        output = run(ctx, "scoop list", ["scoop", "list"], timeout=180).stdout
        matches = matching_names((line.split()[0] for line in lines(output) if line.split()), ctx.only)
        if matches:
            ctx.findings.append("scoop packages: " + ", ".join(matches))
            run(ctx, "scoop update", ["scoop", "update"], mutate=True, timeout=1200)
            for package in matches:
                run(ctx, f"scoop update {package}", ["scoop", "update", package], mutate=True, timeout=1800)
        else:
            ctx.findings.append("No matching scoop AI packages found.")
    else:
        ctx.findings.append("scoop not found.")

    if have("choco"):
        output = run(ctx, "choco list local", ["choco", "list", "--local-only"], timeout=180).stdout
        matches = matching_names((line.split()[0] for line in lines(output) if line.split()), ctx.only)
        if matches:
            ctx.findings.append("choco packages: " + ", ".join(matches))
            for package in matches:
                run(ctx, f"choco upgrade {package}", ["choco", "upgrade", package, "-y"], mutate=True, timeout=1800)
        else:
            ctx.findings.append("No matching choco AI packages found.")
    else:
        ctx.findings.append("choco not found.")


def detect_skills(ctx: Context) -> None:
    skill_dirs = [
        Path.home() / ".codex" / "skills",
        Path.home() / ".agents" / "skills",
        Path.home() / ".claude" / "skills",
    ]
    for path in load_supported_agent_skill_dirs():
        if path not in skill_dirs:
            skill_dirs.append(path)
    existing = [path for path in skill_dirs if path.exists()]
    if existing:
        ctx.findings.append("Skill directories: " + ", ".join(str(path) for path in existing))
    else:
        ctx.findings.append("No common local agent skill directories found.")

    if have("npx"):
        run(ctx, "npx skills upgrade", ["npx", "-y", "skills", "upgrade"], mutate=True, timeout=1800)
    else:
        ctx.findings.append("npx not found; skipped npx skills upgrade.")


def detect_direct_apps(ctx: Context) -> None:
    if ctx.platform != "macos":
        ctx.findings.append(f"Skipped direct macOS app checks on {ctx.platform}.")
        return
    app_names = [
        "Antigravity.app",
        "Claude.app",
        "Cursor.app",
        "Devin.app",
        "Windsurf.app",
    ]
    app_roots = [Path("/Applications"), Path.home() / "Applications"]
    found = []
    for root in app_roots:
        for app_name in app_names:
            path = root / app_name
            if path.exists() and matches_filter(app_name, ctx.only):
                found.append(str(path))
    if found:
        ctx.findings.append("Direct GUI apps found; use in-app updater if not managed by Homebrew: " + ", ".join(found))
    else:
        ctx.findings.append("No matching direct GUI apps found outside package-manager checks.")


def write_reports(ctx: Context) -> tuple[Path, Path]:
    ctx.report_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    md_path = ctx.report_dir / f"ai-upgrade-report-{stamp}.md"
    json_path = ctx.report_dir / f"ai-upgrade-report-{stamp}.json"

    payload = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "apply": ctx.apply,
        "platform": ctx.platform,
        "only": sorted(ctx.only),
        "findings": ctx.findings,
        "results": [
            {
                "label": item.label,
                "command": item.command,
                "returncode": item.returncode,
                "skipped": item.skipped,
                "note": item.note,
                "stdout": item.stdout,
                "stderr": item.stderr,
            }
            for item in ctx.results
        ],
    }
    json_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    mode = "APPLY" if ctx.apply else "DRY RUN"
    sections = [
        f"# AI Upgrade Report ({mode})",
        "",
        f"Generated: {payload['generated_at']}",
        "",
        "## Findings",
        "",
    ]
    sections.extend(f"- {finding}" for finding in ctx.findings)
    sections.extend(["", "## Commands", ""])
    for item in ctx.results:
        status = "skipped" if item.skipped else item.returncode
        sections.extend(
            [
                f"### {item.label}",
                "",
                f"- Command: `{shell_join(item.command)}`",
                f"- Status: `{status}`",
                f"- Note: {item.note or 'none'}",
                "",
            ]
        )
        if item.stdout:
            sections.extend(["Stdout:", "", "```text", item.stdout.strip(), "```", ""])
        if item.stderr:
            sections.extend(["Stderr:", "", "```text", item.stderr.strip(), "```", ""])
    md_path.write_text("\n".join(sections), encoding="utf-8")
    return md_path, json_path


def planned_commands(ctx: Context) -> list[dict]:
    return [
        {
            "label": item.label,
            "command": item.command,
            "source_status": "dry-run-skipped" if item.skipped else item.returncode,
        }
        for item in ctx.results
        if item.skipped
    ]


def write_plan_json(ctx: Context, path: Path) -> None:
    payload = {
        "schema": 1,
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "platform": ctx.platform,
        "only": sorted(ctx.only),
        "commands": planned_commands(ctx),
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def load_plan_commands(path: Path) -> list[dict]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if payload.get("schema") != 1:
        raise ValueError(f"Unsupported plan schema in {path}")
    commands = payload.get("commands")
    if not isinstance(commands, list):
        raise ValueError(f"Plan {path} must contain a commands list")
    for item in commands:
        if not isinstance(item, dict) or not isinstance(item.get("label"), str) or not isinstance(item.get("command"), list):
            raise ValueError(f"Plan {path} contains an invalid command entry")
        if not all(isinstance(part, str) for part in item["command"]):
            raise ValueError(f"Plan {path} contains a non-string command part")
    return commands


def apply_plan(ctx: Context, path: Path) -> None:
    ctx.findings.append(f"Applying reviewed plan: {path}")
    for item in load_plan_commands(path):
        run(ctx, f"plan: {item['label']}", item["command"], mutate=True, timeout=1800)


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="Run upgrade commands. Default is dry-run planning.")
    parser.add_argument("--apply-plan", type=Path, help="Execute commands from a reviewed plan JSON instead of discovering upgrades.")
    parser.add_argument("--only", default="", help="Comma-separated tool name filters, such as claude,codex,windsurf.")
    parser.add_argument("--plan-json", type=Path, help="Write dry-run planned upgrade commands to this JSON file for agent review.")
    parser.add_argument("--postcheck", action="store_true", help="Annotate the report as a post-upgrade verification pass.")
    parser.add_argument("--platform", choices=["auto", "macos", "windows", "linux", "other"], default="auto", help="Override platform detection.")
    return parser.parse_args(argv)


def main(argv: list[str]) -> int:
    args = parse_args(argv)
    only = {part.strip().lower() for part in args.only.split(",") if part.strip()}
    ctx = Context(apply=args.apply or args.apply_plan is not None, only=only, platform=normalize_platform(args.platform))

    if args.postcheck:
        ctx.findings.append("Postcheck mode: verify the report for remaining outdated tools, failures, and manual steps.")

    if args.apply_plan:
        apply_plan(ctx, args.apply_plan)
    else:
        detect_homebrew(ctx)
        detect_windows_package_managers(ctx)
        detect_npm_like(ctx, "npm", ["npm", "list", "-g", "--depth=0", "--parseable"], ["npm", "install", "-g", "{package}@latest"])
        detect_npm_like(ctx, "pnpm", ["pnpm", "list", "-g", "--depth=0"], ["pnpm", "add", "-g", "{package}@latest"])
        detect_npm_like(ctx, "yarn", ["yarn", "global", "list", "--depth=0"], ["yarn", "global", "add", "{package}@latest"])
        detect_python_tools(ctx)
        detect_cargo(ctx)
        detect_extensions(ctx)
        detect_skills(ctx)
        detect_direct_apps(ctx)

    md_path, json_path = write_reports(ctx)
    if args.plan_json:
        write_plan_json(ctx, args.plan_json)
        print(f"Plan JSON: {args.plan_json}")
    print(f"Markdown report: {md_path}")
    print(f"JSON report: {json_path}")

    failed = [item for item in ctx.results if item.returncode not in (None, 0)]
    return 1 if failed and ctx.apply else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
