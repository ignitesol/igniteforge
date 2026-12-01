#!/usr/bin/env python3
"""CLI for initializing and checking AI tooling configuration folders."""

import argparse
import hashlib
import subprocess
import json
import os
import re
import shutil
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

from tools.validate_system_files import SYSTEM_FILE_RULES, validate_system_file

try:
    import questionary
except ImportError:
    questionary = None

# Root folders managed by this setup tool.
MANAGED_FOLDERS: List[str] = [".github", ".codex", ".claude"]

# Shared templates folder copied into every managed root folder.
COMMON_FOLDER = "common"

# Repo-root templates folder copied directly into the target project root.
ROOT_FOLDER = "root"

# Seed-only repo files are scaffolded once and then preserved for repo owners.
SEED_ONLY_PREFIXES: Tuple[str, ...] = (".ai-dev/",)

# Brand title used at the top of every CLI run output.
BRAND_TITLE = "IGNITEFORGE"

# Fixed menu width keeps banners and output panels visually aligned.
MENU_WIDTH = 72

# Script path used in next-action hints.
_SCRIPT_PATH = Path(__file__).resolve()


def _cli_prefix() -> str:
    """Return the command prefix for next-action hints."""
    return f"{sys.executable} {_SCRIPT_PATH}"


# Resolve template folder next to this script.
TEMPLATE_ROOT = Path(__file__).resolve().parent / "templates"

# Supported console output styles.
OUTPUT_STYLES = ["pretty", "minimal"]

# ANSI color palette for state labels in pretty mode.
ANSI_COLORS: Dict[str, str] = {
    "reset": "\033[0m",
    "green": "\033[32m",
    "yellow": "\033[33m",
    "blue": "\033[34m",
    "cyan": "\033[36m",
    "red": "\033[31m",
    "dim": "\033[2m",
    "bold": "\033[1m",
    "bold_cyan": "\033[1;36m",
    "bold_green": "\033[1;32m",
    "bold_yellow": "\033[1;33m",
    "bold_red": "\033[1;31m",
    "bold_blue": "\033[1;34m",
}

# Per-state icon and color mapping used by pretty output rendering.
STATE_DECORATION: Dict[str, Dict[str, str]] = {
    "OK": {"icon": "=", "color": "green"},
    "EXISTS": {"icon": "=", "color": "green"},
    "CREATE": {"icon": "+", "color": "blue"},
    "UPDATE": {"icon": "~", "color": "cyan"},
    "SKIP-OUTDATED": {"icon": "!", "color": "yellow"},
    "DELETE": {"icon": "-", "color": "cyan"},
    "PRESERVE": {"icon": "!", "color": "yellow"},
    "MISSING": {"icon": "x", "color": "red"},
    "OUTDATED": {"icon": "!", "color": "yellow"},
}


def _supports_color(no_color: bool) -> bool:
    """Return true when ANSI colors should be enabled for this run."""
    # Only enable color for interactive terminals unless explicitly disabled.
    return (not no_color) and sys.stdout.isatty()


def _colorize(text: str, color: str, use_color: bool) -> str:
    """Wrap text with ANSI color escape codes when enabled."""
    if not use_color:
        return text
    return f"{ANSI_COLORS[color]}{text}{ANSI_COLORS['reset']}"


def _tty_hint(text: str) -> str:
    """Dim hint text for interactive prompts (TTY-only). Return plain text when not a TTY."""
    if not sys.stdout.isatty():
        return text
    return f"{ANSI_COLORS['dim']}{text}{ANSI_COLORS['reset']}"


def _tty_title(text: str) -> str:
    """Bold cyan title text for interactive prompts (TTY-only). Return plain when not a TTY."""
    if not sys.stdout.isatty():
        return text
    return f"{ANSI_COLORS['bold_cyan']}{text}{ANSI_COLORS['reset']}"


def _tty_metric(label: str, value: int, color: str) -> str:
    """Color one dashboard number so important counts are easy to spot."""
    if not sys.stdout.isatty():
        return f"{label}: {value}"
    return (
        f"{ANSI_COLORS['dim']}{label}:{ANSI_COLORS['reset']} "
        f"{ANSI_COLORS[color]}{value}{ANSI_COLORS['reset']}"
    )


def _tty_labeled_value(label: str, value: str, color: str) -> str:
    """Color a dashboard value while leaving its label quiet and readable."""
    if not sys.stdout.isatty():
        return f"{label}: {value}"
    return (
        f"{ANSI_COLORS['dim']}{label}:{ANSI_COLORS['reset']} "
        f"{ANSI_COLORS[color]}{value}{ANSI_COLORS['reset']}"
    )


def _render_menu_hint(text: str) -> str:
    """Dim normal hints but keep pre-colored dashboard summaries readable."""
    if "\033[" in text:
        return text
    return _tty_hint(text)


def _menu_title(label: str, help_text: str) -> List[Tuple[str, str]]:
    """Return a styled menu title with a visually separated help segment."""
    return [
        ("bold", label),
        ("fg:ansibrightblack", "    "),
        ("fg:ansibrightblack", help_text),
    ]


def _questionary_style() -> object:
    """Return one shared prompt style so every TUI screen feels consistent."""
    if questionary is None:
        return None
    return questionary.Style(
        [
            ("qmark", "fg:ansicyan bold"),
            ("question", "fg:ansiwhite bold"),
            ("answer", "fg:ansigreen bold"),
            ("pointer", "fg:ansicyan bold"),
            ("highlighted", "fg:ansicyan bold"),
            ("selected", "fg:ansigreen"),
            ("separator", "fg:ansibrightblack"),
            ("instruction", "fg:ansibrightblack"),
            ("text", "fg:ansiwhite"),
            ("disabled", "fg:ansibrightblack"),
        ]
    )


def _clear_screen() -> None:
    """Clear the terminal screen when running in a TTY."""
    if sys.stdout.isatty():
        # ANSI clear screen and move cursor home
        print("\033[H\033[J", end="")


def _print_menu_banner(
    title: str,
    hints: List[str] = None,
    nav_hint: str = "↑/↓ move  Space toggle  Enter confirm  Ctrl-C cancel",
) -> None:
    """Print a consistent banner for interactive menus to visually separate menus from output.

    Clears the screen first so menus start in a predictable place and prints an
    optional navigation hint for users unfamiliar with keyboard bindings.
    """
    _clear_screen()
    line = "=" * MENU_WIDTH
    print(line)
    print(f"  {_tty_title(BRAND_TITLE)}")
    print(f"  {_tty_title(title)}")
    if hints:
        for h in hints:
            print(f"  {_render_menu_hint(h)}")
    # Helpful navigation hint for checkbox/select menus.
    if nav_hint:
        print()
        print(f"  {_tty_hint(nav_hint)}")
    print(line)
    print()


def _pause_after_interactive_output() -> None:
    """Let people read command output before the next menu clears the screen."""
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        return
    line = "=" * MENU_WIDTH
    print()
    print(line)
    print(_tty_hint("End of command output"))
    print(line)
    print()
    try:
        input(_tty_hint("Press Enter to return to the menu... "))
    except EOFError:
        return


def _format_event(state: str, value: str, output_style: str, use_color: bool) -> str:
    """Format a single state/value entry for console output."""
    if output_style == "minimal":
        # Keep minimal mode dense and grep-friendly.
        return f"{state}:{value}"

    decoration = STATE_DECORATION[state]
    token = f"[{decoration['icon']}] [{state}]"
    token = _colorize(token, decoration["color"], use_color)
    return f"{token} {value}"


def _render_branded_header(command_label: str, output_style: str) -> List[str]:
    """Render a branded banner shown once per command run."""
    if output_style == "minimal":
        # Keep minimal mode as a one-line branded prefix.
        return [f"{BRAND_TITLE} :: {command_label}"]

    # Keep the header width stable so output looks consistent across commands.
    line = "=" * MENU_WIDTH
    return [line, BRAND_TITLE, command_label, line]


def _render_section(title: str, lines: List[str], output_style: str) -> List[str]:
    """Render a console section with an indented body."""
    rendered: List[str] = [title]
    if output_style == "minimal":
        rendered.extend(lines)
        return rendered

    # Keep body lines indented while leaving intentional spacer lines clean.
    rendered.extend("" if line == "" else f"  {line}" for line in lines)
    return rendered


def _render_summary(label: str, counts: Dict[str, int]) -> str:
    """Render a compact summary line from count values."""
    # Use deterministic key ordering from input dict construction.
    parts = [f"{key}={value}" for key, value in counts.items()]
    return f"{label}: " + ", ".join(parts)


def list_template_mappings(
    template_root: Path = TEMPLATE_ROOT,
) -> Dict[str, Path]:
    """Map destination project paths to source template files."""
    mappings: Dict[str, Path] = {}
    common_root = template_root / COMMON_FOLDER
    common_files: List[Path] = []

    # Collect shared files once so they can be applied to every folder.
    if common_root.exists():
        common_files = [path for path in common_root.rglob("*") if path.is_file()]

    # Build destination mapping for each managed folder.
    for folder in MANAGED_FOLDERS:
        folder_root = template_root / folder
        if not folder_root.exists():
            raise FileNotFoundError(f"Missing template folder: {folder_root}")

        # Apply shared templates into each managed root folder.
        for file_path in common_files:
            relative_path = file_path.relative_to(common_root).as_posix()
            destination_path = f"{folder}/{relative_path}"
            mappings[destination_path] = file_path

        # Apply folder-specific templates and allow them to override shared paths.
        for file_path in folder_root.rglob("*"):
            if file_path.is_file():
                relative_path = file_path.relative_to(folder_root).as_posix()
                destination_path = f"{folder}/{relative_path}"
                mappings[destination_path] = file_path

    root_template_dir = template_root / ROOT_FOLDER
    if root_template_dir.exists():
        # Copy repo-root scaffolding files (for example docs/ai-sdlc/*) directly.
        for file_path in root_template_dir.rglob("*"):
            if file_path.is_file():
                relative_path = file_path.relative_to(root_template_dir).as_posix()
                mappings[relative_path] = file_path

    if not mappings:
        raise FileNotFoundError("No template files found under managed folders.")

    return dict(sorted(mappings.items(), key=lambda item: item[0]))


def list_template_files(template_root: Path = TEMPLATE_ROOT) -> List[str]:
    """Return sorted destination file paths managed by this tool."""
    return list(list_template_mappings(template_root).keys())


# Manifest file name stored at the project root.
MANIFEST_FILE = ".ai-tooling.json"

# Human-readable IgniteForge version stored in this repository.
VERSION_FILE = "VERSION"

# Local project registry stored beside this setup script.
# Retain the filename so existing registered projects remain discoverable.
REGISTRY_FILE = ".dev-kit-registry.local.json"

# AI SDLC context files for portable system metadata and machine-local repo paths.
AI_SDLC_CONFIG_FILE = ".ai-dev/ai-sdlc.json"
AI_SDLC_LOCAL_CONFIG_FILE = ".ai-dev/ai-sdlc.local.json"

# Regex to extract skill name from destination paths like .github/skills/<name>/...
_SKILL_PATH_RE = re.compile(r"^\.(?:github|codex|claude)/skills/([^/]+)/")

# Old skill names still work so saved project selections survive this rename.
LEGACY_SKILL_NAMES = {
    "ai-sdlc-design-review": "ai-sdlc-design-author",
    "ai-sdlc-ux-design-review": "ai-sdlc-ux-handoff-author",
}


def canonical_skill_names(names: List[str], available_skills: List[str]) -> List[str]:
    """Replace known old names with current names and keep each selection once."""
    available = set(available_skills)
    resolved: List[str] = []
    for name in names:
        replacement = LEGACY_SKILL_NAMES.get(name, name)
        # Use the old name when a custom template set has no renamed skill.
        current = replacement if replacement in available else name
        if current not in resolved:
            resolved.append(current)
    return resolved


def classify_path(dest_path: str) -> Tuple[str, Optional[str]]:
    """Classify a destination path as ('skill', skill_name) or ('core', None)."""
    m = _SKILL_PATH_RE.match(dest_path)
    if m:
        return ("skill", m.group(1))
    return ("core", None)


def discover_skills(
    template_root: Path = TEMPLATE_ROOT,
) -> List[str]:
    """Return sorted list of skill names available in the template set."""
    skills: Set[str] = set()
    for dest_path in list_template_mappings(template_root):
        kind, name = classify_path(dest_path)
        if kind == "skill" and name:
            skills.add(name)
    return sorted(skills)


def filter_mappings(
    mappings: Dict[str, Path],
    skills_scope: Optional[List[str]] = None,
    include_core: bool = True,
    include_skills: bool = True,
) -> Dict[str, Path]:
    """Filter template mappings by skill scope.

    skills_scope semantics:
      None  – include everything (all skills + core)
      []    – include only core files (no skills)
      [names...] – include core files + only named skills
    """
    if include_core and include_skills and skills_scope is None:
        return mappings
    available = sorted(
        {
            name
            for dest in mappings
            for kind, name in [classify_path(dest)]
            if kind == "skill" and name is not None
        }
    )
    # Accept old names from callers while matching the new template folders.
    allowed = set(canonical_skill_names(skills_scope or [], available))
    filtered: Dict[str, Path] = {}
    for dest, src in mappings.items():
        kind, name = classify_path(dest)
        if kind == "core":
            if include_core:
                filtered[dest] = src
        elif include_skills and (skills_scope is None or name in allowed):
            filtered[dest] = src
    return filtered


def read_manifest(base_dir: Path) -> Optional[Dict]:
    """Read the project manifest or return None if absent/malformed."""
    manifest_path = base_dir / MANIFEST_FILE
    if not manifest_path.exists():
        return None
    try:
        data = json.loads(manifest_path.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            return data
    except (json.JSONDecodeError, OSError):
        pass
    return None


def write_manifest(base_dir: Path, selected_skills: Any) -> None:
    """Persist selected skill scope to the project manifest."""
    manifest_path = base_dir / MANIFEST_FILE
    # Preserve future or user-owned keys so older helper calls do not erase metadata.
    data = read_manifest(base_dir) or {}
    data["selected_skills"] = selected_skills
    manifest_path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


# Where skills are installed: inside the target repo (default) or per-user folders.
SKILLS_LOCATIONS: Tuple[str, ...] = ("repo", "global")

# Per-developer layout choices; Git-excluded so one person's setup never reaches the team.
LOCAL_MANIFEST_FILE = ".ai-tooling.local.json"


@dataclass(frozen=True)
class Layout:
    """Where one project's skills and AI SDLC workspace files are installed."""

    repo_root: Path
    skills_location: str = "repo"
    # Raw manifest value; None means the workspace is the repo root.
    workspace_setting: Optional[str] = None

    @property
    def workspace_root(self) -> Path:
        """Return the folder that holds .ai-dev/, docs/ai-sdlc/, and tools/."""
        if self.workspace_setting is None:
            return self.repo_root
        return _resolve_workspace_path(self.repo_root, self.workspace_setting)

    @property
    def global_skills(self) -> bool:
        return self.skills_location == "global"

    @property
    def external_workspace(self) -> bool:
        return self.workspace_root.resolve() != self.repo_root.resolve()


def _resolve_workspace_path(repo_root: Path, value: str) -> Path:
    """Resolve a workspace setting against the repo root, expanding `~`."""
    path = Path(value).expanduser()
    return (path if path.is_absolute() else repo_root / path).resolve()


def global_skill_homes() -> Dict[str, Path]:
    """Return the per-user skills folder used for each assistant in global mode."""
    claude_home = Path(
        os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude"
    ).expanduser()
    # Codex and Copilot both read ~/.agents/skills, so one shared copy avoids duplicates.
    agents_skills = Path.home() / ".agents" / "skills"
    return {
        ".claude": claude_home / "skills",
        ".codex": agents_skills,
        ".github": agents_skills,
    }


def read_layout(
    base_dir: Path,
    skills_location: Optional[str] = None,
    workspace: Optional[str] = None,
) -> Layout:
    """Return the project layout from the local manifest, overridden by CLI values."""
    local = _read_json_object(base_dir / LOCAL_MANIFEST_FILE) or {}
    location = skills_location or local.get("skills_location")
    if location not in SKILLS_LOCATIONS:
        location = "repo"
    setting = workspace if workspace is not None else local.get("workspace_root")
    if not isinstance(setting, str) or not setting.strip():
        setting = None
    elif _resolve_workspace_path(base_dir, setting) == base_dir.resolve():
        # Pointing the workspace at the repo itself restores the default layout.
        setting = None
    return Layout(base_dir, location, setting)


def save_layout(layout: Layout) -> None:
    """Persist non-default layout keys in the local manifest; remove it when empty."""
    local_path = layout.repo_root / LOCAL_MANIFEST_FILE
    local = _read_json_object(local_path) or {}
    if layout.global_skills:
        local["skills_location"] = layout.skills_location
    else:
        local.pop("skills_location", None)
    if layout.workspace_setting is None:
        local.pop("workspace_root", None)
    else:
        local["workspace_root"] = layout.workspace_setting
    if local:
        _write_json_object(local_path, local)
    elif local_path.exists():
        # The default layout needs no local file.
        local_path.unlink()


def workspace_dir(base_dir: Path) -> Path:
    """Return the AI SDLC workspace folder configured for a project."""
    return read_layout(base_dir).workspace_root


def destination_for(relative_path: str, layout: Layout) -> Optional[Path]:
    """Return where a template file is installed, or None when the layout skips it."""
    top = relative_path.split("/", 1)[0]
    if top not in MANAGED_FOLDERS:
        # Repo-root templates (.ai-dev/, docs/ai-sdlc/, tools/) belong to the workspace.
        return layout.workspace_root / relative_path
    if classify_path(relative_path)[0] == "skill":
        if layout.global_skills:
            return global_skill_homes()[top] / relative_path.split("/skills/", 1)[1]
        return layout.repo_root / relative_path
    if layout.global_skills:
        # Global mode keeps assistant folders out of the repo entirely.
        return None
    if relative_path == ".github/copilot-agent.yml" and layout.external_workspace:
        # Copilot's additionalContext paths are repo-relative and cannot follow the docs.
        return None
    return layout.repo_root / relative_path


def display_path(path: Path, layout: Layout) -> str:
    """Show repo files as today and other files relative to home when possible."""
    for root, prefix in ((layout.repo_root.resolve(), ""), (Path.home(), "~/")):
        try:
            return prefix + path.resolve().relative_to(root).as_posix()
        except ValueError:
            continue
    return str(path)


def planned_files(
    template_mappings: Dict[str, Path], layout: Layout
) -> List[Tuple[str, Path, Path, str]]:
    """Return (display path, destination, template, template path) per installed file."""
    planned: List[Tuple[str, Path, Path, str]] = []
    seen: Dict[Path, Tuple[str, Path]] = {}
    for relative_path, template_path in template_mappings.items():
        destination = destination_for(relative_path, layout)
        if destination is None:
            continue
        if destination in seen:
            # Codex and Copilot share one global folder, so their shared files appear once.
            first_path, first_template = seen[destination]
            if first_template.read_bytes() != template_path.read_bytes():
                raise ValueError(
                    f"{first_path} and {relative_path} both install to {destination} "
                    "with different content; global skills need identical shared files."
                )
            continue
        seen[destination] = (relative_path, template_path)
        planned.append(
            (display_path(destination, layout), destination, template_path, relative_path)
        )
    return planned


def describe_layout(layout: Layout) -> List[str]:
    """Return human-readable lines for a non-default layout, or none for the default."""
    lines: List[str] = []
    if layout.global_skills:
        homes = global_skill_homes()
        claude_hint = (
            "" if os.environ.get("CLAUDE_CONFIG_DIR") else " (set CLAUDE_CONFIG_DIR if Claude uses another config folder)"
        )
        lines.append(f"Claude skills: {display_path(homes['.claude'], layout)}{claude_hint}")
        lines.append(f"Codex/Copilot skills: {display_path(homes['.codex'], layout)}")
    if layout.external_workspace:
        lines.append(f"Workspace: {layout.workspace_root}")
    return lines


def stale_location_notes(layout: Layout) -> List[str]:
    """Point out files left in the repo after switching to a non-default layout."""
    notes: List[str] = []
    repo = layout.repo_root
    if layout.global_skills:
        names = discover_skills()
        leftover = [
            f"{f}/skills"
            for f in MANAGED_FOLDERS
            if any((repo / f / "skills" / name).is_dir() for name in names)
        ]
        if leftover:
            notes.append(
                f"Repo skill folders remain ({', '.join(leftover)}); remove IgniteForge skills there manually."
            )
    if layout.external_workspace:
        leftover = [p for p in (".ai-dev", "docs/ai-sdlc") if (repo / p).is_dir()]
        if leftover:
            notes.append(
                f"Repo still has {', '.join(leftover)}; move these to {layout.workspace_root} manually."
            )
    return notes


def _git_exclude_path(repo_root: Path) -> Optional[Path]:
    """Return the repo's info/exclude file, or None when it is not a Git checkout."""
    try:
        result = subprocess.run(
            ["git", "-C", str(repo_root), "rev-parse", "--git-path", "info/exclude"],
            check=False,
            capture_output=True,
            text=True,
        )
    except OSError:
        return None
    if result.returncode != 0 or not result.stdout.strip():
        return None
    path = Path(result.stdout.strip())
    # Git prints a path relative to the -C directory for ordinary checkouts.
    return path if path.is_absolute() else repo_root / path


def exclude_patterns(layout: Layout) -> List[str]:
    """Return the anchored .git/info/exclude rules a layout needs."""
    patterns: List[str] = []
    if layout.global_skills or layout.external_workspace:
        patterns.append(f"/{LOCAL_MANIFEST_FILE}")
    if layout.external_workspace:
        # With docs elsewhere, the shared manifest is the only other IgniteForge file.
        patterns.append(f"/{MANIFEST_FILE}")
    return patterns


def missing_exclude_patterns(repo_root: Path, patterns: List[str]) -> List[str]:
    """Return exclude rules absent from a Git repo; none when it is not a Git repo."""
    exclude_path = _git_exclude_path(repo_root)
    if exclude_path is None:
        return []
    existing = exclude_path.read_text(encoding="utf-8") if exclude_path.exists() else ""
    lines = {line.strip() for line in existing.splitlines()}
    # Accept the unanchored spelling a user may already have added by hand.
    return [p for p in patterns if p not in lines and p.lstrip("/") not in lines]


def ensure_excluded(repo_root: Path, patterns: List[str]) -> List[str]:
    """Append missing rules to .git/info/exclude; return the rules added."""
    missing = missing_exclude_patterns(repo_root, patterns)
    if not missing:
        return []
    exclude_path = _git_exclude_path(repo_root)
    assert exclude_path is not None
    exclude_path.parent.mkdir(parents=True, exist_ok=True)
    existing = exclude_path.read_text(encoding="utf-8") if exclude_path.exists() else ""
    separator = "\n" if existing and not existing.endswith("\n") else ""
    with exclude_path.open("a", encoding="utf-8") as fh:
        fh.write(separator + "\n".join(missing) + "\n")
    return missing


def _utc_now_iso() -> str:
    """Return a portable timestamp for manifests and registry entries."""
    # UTC avoids machine timezone differences between Ubuntu and macOS users.
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _dev_kit_root() -> Path:
    """Return the repository root that contains this setup script."""
    return Path(__file__).resolve().parent


def read_dev_kit_version() -> str:
    """Read the IgniteForge release version or return a development fallback."""
    version_path = _dev_kit_root() / VERSION_FILE
    if not version_path.exists():
        return "0.0.0-dev"
    version = version_path.read_text(encoding="utf-8").strip()
    return version or "0.0.0-dev"


def _dashboard_dev_kit_hint() -> str:
    """Show this checkout's version and the remote check result in the dashboard."""
    # Direct Python launches have no launcher check result, so state that plainly.
    # Older launchers use this environment key to share their update-check result.
    release_status = os.environ.get("IGNITE_DEV_KIT_UPGRADE_STATUS", "Not checked")
    # Color the result by urgency so an available upgrade is visible at a glance.
    status_color = (
        "bold_green"
        if release_status == "Latest"
        else (
            "bold_yellow"
            if release_status.startswith("Upgrade available")
            else "bold_red"
        )
    )
    return (
        f"{_tty_labeled_value('IgniteForge version', read_dev_kit_version(), 'bold_blue')}  "
        f"{_tty_labeled_value('Release status', release_status, status_color)}"
    )


def read_dev_kit_commit() -> str:
    """Return the current git commit hash when this checkout has one."""
    try:
        result = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=_dev_kit_root(),
            check=True,
            capture_output=True,
            text=True,
        )
    except (OSError, subprocess.CalledProcessError):
        return "unknown"
    return result.stdout.strip() or "unknown"


def current_dev_kit_metadata() -> Dict[str, str]:
    """Return the version identity written into target project manifests."""
    return {
        "version": read_dev_kit_version(),
        "commit": read_dev_kit_commit(),
        "source": str(_dev_kit_root()),
    }


def update_manifest_dev_kit_metadata(
    base_dir: Path,
    selected_skills: Optional[Any] = None,
    mark_initialized: bool = False,
) -> Dict[str, Any]:
    """Merge current IgniteForge metadata into a target project's manifest."""
    manifest = read_manifest(base_dir) or {}
    if selected_skills is not None:
        manifest["selected_skills"] = selected_skills

    metadata = current_dev_kit_metadata()
    # Keep the stored key compatible with projects initialized before the command rename.
    existing = manifest.get("dev_kit", {})
    dev_kit = dict(existing) if isinstance(existing, dict) else {}
    if mark_initialized and "initialized_at" not in dev_kit:
        dev_kit["initialized_at"] = _utc_now_iso()
    elif "initialized_at" not in dev_kit:
        # Legacy projects get a timestamp when we first touch their manifest.
        dev_kit["initialized_at"] = _utc_now_iso()

    dev_kit.update(metadata)
    dev_kit["last_synced_at"] = _utc_now_iso()
    manifest["dev_kit"] = dev_kit
    _write_json_object(base_dir / MANIFEST_FILE, manifest)
    return manifest


def _read_json_object(path: Path) -> Optional[Dict[str, Any]]:
    """Read a JSON object from disk or return None when it is absent or invalid."""
    if not path.exists():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return None
    return data if isinstance(data, dict) else None


def _write_json_object(path: Path, data: Dict[str, Any]) -> None:
    """Write a JSON object with stable formatting for reviewable config diffs."""
    # Ensure parent directories exist before writing first-run AI SDLC context files.
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def read_ai_sdlc_config(base_dir: Path) -> Optional[Dict[str, Any]]:
    """Read the target repo AI SDLC context config, if one has been configured."""
    return _read_json_object(base_dir / AI_SDLC_CONFIG_FILE)


def read_ai_sdlc_local_config(base_dir: Path) -> Optional[Dict[str, Any]]:
    """Read machine-local AI SDLC repo paths, if they have been configured."""
    return _read_json_object(base_dir / AI_SDLC_LOCAL_CONFIG_FILE)


def _path_relative_to_parent(base_dir: Path, target_path: Path) -> str:
    """Return a portable relative path from base_dir to target_path."""
    # Use os.path.relpath through Path-compatible strings without adding a new dependency.
    return os.path.relpath(
        str(target_path.resolve()),
        start=str(base_dir.resolve()),
    )


def write_system_participants(
    base_dir: Path,
    participants: Dict[str, Dict[str, str]],
) -> None:
    """Write checked-in logical system participants without local repo identity."""
    participant_list = [
        {"repo_id": participant_id, "role": data.get("role", "")}
        for participant_id, data in sorted(participants.items())
    ]
    _write_json_object(
        base_dir / AI_SDLC_CONFIG_FILE, {"participants": participant_list}
    )


def _participant_ids(participants: Any) -> List[str]:
    """Return participant repo ids from either current list schema or legacy object schema."""
    if isinstance(participants, list):
        ids = [
            item.get("repo_id")
            for item in participants
            if isinstance(item, dict) and isinstance(item.get("repo_id"), str)
        ]
        return sorted(set(ids))
    if isinstance(participants, dict):
        return sorted(str(repo_id) for repo_id in participants)
    return []


def _participant_map(participants: Any) -> Dict[str, Dict[str, str]]:
    """Return participant metadata keyed by repo id from current or legacy schema."""
    if isinstance(participants, list):
        mapped: Dict[str, Dict[str, str]] = {}
        for item in participants:
            if not isinstance(item, dict):
                continue
            repo_id = item.get("repo_id")
            if not isinstance(repo_id, str):
                continue
            mapped[repo_id] = {"role": str(item.get("role", ""))}
        return mapped
    if isinstance(participants, dict):
        mapped = {}
        for repo_id, data in participants.items():
            role = data.get("role", "") if isinstance(data, dict) else ""
            mapped[str(repo_id)] = {"role": str(role)}
        return mapped
    return {}


def update_participant_entries(
    base_dir: Path,
    new_participants: Dict[str, Dict[str, str]],
) -> None:
    """Merge participant entries into the checked-in AI SDLC config."""
    config = read_ai_sdlc_config(base_dir)
    if config is None:
        return
    participants = _participant_map(_configured_participants(config))
    participants.update(new_participants)
    config["participants"] = [
        {"repo_id": participant_id, "role": data.get("role", "")}
        for participant_id, data in sorted(participants.items())
    ]
    _write_json_object(base_dir / AI_SDLC_CONFIG_FILE, config)


def _configured_participants(config: Dict[str, Any]) -> Any:
    """Return participants from current or legacy AI SDLC config shapes."""
    if "participants" in config:
        return config.get("participants", [])
    ai_sdlc = config.get("ai_sdlc", {})
    if isinstance(ai_sdlc, dict):
        return ai_sdlc.get("participants", [])
    return []


def write_ai_sdlc_local_paths(
    base_dir: Path,
    repo_paths: Dict[str, Path],
) -> None:
    """Write machine-local participant repo paths that should not be committed."""
    local_config = read_ai_sdlc_local_config(base_dir) or {}
    existing_repos = local_config.get("ai_sdlc_local", {}).get("repos", {})
    repos = dict(existing_repos) if isinstance(existing_repos, dict) else {}
    repos = {
        **repos,
        **{
            repo_id: {"path": _path_relative_to_parent(base_dir, repo_path)}
            for repo_id, repo_path in sorted(repo_paths.items())
        },
    }
    _write_json_object(
        base_dir / AI_SDLC_LOCAL_CONFIG_FILE,
        {
            "ai_sdlc_local": {
                "description": "Machine-local repo paths for optional cross-repo inspection.",
                "repos": repos,
            }
        },
    )


def describe_ai_sdlc_context(base_dir: Path) -> List[str]:
    """Return human-readable lines describing the target AI SDLC context."""
    config = read_ai_sdlc_config(base_dir)
    if config is None:
        return [
            "System metadata: not configured",
            "Use the init menu's AI SDLC context option to set it up.",
        ]

    participant_ids = _participant_ids(_configured_participants(config))
    lines = [
        f"System metadata: configured",
        f"Config: {AI_SDLC_CONFIG_FILE}",
        f"Participants: {len(participant_ids)}",
    ]
    local_config = read_ai_sdlc_local_config(base_dir)
    local_repos = (
        local_config.get("ai_sdlc_local", {}).get("repos", {}) if local_config else {}
    )
    local_count = len(local_repos) if isinstance(local_repos, dict) else 0
    lines.append(f"Local paths: {local_count}")
    return lines


def system_file_readiness(base_dir: Path) -> List[Dict[str, Any]]:
    """Return whether each required AI system file contains real project guidance."""
    results: List[Dict[str, Any]] = []
    for rule in SYSTEM_FILE_RULES:
        file_path = base_dir / ".ai-dev" / rule.filename
        template_path = TEMPLATE_ROOT / ROOT_FOLDER / ".ai-dev" / rule.filename
        exists = file_path.is_file()
        missing_sections, has_todo_markers = validate_system_file(
            file_path, rule.required_sections
        )
        matches_template = (
            exists
            and template_path.is_file()
            and file_path.read_bytes() == template_path.read_bytes()
        )
        # A file is ready only after the scaffold is replaced with complete guidance.
        results.append(
            {
                "name": rule.filename,
                "path": f".ai-dev/{rule.filename}",
                "exists": exists,
                "matches_template": matches_template,
                "has_todo_markers": has_todo_markers,
                "missing_sections": missing_sections,
                "ready": (
                    exists
                    and not matches_template
                    and not has_todo_markers
                    and not missing_sections
                ),
                "modified_at": (
                    datetime.fromtimestamp(file_path.stat().st_mtime, timezone.utc)
                    .replace(microsecond=0)
                    .isoformat()
                    if exists
                    else None
                ),
            }
        )
    return results


def project_system_repositories(base_dir: Path) -> List[Dict[str, Any]]:
    """Combine admin-managed participants with this developer's local repo paths."""
    config = read_ai_sdlc_config(base_dir) or {}
    participants = _participant_map(_configured_participants(config))
    local_config = read_ai_sdlc_local_config(base_dir) or {}
    local_repos = local_config.get("ai_sdlc_local", {}).get("repos", {})
    local_repos = local_repos if isinstance(local_repos, dict) else {}
    repo_ids = sorted(set(participants) | {str(repo_id) for repo_id in local_repos})
    repositories: List[Dict[str, Any]] = []
    for repo_id in repo_ids:
        local_entry = local_repos.get(repo_id, {})
        local_path = local_entry.get("path") if isinstance(local_entry, dict) else None
        resolved_path = (
            str((base_dir / local_path).resolve())
            if isinstance(local_path, str) and local_path.strip()
            else None
        )
        repositories.append(
            {
                "repo_id": repo_id,
                "role": participants.get(repo_id, {}).get("role", ""),
                "admin_managed": repo_id in participants,
                "local_path": local_path,
                "resolved_path": resolved_path,
                "path_exists": bool(resolved_path and Path(resolved_path).is_dir()),
            }
        )
    return repositories


def map_local_system_repository(base_dir: Path, repo_id: str, repo_path: Path) -> None:
    """Map an admin-defined participant to a checkout on this developer's machine."""
    config = read_ai_sdlc_config(base_dir) or {}
    participant_ids = _participant_ids(_configured_participants(config))
    if repo_id not in participant_ids:
        raise ValueError(
            f"Unknown system participant: {repo_id}. An admin must add it first."
        )
    if not repo_path.resolve().is_dir():
        raise ValueError(f"Local repository path does not exist: {repo_path.resolve()}")
    write_ai_sdlc_local_paths(base_dir, {repo_id: repo_path.resolve()})


_REPO_ID_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")


def add_admin_system_participant(base_dir: Path, repo_id: str, role: str) -> None:
    """Add one checked-in participant after the caller confirms an admin change."""
    if not _REPO_ID_PATTERN.fullmatch(repo_id):
        raise ValueError(
            "Repo id must start with a letter or number and use only letters, numbers, dots, underscores, or hyphens."
        )
    if not role.strip():
        raise ValueError("Participant role is required.")
    config = read_ai_sdlc_config(base_dir) or {}
    participants = _participant_map(_configured_participants(config))
    participants[repo_id] = {"role": role.strip()}
    config["participants"] = [
        {"repo_id": participant_id, "role": data.get("role", "")}
        for participant_id, data in sorted(participants.items())
    ]
    _write_json_object(base_dir / AI_SDLC_CONFIG_FILE, config)


def resolve_skills_scope(
    cli_skills: Optional[str],
    manifest: Optional[Dict],
    available_skills: List[str],
) -> Optional[List[str]]:
    """Resolve the effective skill scope from CLI args and manifest.

    Returns None for 'all', [] for 'none', or a list of skill names.
    Raises ValueError for unknown skill names or invalid input.
    """
    raw: Optional[str] = None
    if cli_skills is not None:
        raw = cli_skills
    elif manifest is not None and "selected_skills" in manifest:
        stored = manifest["selected_skills"]
        if stored == "all":
            return None
        if stored == "none":
            return []
        if isinstance(stored, list):
            # Validate manifest entries against available skills.
            names = canonical_skill_names(
                [s for s in stored if isinstance(s, str)], available_skills
            )
            unknown = sorted(set(names) - set(available_skills))
            if unknown:
                return None
            return names if names else []
        return None

    if raw is None:
        return None

    if raw == "all":
        return None
    if raw == "none":
        return []

    names = [n.strip() for n in raw.split(",")]
    names = canonical_skill_names([n for n in names if n], available_skills)
    if not names:
        raise ValueError(
            "Invalid --skills value: expected 'all', 'none', or comma-separated skill names."
        )
    unknown = sorted(set(names) - set(available_skills))
    if unknown:
        raise ValueError(
            f"Unknown skill(s): {', '.join(unknown)}. "
            f"Available: {', '.join(available_skills)}"
        )
    return names


def _scope_label(skills_scope: Optional[List[str]], source: str) -> str:
    """Return a human-readable label describing the active skill scope."""
    if skills_scope is None:
        return f"all skills ({source})"
    if not skills_scope:
        return f"no skills ({source})"
    return f"skills: {', '.join(skills_scope)} ({source})"


def _selection_label(include_core: bool, include_skills: bool) -> str:
    """Return a human-readable label for the selected sync/status target."""
    if include_core and include_skills:
        return "AI SDLC/core docs/tooling + skills"
    if include_core:
        return "AI SDLC/core docs/tooling only"
    if include_skills:
        return "skills only"
    return "nothing selected"


def _scope_summary(
    skills_scope: Optional[List[str]],
    source: str,
    include_skills: bool,
) -> str:
    """Return the scope line shown in command output."""
    if not include_skills:
        return "not applicable (skills excluded)"
    return _scope_label(skills_scope, source)


def _manifest_scope_value(skills_scope: Optional[List[str]]) -> Any:
    """Return the manifest value used for the current skill selection."""
    if skills_scope is None:
        return "all"
    if not skills_scope:
        return "none"
    return skills_scope


def _is_file_up_to_date(file_path: Path, template_path: Path) -> bool:
    """Check if destination file content matches template content."""
    # Compare file bytes directly so this works for text and non-text files.
    return file_path.read_bytes() == template_path.read_bytes()


def _is_seed_only_path(relative_path: str) -> bool:
    """Return true when a path should only be created if it is missing."""
    # Preserve repo-specific operational constraints after the initial scaffold.
    return relative_path.startswith(SEED_ONLY_PREFIXES)


# Lines appended to .gitignore to keep IgniteForge-managed files local.
_GITIGNORE_SKILLS_HEADER = "# AI tooling skills (managed by IgniteForge)"
_LOCAL_AI_SDLC_IGNORE_PATTERN = ".ai-dev/ai-sdlc.local.json"


def managed_gitignore_patterns(template_mappings: Dict[str, Path]) -> List[str]:
    """Return exact managed skill directories plus the machine-local config."""
    skill_directories: Set[str] = set()
    for relative_path in template_mappings:
        kind, skill_name = classify_path(relative_path)
        if kind != "skill" or not skill_name:
            continue
        # Ignore only this installed skill so a project's own skills remain trackable.
        skill_root = relative_path.split("/skills/", maxsplit=1)[0]
        skill_directories.add(f"{skill_root}/skills/{skill_name}/")
    return sorted(skill_directories) + [_LOCAL_AI_SDLC_IGNORE_PATTERN]


def managed_skill_files(template_mappings: Dict[str, Path]) -> List[str]:
    """Return exact skill files supplied by the selected IgniteForge templates."""
    return sorted(
        relative_path
        for relative_path in template_mappings
        if classify_path(relative_path)[0] == "skill"
    )


_GITIGNORE_SKILLS_PATTERNS = managed_gitignore_patterns(list_template_mappings())


def gitignore_targets(
    template_mappings: Dict[str, Path], layout: Layout
) -> List[Tuple[Path, str, List[str]]]:
    """Return (folder, label prefix, patterns) for each .gitignore IgniteForge maintains."""
    patterns = managed_gitignore_patterns(template_mappings)
    skill_patterns = (
        []
        if layout.global_skills
        else [p for p in patterns if p != _LOCAL_AI_SDLC_IGNORE_PATTERN]
    )
    if not layout.external_workspace:
        return [(layout.repo_root, "", skill_patterns + [_LOCAL_AI_SDLC_IGNORE_PATTERN])]
    # The local config lives in the workspace, so its ignore rule does too.
    workspace_label = display_path(layout.workspace_root / ".gitignore", layout) + ": "
    return [
        (layout.repo_root, "", skill_patterns),
        (layout.workspace_root, workspace_label, [_LOCAL_AI_SDLC_IGNORE_PATTERN]),
    ]


def ensure_gitignore_excludes_skills(
    base_dir: Path, patterns: Optional[List[str]] = None
) -> List[str]:
    """Append skill ignore patterns to .gitignore if not already present.

    Returns a list of pattern strings that were newly added.
    """
    gitignore_path = base_dir / ".gitignore"

    existing_content = (
        gitignore_path.read_text(encoding="utf-8") if gitignore_path.exists() else ""
    )
    existing_lines = {line.strip() for line in existing_content.splitlines()}

    expected_patterns = patterns if patterns is not None else _GITIGNORE_SKILLS_PATTERNS
    missing_patterns = [p for p in expected_patterns if p not in existing_lines]
    if not missing_patterns:
        return []

    additions: List[str] = []
    # Only include the header when it is not already present.
    if _GITIGNORE_SKILLS_HEADER not in existing_lines:
        additions.append(_GITIGNORE_SKILLS_HEADER)
    additions.extend(missing_patterns)

    separator = "\n" if existing_content and not existing_content.endswith("\n") else ""
    with gitignore_path.open("a", encoding="utf-8") as fh:
        fh.write(separator + "\n".join(additions) + "\n")

    return missing_patterns


def missing_gitignore_patterns(
    base_dir: Path, patterns: Optional[List[str]] = None
) -> List[str]:
    """Return IgniteForge ignore rules that are absent from the target project."""
    gitignore_path = base_dir / ".gitignore"
    existing_content = (
        gitignore_path.read_text(encoding="utf-8") if gitignore_path.exists() else ""
    )
    existing_lines = {line.strip() for line in existing_content.splitlines()}
    # Compare complete lines so a similarly named path cannot hide a missing rule.
    expected_patterns = patterns if patterns is not None else _GITIGNORE_SKILLS_PATTERNS
    return [pattern for pattern in expected_patterns if pattern not in existing_lines]


def tracked_dev_kit_skill_files(
    base_dir: Path, skill_files: Optional[List[str]] = None
) -> List[str]:
    """Return managed skill files that Git still tracks in the target project."""
    expected_files = (
        skill_files
        if skill_files is not None
        else managed_skill_files(list_template_mappings())
    )
    if not expected_files:
        return []
    try:
        result = subprocess.run(
            ["git", "-C", str(base_dir), "ls-files", "--", *expected_files],
            check=False,
            capture_output=True,
            text=True,
        )
    except OSError:
        # A project without Git has no tracked managed files to report.
        return []
    if result.returncode != 0:
        return []
    return [path for path in result.stdout.splitlines() if path]


# These fingerprints match only the old files shipped with the two renamed skills.
# Edited or tracked project files stay in place for their owners to review.
_LEGACY_SKILL_HASHES = {
    "ai-sdlc-design-review": {
        "SKILL.md": "9d24cbd4a7f8cddee5d07f0749d08cc772113c48f8cb838df35d3c81217fb25b",
        "agents/github.yaml": "6fdd08ba29333fda4d676aec9e2f6c2098960e7804dc6e7d7571c99bf9418229",
        "agents/openai.yaml": "e252fa904b769e96790688a5933e093f8f5186d338f147ea7570a49f5edde001",
        "agents/claude.yaml": "b9acd20651ed78bb19e33fbe57df26f364ae115e2b36fbd94442435fbe589ee7",
    },
    "ai-sdlc-ux-design-review": {
        "SKILL.md": "fcc8a7f8724be9f4ed9bd44e6d1148c94c515d0d251cd3782cc7d2f69fa5a510",
        "agents/github.yaml": "8c5a67f60b2874ea8382062480e2ffcec154e8c256f4be69f329f75506786325",
        "agents/openai.yaml": "d85586c98426c979b0bdbb098a1a76d2421ac2b6ff71cc072069264a5b295464",
        "agents/claude.yaml": "ab9ca0eb00435eb4d684e921390ba368c16f3f4415aa4257211bd0d0ce0150d6",
    },
}
_LEGACY_AGENT_FILES = {
    ".github": "agents/github.yaml",
    ".codex": "agents/openai.yaml",
    ".claude": "agents/claude.yaml",
}


def legacy_skill_cleanup_actions(
    base_dir: Path, template_mappings: Dict[str, Path]
) -> List[Dict[str, str]]:
    """Identify old generated skill folders that a full sync can safely remove."""
    selected = {
        name
        for relative_path in template_mappings
        for kind, name in [classify_path(relative_path)]
        if kind == "skill" and name is not None
    }
    actions: List[Dict[str, str]] = []
    for old_name, new_name in LEGACY_SKILL_NAMES.items():
        # Clean an old folder only when this sync installs its replacement.
        if new_name not in selected:
            continue
        for folder, agent_file in _LEGACY_AGENT_FILES.items():
            relative_dir = f"{folder}/skills/{old_name}"
            old_dir = base_dir / relative_dir
            if not old_dir.is_dir() or old_dir.is_symlink():
                continue
            expected_files = {"SKILL.md", agent_file}
            expected_entries = expected_files | {"agents"}
            actual_entries = {
                path.relative_to(old_dir).as_posix() for path in old_dir.rglob("*")
            }
            shipped_files = actual_entries == expected_entries
            for relative_file in expected_files:
                file_path = old_dir / relative_file
                if not file_path.is_file() or file_path.is_symlink():
                    shipped_files = False
                    break
                digest = hashlib.sha256(file_path.read_bytes()).hexdigest()
                if digest != _LEGACY_SKILL_HASHES[old_name][relative_file]:
                    shipped_files = False
                    break
            tracked_files = tracked_dev_kit_skill_files(
                base_dir,
                [f"{relative_dir}/{relative_file}" for relative_file in expected_files],
            )
            # Keep any folder with edits, extra files, or Git-tracked content.
            state = "DELETE" if shipped_files and not tracked_files else "PRESERVE"
            actions.append({"state": state, "path": relative_dir})
    return actions


def _repo_managed_folders(layout: Layout) -> List[str]:
    """Return the assistant folders created in the repo for this layout."""
    return [] if layout.global_skills else list(MANAGED_FOLDERS)


def compute_sync_plan(
    base_dir: Path,
    template_root: Path = TEMPLATE_ROOT,
    update_outdated: bool = True,
    skills_scope: Optional[List[str]] = None,
    include_core: bool = True,
    include_skills: bool = True,
    layout: Optional[Layout] = None,
) -> Dict[str, Any]:
    """Return the filesystem changes a sync would apply without writing files."""
    layout = layout or read_layout(base_dir)
    if skills_scope is not None:
        # Older callers may still pass the previous skill names directly.
        skills_scope = canonical_skill_names(
            skills_scope, discover_skills(template_root)
        )
    template_mappings = filter_mappings(
        list_template_mappings(template_root),
        skills_scope,
        include_core=include_core,
        include_skills=include_skills,
    )
    folder_actions: List[Dict[str, str]] = []
    file_actions: List[Dict[str, str]] = []

    folder_counts = {"created": 0, "existing": 0}
    file_counts = {
        "created": 0,
        "updated": 0,
        "up_to_date": 0,
        "skipped_outdated": 0,
        "deleted_legacy": 0,
        "preserved_legacy": 0,
    }

    for folder in _repo_managed_folders(layout):
        state = "EXISTS" if (base_dir / folder).exists() else "CREATE"
        folder_actions.append({"state": state, "path": folder})
        if state == "CREATE":
            folder_counts["created"] += 1
        else:
            folder_counts["existing"] += 1

    for shown_path, file_path, template_path, relative_path in planned_files(
        template_mappings, layout
    ):
        if not file_path.exists():
            file_actions.append({"state": "CREATE", "path": shown_path})
            file_counts["created"] += 1
            continue

        if _is_seed_only_path(relative_path) or _is_file_up_to_date(
            file_path, template_path
        ):
            file_actions.append({"state": "OK", "path": shown_path})
            file_counts["up_to_date"] += 1
            continue

        if update_outdated:
            file_actions.append({"state": "UPDATE", "path": shown_path})
            file_counts["updated"] += 1
        else:
            file_actions.append({"state": "SKIP-OUTDATED", "path": shown_path})
            file_counts["skipped_outdated"] += 1

    if update_outdated and not layout.global_skills:
        # Preview only cleanup that a full sync will actually attempt.
        for action in legacy_skill_cleanup_actions(base_dir, template_mappings):
            file_actions.append(action)
            key = (
                "deleted_legacy" if action["state"] == "DELETE" else "preserved_legacy"
            )
            file_counts[key] += 1

    return {
        "folders": folder_actions,
        "files": file_actions,
        "folder_counts": folder_counts,
        "file_counts": file_counts,
    }


def compute_tooling_status(
    base_dir: Path,
    template_root: Path = TEMPLATE_ROOT,
    skills_scope: Optional[List[str]] = None,
    include_core: bool = True,
    include_skills: bool = True,
    layout: Optional[Layout] = None,
) -> Dict[str, Any]:
    """Return structured status data for one target project."""
    layout = layout or read_layout(base_dir)
    template_mappings = filter_mappings(
        list_template_mappings(template_root),
        skills_scope,
        include_core=include_core,
        include_skills=include_skills,
    )
    folders: List[Dict[str, str]] = []
    files: List[Dict[str, str]] = []
    gitignore: List[Dict[str, str]] = []
    folder_counts = {"exists": 0, "missing": 0}
    file_counts = {"present": 0, "missing": 0, "outdated": 0}

    for folder in _repo_managed_folders(layout):
        state = "OK" if (base_dir / folder).exists() else "MISSING"
        folders.append({"state": state, "path": folder})
        folder_counts["exists" if state == "OK" else "missing"] += 1

    for shown_path, file_path, template_path, relative_path in planned_files(
        template_mappings, layout
    ):
        if not file_path.exists():
            files.append({"state": "MISSING", "path": shown_path})
            file_counts["missing"] += 1
            continue

        if _is_seed_only_path(relative_path) or _is_file_up_to_date(
            file_path, template_path
        ):
            files.append({"state": "OK", "path": shown_path})
            file_counts["present"] += 1
        else:
            files.append({"state": "OUTDATED", "path": shown_path})
            file_counts["outdated"] += 1

    expected_count = 0
    missing_count = 0
    for folder, label, patterns in gitignore_targets(template_mappings, layout):
        missing_patterns = missing_gitignore_patterns(folder, patterns)
        expected_count += len(patterns)
        missing_count += len(missing_patterns)
        for pattern in patterns:
            state = "MISSING" if pattern in missing_patterns else "OK"
            gitignore.append({"state": state, "path": label + pattern})
    if _git_exclude_path(base_dir) is not None:
        # Per-developer layout files stay out of Git.
        wanted = exclude_patterns(layout)
        missing = missing_exclude_patterns(base_dir, wanted)
        expected_count += len(wanted)
        missing_count += len(missing)
        for pattern in wanted:
            state = "MISSING" if pattern in missing else "OK"
            gitignore.append({"state": state, "path": f".git/info/exclude: {pattern}"})
    repo_skill_files = (
        [] if layout.global_skills else managed_skill_files(template_mappings)
    )
    tracked_skill_files = tracked_dev_kit_skill_files(base_dir, repo_skill_files)

    return {
        "folders": folders,
        "files": files,
        "gitignore": gitignore,
        "folder_counts": folder_counts,
        "file_counts": file_counts,
        "gitignore_counts": {
            "present": expected_count - missing_count,
            "missing": missing_count,
            "tracked": len(tracked_skill_files),
        },
        "tracked_dev_kit_skill_files": tracked_skill_files,
    }


def registry_path() -> Path:
    """Return the local registry path for this IgniteForge checkout."""
    return _dev_kit_root() / REGISTRY_FILE


def read_project_registry(path: Optional[Path] = None) -> Dict[str, Any]:
    """Read the local project registry, returning an empty registry on errors."""
    data = _read_json_object(path or registry_path())
    projects = data.get("projects") if isinstance(data, dict) else None
    if not isinstance(projects, list):
        return {"projects": []}
    clean_projects = [item for item in projects if isinstance(item, dict)]
    return {"projects": clean_projects}


def write_project_registry(
    registry: Dict[str, Any], path: Optional[Path] = None
) -> None:
    """Persist the local project registry with stable formatting."""
    projects = registry.get("projects", [])
    _write_json_object(path or registry_path(), {"projects": projects})


def _project_name_from_path(project_path: Path) -> str:
    """Return a readable project name for registry tables."""
    return project_path.name or str(project_path)


def register_project(
    project_path: Path,
    registry_file: Optional[Path] = None,
) -> Dict[str, Any]:
    """Add or refresh one project in the local registry."""
    resolved = project_path.resolve()
    now = _utc_now_iso()
    registry = read_project_registry(registry_file)
    projects = registry["projects"]
    resolved_text = str(resolved)

    existing_entry: Optional[Dict[str, Any]] = None
    for item in projects:
        if item.get("path") == resolved_text:
            existing_entry = item
            break

    if existing_entry is None:
        existing_entry = {
            "name": _project_name_from_path(resolved),
            "path": resolved_text,
            "registered_at": now,
        }
        projects.append(existing_entry)

    existing_entry["name"] = existing_entry.get("name") or _project_name_from_path(
        resolved
    )
    existing_entry["last_seen_at"] = now

    if read_manifest(resolved) is not None:
        # Older manifests gain IgniteForge metadata the next time they are registered.
        update_manifest_dev_kit_metadata(resolved)

    write_project_registry(registry, registry_file)
    return existing_entry


def remove_registered_project(
    project_path: Path,
    registry_file: Optional[Path] = None,
) -> bool:
    """Remove one path from the local registry without touching the project."""
    resolved_text = str(project_path.resolve())
    registry = read_project_registry(registry_file)
    before_count = len(registry["projects"])
    registry["projects"] = [
        item for item in registry["projects"] if item.get("path") != resolved_text
    ]
    write_project_registry(registry, registry_file)
    return len(registry["projects"]) != before_count


def manifest_state(base_dir: Path) -> str:
    """Return a compact state label for a target repo manifest."""
    manifest_path = base_dir / MANIFEST_FILE
    if not manifest_path.exists():
        return "missing"
    manifest = read_manifest(base_dir)
    if manifest is None:
        return "malformed"
    dev_kit = manifest.get("dev_kit")
    if not isinstance(dev_kit, dict):
        return "legacy"
    return "current"


def project_status(
    project_path: Path,
    available_skills: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """Return live status for one registered or candidate project."""
    resolved = project_path.resolve()
    path_exists = resolved.is_dir()
    current_meta = current_dev_kit_metadata()
    status: Dict[str, Any] = {
        "name": _project_name_from_path(resolved),
        "path": str(resolved),
        "path_exists": path_exists,
        "manifest_state": "missing",
        "recorded_version": "unknown",
        "recorded_commit": "unknown",
        "current_version": current_meta["version"],
        "current_commit": current_meta["commit"],
        "selected_skills": "all",
        "system_label": "Missing path",
        "file_counts": {"present": 0, "missing": 0, "outdated": 0},
        "update_available": False,
        "update_reasons": ["Project path is missing"],
    }
    if not path_exists:
        return status

    status["update_reasons"] = []

    state = manifest_state(resolved)
    status["manifest_state"] = state
    status["system_label"] = project_system_label(workspace_dir(resolved))
    manifest = read_manifest(resolved)
    if manifest is not None:
        selected_skills = manifest.get("selected_skills", "all")
        if isinstance(selected_skills, list) and available_skills is not None:
            # Show the same current names that sync will write to the manifest.
            selected_skills = canonical_skill_names(
                [name for name in selected_skills if isinstance(name, str)],
                available_skills,
            )
        status["selected_skills"] = selected_skills
        dev_kit = manifest.get("dev_kit", {})
        if isinstance(dev_kit, dict):
            status["recorded_version"] = dev_kit.get("version", "unknown")
            status["recorded_commit"] = dev_kit.get("commit", "unknown")

    skills_scope = None
    if available_skills is not None and manifest is not None:
        skills_scope = resolve_skills_scope(None, manifest, available_skills)
    tooling = compute_tooling_status(resolved, skills_scope=skills_scope)
    status["file_counts"] = tooling["file_counts"]
    status["folder_counts"] = tooling["folder_counts"]
    status["gitignore_counts"] = tooling["gitignore_counts"]
    status["update_available"] = (
        state in {"missing", "legacy", "malformed"}
        or status["recorded_version"] != status["current_version"]
        or status["recorded_commit"] != status["current_commit"]
        or tooling["file_counts"]["missing"] > 0
        or tooling["file_counts"]["outdated"] > 0
        or tooling["gitignore_counts"]["missing"] > 0
    )
    # Keep the dashboard honest by explaining why a project needs attention.
    if state in {"missing", "legacy", "malformed"}:
        status["update_reasons"].append(f"Manifest is {state}")
    if status["recorded_version"] != status["current_version"]:
        status["update_reasons"].append(
            f"Version is {status['recorded_version']} -> {status['current_version']}"
        )
    if status["recorded_commit"] != status["current_commit"]:
        status["update_reasons"].append("IgniteForge commit changed")
    if tooling["file_counts"]["missing"] > 0:
        status["update_reasons"].append(
            f"{tooling['file_counts']['missing']} managed files missing"
        )
    if tooling["file_counts"]["outdated"] > 0:
        status["update_reasons"].append(
            f"{tooling['file_counts']['outdated']} managed files outdated"
        )
    if tooling["gitignore_counts"]["missing"] > 0:
        status["update_reasons"].append(
            f"{tooling['gitignore_counts']['missing']} IgniteForge ignore rules missing"
        )
    return status


def project_system_label(project_path: Path) -> str:
    """Return the AI SDLC system group label for one project."""
    config = read_ai_sdlc_config(project_path)
    if config is None:
        return "Unconfigured system"

    if isinstance(config.get("system_name"), str) and config["system_name"].strip():
        return config["system_name"].strip()

    ai_sdlc = config.get("ai_sdlc", {})
    if isinstance(ai_sdlc, dict):
        system_name = ai_sdlc.get("system_name")
        if isinstance(system_name, str) and system_name.strip():
            return system_name.strip()

    participant_ids = _participant_ids(_configured_participants(config))
    if participant_ids:
        # The shared participant list identifies repos that belong to the same system.
        return "System: " + ", ".join(participant_ids)
    return "Configured system"


def registered_project_statuses(
    available_skills: Optional[List[str]] = None,
    registry_file: Optional[Path] = None,
) -> List[Dict[str, Any]]:
    """Return live status for every locally registered project."""
    registry = read_project_registry(registry_file)
    statuses: List[Dict[str, Any]] = []
    for item in registry["projects"]:
        path_value = item.get("path")
        if not isinstance(path_value, str):
            continue
        status = project_status(Path(path_value), available_skills=available_skills)
        status["registered_name"] = item.get("name", status["name"])
        status["registered_at"] = item.get("registered_at", "")
        status["last_seen_at"] = item.get("last_seen_at", "")
        statuses.append(status)
    return statuses


def project_dashboard_json(
    available_skills: Optional[List[str]] = None,
    registry_file: Optional[Path] = None,
) -> Dict[str, Any]:
    """Return the complete local project dashboard as machine-readable data."""
    statuses = registered_project_statuses(available_skills, registry_file)
    missing_paths = sum(1 for status in statuses if not status["path_exists"])
    updates = sum(
        1 for status in statuses if status["path_exists"] and status["update_available"]
    )
    # Keep these totals aligned with the command-prompt dashboard summary.
    return {
        "dev_kit": current_dev_kit_metadata(),
        "projects": statuses,
        "counts": {
            "registered": len(statuses),
            "ready": len(statuses) - missing_paths - updates,
            "updates": updates,
            "missing_paths": missing_paths,
        },
    }


def init_tooling(
    base_dir: Path,
    template_root: Path = TEMPLATE_ROOT,
    output_style: str = "pretty",
    use_color: bool = False,
    skills_scope: Optional[List[str]] = None,
    scope_source: str = "default",
) -> List[str]:
    """Create missing files and update outdated managed files."""
    return sync_tooling(
        base_dir,
        template_root=template_root,
        update_outdated=True,
        output_style=output_style,
        use_color=use_color,
        skills_scope=skills_scope,
        scope_source=scope_source,
    )


def sync_tooling(
    base_dir: Path,
    template_root: Path = TEMPLATE_ROOT,
    update_outdated: bool = True,
    output_style: str = "pretty",
    use_color: bool = False,
    skills_scope: Optional[List[str]] = None,
    scope_source: str = "default",
    include_core: bool = True,
    include_skills: bool = True,
    layout: Optional[Layout] = None,
) -> List[str]:
    """Create missing files and optionally update outdated managed files."""
    if output_style not in OUTPUT_STYLES:
        raise ValueError(f"Unsupported output style: {output_style}")
    layout = layout or read_layout(base_dir)
    if skills_scope is not None:
        # Store current names even when a caller uses an old name.
        skills_scope = canonical_skill_names(
            skills_scope, discover_skills(template_root)
        )

    folder_logs: List[str] = []
    file_logs: List[str] = []
    template_mappings = filter_mappings(
        list_template_mappings(template_root),
        skills_scope,
        include_core=include_core,
        include_skills=include_skills,
    )
    folder_counts = {"created": 0, "existing": 0}
    file_counts = {
        "created": 0,
        "updated": 0,
        "up_to_date": 0,
        "skipped_outdated": 0,
        "deleted_legacy": 0,
        "preserved_legacy": 0,
    }

    # Ensure each managed root folder exists before file checks.
    for folder in _repo_managed_folders(layout):
        folder_path = base_dir / folder
        if folder_path.exists():
            folder_logs.append(_format_event("EXISTS", folder, output_style, use_color))
            folder_counts["existing"] += 1
        else:
            folder_path.mkdir(parents=True, exist_ok=True)
            folder_logs.append(_format_event("CREATE", folder, output_style, use_color))
            folder_counts["created"] += 1

    # Repair only the ignore rules for skills selected in this update.
    added_gitignore_patterns: List[str] = []
    for folder, label, patterns in gitignore_targets(template_mappings, layout):
        if patterns:
            folder.mkdir(parents=True, exist_ok=True)
        added = ensure_gitignore_excludes_skills(folder, patterns)
        added_gitignore_patterns.extend(added)
        for pattern in added:
            gitignore_label = label or ".gitignore: "
            file_logs.append(
                _format_event(
                    "CREATE", f"{gitignore_label}{pattern}", output_style, use_color
                )
            )
    for pattern in ensure_excluded(base_dir, exclude_patterns(layout)):
        added_gitignore_patterns.append(pattern)
        file_logs.append(
            _format_event(
                "CREATE", f".git/info/exclude: {pattern}", output_style, use_color
            )
        )
    # Create missing files and refresh outdated files from templates.
    for relative_path, file_path, template_path, template_key in planned_files(
        template_mappings, layout
    ):
        if file_path.exists():
            if _is_seed_only_path(template_key):
                # Treat scaffolded `.ai-dev` files as user-owned after creation.
                file_counts["up_to_date"] += 1
            elif _is_file_up_to_date(file_path, template_path):
                file_counts["up_to_date"] += 1
            else:
                if update_outdated:
                    # Keep managed files aligned with latest template revisions.
                    shutil.copyfile(template_path, file_path)
                    file_logs.append(
                        _format_event("UPDATE", relative_path, output_style, use_color)
                    )
                    file_counts["updated"] += 1
                else:
                    # Preserve existing file content in missing-only mode.
                    file_logs.append(
                        _format_event(
                            "SKIP-OUTDATED", relative_path, output_style, use_color
                        )
                    )
                    file_counts["skipped_outdated"] += 1
            continue

        file_path.parent.mkdir(parents=True, exist_ok=True)
        # Copy placeholder templates from the repository into the target project.
        shutil.copyfile(template_path, file_path)
        file_logs.append(
            _format_event("CREATE", relative_path, output_style, use_color)
        )
        file_counts["created"] += 1

    if update_outdated and not layout.global_skills:
        for action in legacy_skill_cleanup_actions(base_dir, template_mappings):
            file_logs.append(
                _format_event(action["state"], action["path"], output_style, use_color)
            )
            if action["state"] == "DELETE":
                # Remove only folders that still exactly match the old templates.
                shutil.rmtree(base_dir / action["path"])
                file_counts["deleted_legacy"] += 1
            else:
                file_counts["preserved_legacy"] += 1

    update_manifest_dev_kit_metadata(
        base_dir,
        selected_skills=_manifest_scope_value(skills_scope),
        mark_initialized=True,
    )

    mode_label = "missing-only" if not update_outdated else "sync-missing-and-outdated"
    if file_counts["preserved_legacy"] > 0:
        # Make remaining old folders visible even when other files were updated.
        next_action = "Review the preserved legacy skill folders before removing them."
    elif not update_outdated and file_counts["skipped_outdated"] > 0:
        next_action = f"Run `{_cli_prefix()} init` to update outdated files."
    elif (
        file_counts["created"] > 0
        or file_counts["updated"] > 0
        or file_counts["deleted_legacy"] > 0
        or added_gitignore_patterns
    ):
        next_action = f"Run `{_cli_prefix()} status` to verify current state."
    else:
        next_action = "No follow-up action required."

    lines: List[str] = []
    # Include a branded header to make each run visually distinct.
    lines.extend(_render_branded_header("Command: init", output_style))
    lines.extend(
        [
            "",
            f"Mode: {mode_label}",
            f"Selection: {_selection_label(include_core, include_skills)}",
            f"Scope: {_scope_summary(skills_scope, scope_source, include_skills)}",
            "",
        ]
    )
    # Surface multi-repo context before file changes so users see the operating mode.
    lines.extend(
        _render_section(
            "AI SDLC Context:",
            describe_ai_sdlc_context(layout.workspace_root),
            output_style,
        )
    )
    lines.append("")
    lines.extend(_render_layout_section(layout, output_style))
    # Group folder and file results in separate sections.
    lines.extend(_render_section("Folders:", folder_logs, output_style))
    lines.append("")
    # Show only actionable file changes to keep output concise.
    file_section_lines = file_logs or [
        _format_event("OK", "No file changes required.", output_style, use_color)
    ]
    lines.extend(_render_section("Files:", file_section_lines, output_style))
    lines.append("")
    # Provide a short numerical summary for quick interpretation.
    lines.extend(
        _render_section(
            "Summary:",
            [
                _render_summary("folders", folder_counts),
                _render_summary("files", file_counts),
            ],
            output_style,
        )
    )
    lines.append("")
    notes = stale_location_notes(layout)
    if notes:
        lines.extend(_render_section("Notes:", notes, output_style))
        lines.append("")
    lines.extend(_render_section("Next Action:", [next_action], output_style))
    return lines


def _render_layout_section(layout: Layout, output_style: str) -> List[str]:
    """Render the layout section only when a project opted out of the default."""
    layout_lines = describe_layout(layout)
    if not layout_lines:
        return []
    return _render_section("Layout:", layout_lines, output_style) + [""]


def status_tooling(
    base_dir: Path,
    template_root: Path = TEMPLATE_ROOT,
    output_style: str = "pretty",
    use_color: bool = False,
    skills_scope: Optional[List[str]] = None,
    scope_source: str = "default",
    include_core: bool = True,
    include_skills: bool = True,
    layout: Optional[Layout] = None,
) -> List[str]:
    """Return status lines for managed folders and template files."""
    if output_style not in OUTPUT_STYLES:
        raise ValueError(f"Unsupported output style: {output_style}")
    layout = layout or read_layout(base_dir)

    status = compute_tooling_status(
        base_dir,
        template_root=template_root,
        skills_scope=skills_scope,
        include_core=include_core,
        include_skills=include_skills,
        layout=layout,
    )
    folder_counts = status["folder_counts"]
    file_counts = status["file_counts"]
    gitignore_counts = status["gitignore_counts"]
    folder_logs = [
        _format_event(item["state"], item["path"], output_style, use_color)
        for item in status["folders"]
    ]
    file_issue_logs = [
        _format_event(item["state"], item["path"], output_style, use_color)
        for item in status["files"]
        if item["state"] != "OK"
    ]
    gitignore_issue_logs = [
        _format_event(item["state"], item["path"], output_style, use_color)
        for item in status["gitignore"]
        if item["state"] != "OK"
    ]
    if (
        file_counts["missing"] > 0
        or file_counts["outdated"] > 0
        or gitignore_counts["missing"] > 0
    ):
        next_action = f"Run `{_cli_prefix()} init` to apply template fixes."
    else:
        next_action = "All good. Re-run status anytime."

    lines: List[str] = []
    # Include a branded header to make each run visually distinct.
    lines.extend(_render_branded_header("Command: status", output_style))
    lines.extend(
        [
            "",
            f"Selection: {_selection_label(include_core, include_skills)}",
            f"Scope: {_scope_summary(skills_scope, scope_source, include_skills)}",
            "",
        ]
    )
    # Report the configured AI SDLC context separately from managed template drift.
    lines.extend(
        _render_section(
            "AI SDLC Context:",
            describe_ai_sdlc_context(layout.workspace_root),
            output_style,
        )
    )
    lines.append("")
    lines.extend(_render_layout_section(layout, output_style))
    # Group folder and file status blocks with human-friendly markers.
    lines.extend(_render_section("Folders:", folder_logs, output_style))
    lines.append("")
    # Focus on missing/outdated files and avoid printing every OK file path.
    file_section_lines = file_issue_logs or [
        _format_event(
            "OK",
            "All managed files are present and up to date.",
            output_style,
            use_color,
        )
    ]
    lines.extend(_render_section("Files:", file_section_lines, output_style))
    lines.append("")
    gitignore_section_lines = gitignore_issue_logs or [
        _format_event(
            "OK", "IgniteForge ignore rules are present.", output_style, use_color
        )
    ]
    lines.extend(_render_section("Git ignore:", gitignore_section_lines, output_style))
    lines.append("")
    # Print aggregated totals so users can quickly spot problems.
    lines.extend(
        _render_section(
            "Summary:",
            [
                _render_summary("folders", folder_counts),
                _render_summary("files", file_counts),
                _render_summary("gitignore", gitignore_counts),
            ],
            output_style,
        )
    )
    lines.append("")
    lines.extend(_render_section("Next Action:", [next_action], output_style))
    return lines


def status_tooling_json(
    base_dir: Path,
    template_root: Path = TEMPLATE_ROOT,
    skills_scope: Optional[List[str]] = None,
    scope_source: str = "default",
    include_core: bool = True,
    include_skills: bool = True,
    layout: Optional[Layout] = None,
) -> Dict[str, Any]:
    """Return status data in a stable shape for editor integrations."""
    layout = layout or read_layout(base_dir)
    workspace = layout.workspace_root
    status = compute_tooling_status(
        base_dir,
        template_root=template_root,
        skills_scope=skills_scope,
        include_core=include_core,
        include_skills=include_skills,
        layout=layout,
    )
    file_counts = status["file_counts"]
    gitignore_counts = status["gitignore_counts"]
    manifest = read_manifest(base_dir)
    state = manifest_state(base_dir)
    dev_kit = manifest.get("dev_kit", {}) if isinstance(manifest, dict) else {}
    current_meta = current_dev_kit_metadata()
    stored_selection = (
        manifest.get("selected_skills", "all") if isinstance(manifest, dict) else "all"
    )
    if isinstance(stored_selection, list):
        # Editor pages should show renamed skills even before the next sync.
        stored_selection = canonical_skill_names(
            [name for name in stored_selection if isinstance(name, str)],
            discover_skills(template_root),
        )

    if (
        file_counts["missing"] > 0
        or file_counts["outdated"] > 0
        or gitignore_counts["missing"] > 0
    ):
        next_action = f"Run `{_cli_prefix()} init` to apply template fixes."
    else:
        next_action = "All good. Re-run status anytime."

    # Keep the JSON small enough for tools while still including the facts a UI needs.
    return {
        "target": str(base_dir.resolve()),
        "initialized": state == "current",
        "manifest_state": state,
        "selection": _selection_label(include_core, include_skills),
        "scope": {
            "source": scope_source,
            "summary": _scope_summary(skills_scope, scope_source, include_skills),
            "skills": skills_scope if skills_scope is not None else "all",
        },
        "selected_skills": stored_selection,
        "dev_kit": {
            "recorded_version": (
                dev_kit.get("version", "unknown")
                if isinstance(dev_kit, dict)
                else "unknown"
            ),
            "recorded_commit": (
                dev_kit.get("commit", "unknown")
                if isinstance(dev_kit, dict)
                else "unknown"
            ),
            "current_version": current_meta["version"],
            "current_commit": current_meta["commit"],
        },
        "layout": {
            "skills_location": layout.skills_location,
            "workspace_root": str(workspace),
            "skills_homes": (
                {k: str(v) for k, v in global_skill_homes().items()}
                if layout.global_skills
                else {}
            ),
        },
        "ai_sdlc_context": describe_ai_sdlc_context(workspace),
        "system_files": system_file_readiness(workspace),
        "system_repositories": project_system_repositories(workspace),
        "folders": status["folders"],
        "files": status["files"],
        "gitignore": status["gitignore"],
        "folder_counts": status["folder_counts"],
        "file_counts": file_counts,
        "gitignore_counts": gitignore_counts,
        "tracked_dev_kit_skill_files": status["tracked_dev_kit_skill_files"],
        "next_action": next_action,
    }


def _add_output_options(parser: argparse.ArgumentParser) -> None:
    """Attach common output-format options to a command parser."""
    # Allow users to switch between rich and compact output.
    parser.add_argument(
        "--style",
        choices=OUTPUT_STYLES,
        default="pretty",
        help="Console output style: pretty (default) or minimal.",
    )
    # Let users disable ANSI colors explicitly for logs/CI.
    parser.add_argument(
        "--no-color",
        action="store_true",
        help="Disable ANSI colors in console output.",
    )


def _add_skills_option(parser: argparse.ArgumentParser) -> None:
    """Attach --skills scope option to a command parser."""
    parser.add_argument(
        "--skills",
        default=None,
        metavar="SCOPE",
        help="Skill scope: 'all' (default), 'none', or comma-separated skill names.",
    )


def _add_layout_options(parser: argparse.ArgumentParser) -> None:
    """Attach the optional skills-location and workspace overrides."""
    parser.add_argument(
        "--skills-location",
        choices=SKILLS_LOCATIONS,
        default=None,
        help="Install skills in the repo (default) or in per-user global skill folders.",
    )
    parser.add_argument(
        "--workspace",
        default=None,
        metavar="DIR",
        help=(
            "Folder for .ai-dev/, docs/ai-sdlc/, and tools/ (default: the repo root). "
            "Relative paths resolve against the repo root."
        ),
    )


def _add_target_option(parser: argparse.ArgumentParser) -> None:
    """Attach --target option to a command parser."""
    parser.add_argument(
        "--target",
        default=None,
        metavar="DIR",
        help="Target project directory to operate on. Prompts interactively if omitted in a TTY.",
    )


def _add_projects_subcommands(subparsers: argparse._SubParsersAction) -> None:
    """Attach local project registry commands to the CLI parser."""
    projects_parser = subparsers.add_parser(
        "projects", help="Manage locally registered target projects."
    )
    project_subparsers = projects_parser.add_subparsers(
        dest="projects_command", required=True
    )

    register_parser = project_subparsers.add_parser(
        "register", help="Register a target project in the local registry."
    )
    _add_target_option(register_parser)
    _add_output_options(register_parser)

    list_parser = project_subparsers.add_parser(
        "list", help="List locally registered projects."
    )
    _add_output_options(list_parser)

    status_parser = project_subparsers.add_parser(
        "status", help="Show live status for registered projects."
    )
    _add_output_options(status_parser)
    status_parser.add_argument(
        "--json",
        action="store_true",
        help="Print machine-readable dashboard JSON for editor integrations.",
    )

    remove_parser = project_subparsers.add_parser(
        "remove", help="Remove a project from the local registry without touching it."
    )
    remove_parser.add_argument(
        "--target",
        required=True,
        metavar="DIR",
        help="Registered project path to remove; the path may no longer exist.",
    )
    _add_output_options(remove_parser)

    update_parser = project_subparsers.add_parser(
        "update", help="Preview and update one or all registered projects."
    )
    _add_target_option(update_parser)
    update_parser.add_argument(
        "--all",
        action="store_true",
        help="Preview and update every registered project.",
    )
    update_parser.add_argument(
        "--yes",
        action="store_true",
        help="Apply the previewed update without an interactive confirmation.",
    )
    _add_output_options(update_parser)

    tui_parser = project_subparsers.add_parser("tui", help="Open the dashboard TUI.")
    tui_parser.add_argument(
        "--ui",
        choices=["questionary"],
        default="questionary",
        help="Interactive UI implementation to use.",
    )
    _add_output_options(tui_parser)


def _add_system_subcommands(subparsers: argparse._SubParsersAction) -> None:
    """Attach project-system commands used by local developer integrations."""
    system_parser = subparsers.add_parser(
        "system", help="Manage this project's AI SDLC system repositories."
    )
    system_subparsers = system_parser.add_subparsers(
        dest="system_command", required=True
    )

    map_parser = system_subparsers.add_parser(
        "map-local-repo",
        help="Map an existing system participant to a local checkout.",
    )
    _add_target_option(map_parser)
    map_parser.add_argument("--repo-id", required=True, help="Logical participant id.")
    map_parser.add_argument(
        "--path", required=True, metavar="DIR", help="Local checkout directory."
    )
    _add_output_options(map_parser)

    add_parser = system_subparsers.add_parser(
        "add-participant",
        help="Admin-only: add a participant to checked-in system metadata.",
    )
    _add_target_option(add_parser)
    add_parser.add_argument("--repo-id", required=True, help="Logical participant id.")
    add_parser.add_argument(
        "--role", required=True, help="Participant role in the system."
    )
    add_parser.add_argument(
        "--confirm-admin-change",
        action="store_true",
        help="Confirm that this checked-in admin-managed change is intentional.",
    )
    _add_output_options(add_parser)


def build_parser() -> argparse.ArgumentParser:
    """Build CLI argument parser."""
    # Show the installed command name even though a Python script handles the arguments.
    parser = argparse.ArgumentParser(
        prog="igniteforge",
        description=(
            "Initialize and check AI tooling, AI SDLC workspace files, "
            "and system constraint docs."
        ),
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    # Subcommand to create missing and update outdated managed files.
    init_parser = subparsers.add_parser(
        "init", help="Create missing folders/files and update outdated files."
    )
    # Optional flag to add only missing files without updating outdated files.
    init_parser.add_argument(
        "--missing-only",
        action="store_true",
        help="Create only missing files and skip updates to outdated files.",
    )
    _add_skills_option(init_parser)
    _add_layout_options(init_parser)
    init_parser.add_argument(
        "--select-skills",
        action="store_true",
        help="Launch interactive skill selector to choose which skills to install.",
    )
    _add_target_option(init_parser)
    _add_output_options(init_parser)
    # Subcommand to print current folder and file presence.
    status_parser = subparsers.add_parser(
        "status", help="Show folder and file presence status."
    )
    _add_skills_option(status_parser)
    _add_layout_options(status_parser)
    _add_target_option(status_parser)
    _add_output_options(status_parser)
    status_parser.add_argument(
        "--json",
        action="store_true",
        help="Print machine-readable status JSON for editor integrations.",
    )
    _add_projects_subcommands(subparsers)
    _add_system_subcommands(subparsers)
    return parser


# Sentinel returned by the interactive selector when the user cancels.
_SELECTOR_CANCELLED = object()

# Sentinels returned by interactive menus for back/quit navigation.
_MENU_BACK = object()
_MENU_QUIT = object()


def interactive_skill_selector(
    available_skills: List[str],
    preselected: Optional[List[str]] = None,
) -> object:
    """Run an interactive skill selector using questionary.

    Returns None for 'all', [] for 'none', or a list of selected skill names.
    Returns _SELECTOR_CANCELLED if the user cancels.
    """
    if not sys.stdin.isatty():
        print(
            "Error: --select-skills requires an interactive terminal (TTY).",
            file=sys.stderr,
        )
        print(
            "Use --skills <all|none|name1,name2> for non-interactive usage.",
            file=sys.stderr,
        )
        raise SystemExit(1)

    if questionary is None:
        print(
            "Error: questionary is not installed. Run ./setup.sh first.",
            file=sys.stderr,
        )
        raise SystemExit(1)

    # Build choices with pre-checked state.
    PSEUDO_ALL = "All skills"
    PSEUDO_NONE = "No skills (core only)"

    default_checked: Set[str] = set()
    if preselected is None:
        default_checked.add(PSEUDO_ALL)
    elif not preselected:
        default_checked.add(PSEUDO_NONE)
    else:
        default_checked.update(preselected)

    choices = [
        questionary.Choice(PSEUDO_ALL, checked=PSEUDO_ALL in default_checked),
        questionary.Choice(PSEUDO_NONE, checked=PSEUDO_NONE in default_checked),
        questionary.Separator("── Skills ──"),
    ] + [
        questionary.Choice(skill, checked=skill in default_checked)
        for skill in available_skills
    ]

    try:
        selected = questionary.checkbox(
            "Select skills to install (↑↓ move, Space toggle, Enter confirm):",
            choices=choices,
            style=_questionary_style(),
        ).ask()
    except KeyboardInterrupt:
        return _SELECTOR_CANCELLED

    if selected is None:
        return _SELECTOR_CANCELLED

    if PSEUDO_ALL in selected:
        return None
    if PSEUDO_NONE in selected or not selected:
        return []
    return sorted(selected)


def _persist_skills_scope(base_dir: Path, skills_scope: Optional[List[str]]) -> None:
    """Write the chosen skill scope back to the project manifest."""
    if skills_scope is None:
        write_manifest(base_dir, "all")
    elif not skills_scope:
        write_manifest(base_dir, "none")
    else:
        write_manifest(base_dir, skills_scope)


def _ask_text(prompt: str, default: str = "") -> Optional[str]:
    """Ask for a required text value and normalize blank answers."""
    if questionary is None:
        return None
    answer = questionary.text(prompt, default=default, style=_questionary_style()).ask()
    if answer is None:
        return None
    stripped = answer.strip()
    return stripped or default or None


def _ask_path(prompt: str, default: str = "") -> Optional[Path]:
    """Ask for a filesystem path and return None when the prompt is cancelled."""
    if questionary is None:
        return None
    answer = questionary.path(prompt, default=default, style=_questionary_style()).ask()
    if answer is None:
        return None
    stripped = answer.strip()
    return Path(stripped).expanduser().resolve() if stripped else None


def _ask_confirm(prompt: str, default: bool = False) -> bool:
    """Ask for a yes/no decision, treating cancellation as the default."""
    if questionary is None:
        return default
    answer = questionary.confirm(
        prompt, default=default, style=_questionary_style()
    ).ask()
    return default if answer is None else bool(answer)


def _participant_entries_from_csv(raw_value: Optional[str]) -> List[str]:
    """Parse a comma-separated participant list from an interactive prompt."""
    if not raw_value:
        return []
    return [item.strip() for item in raw_value.split(",") if item.strip()]


def _resolve_selected_participants(
    raw_value: Optional[str], available_ids: List[str]
) -> List[str]:
    """Resolve an interactive participant selection from all/comma-separated input."""
    if raw_value is None:
        return []
    raw_value = raw_value.strip()
    if not raw_value:
        return []
    if raw_value.lower() == "all":
        return sorted(available_ids)
    available = set(available_ids)
    selected = [
        participant_id
        for participant_id in _participant_entries_from_csv(raw_value)
        if participant_id in available
    ]
    return sorted(set(selected))


def _configure_local_repo_paths(
    base_dir: Path,
    participant_ids: List[str],
) -> None:
    """Prompt for optional machine-local paths for participant repos."""
    repo_paths: Dict[str, Path] = {}
    for participant_id in sorted(participant_ids):
        repo_path = _ask_path(
            f"Local path for {participant_id}:",
            default="",
        )
        if repo_path is not None:
            repo_paths[participant_id] = repo_path

    if repo_paths:
        write_ai_sdlc_local_paths(base_dir, repo_paths)


def _configure_system_participants(base_dir: Path) -> None:
    """Prompt for checked-in logical system participants."""
    participants: Dict[str, Dict[str, str]] = {}
    participant_list = _ask_text(
        "System participant repo ids (comma-separated):",
        default="",
    )
    for participant_id in _participant_entries_from_csv(participant_list):
        role = _ask_text(f"Role for {participant_id}:", default="")
        participants[participant_id] = {"role": role or ""}

    if participants:
        # Preserve existing system participants when the menu is used as an update flow.
        if read_ai_sdlc_config(base_dir) is None:
            write_system_participants(base_dir, participants)
        else:
            update_participant_entries(base_dir, participants)


def _add_local_participants_from_system(base_dir: Path) -> None:
    """Prompt to add selected system participants to the machine-local file."""
    config = read_ai_sdlc_config(base_dir)
    if config is None:
        print("No .ai-dev/ai-sdlc.json participants file found.", file=sys.stderr)
        return

    participants = _participant_map(_configured_participants(config))
    if not participants:
        print("No participants are listed in .ai-dev/ai-sdlc.json.", file=sys.stderr)
        return

    local_config = read_ai_sdlc_local_config(base_dir) or {}
    local_repos = local_config.get("ai_sdlc_local", {}).get("repos", {})
    existing_local_ids = set(local_repos) if isinstance(local_repos, dict) else set()
    available_ids = [
        participant_id
        for participant_id in sorted(participants)
        if participant_id not in existing_local_ids
    ]
    if not available_ids:
        print("All configured system participants already have local paths.")
        return

    print(f"Available participants: {', '.join(available_ids)}")
    raw_selection = _ask_text(
        "Participant repo ids to add to local paths (comma-separated, or 'all'):",
        default="all",
    )
    selected = _resolve_selected_participants(raw_selection, available_ids)
    if not selected:
        print("No matching participants selected.")
        return
    _configure_local_repo_paths(base_dir, selected)


def interactive_ai_sdlc_context_setup(base_dir: Path) -> None:
    """Prompt for explicit AI SDLC system metadata/local path actions."""
    if questionary is None:
        return

    choices = [
        questionary.Choice(
            _menu_title(
                "Create/update checked-in system participants",
                "writes portable .ai-dev/ai-sdlc.json",
            ),
            value="system",
        ),
        questionary.Choice(
            _menu_title(
                "Add participant local paths",
                "writes ignored .ai-dev/ai-sdlc.local.json",
            ),
            value="local",
        ),
        questionary.Choice(
            _menu_title("Back to main menu", "return without changes"),
            value="back",
        ),
    ]
    action = questionary.select(
        "AI SDLC context action:",
        choices=choices,
        style=_questionary_style(),
    ).ask()
    if action in (None, "back"):
        return
    if action == "system":
        _configure_system_participants(base_dir)
        return
    _add_local_participants_from_system(base_dir)


def interactive_configure_locations(base_dir: Path) -> None:
    """Prompt for where skills and the AI SDLC workspace live, then save the choice."""
    if questionary is None:
        return
    current = read_layout(base_dir)
    location = questionary.select(
        "Where should skills be installed?",
        choices=[
            questionary.Choice(
                _menu_title("In this repo", ".github/.codex/.claude skill folders"),
                value="repo",
            ),
            questionary.Choice(
                _menu_title("Globally", "per-user skill folders shared by all projects"),
                value="global",
            ),
        ],
        default=current.skills_location,
        style=_questionary_style(),
    ).ask()
    if location is None:
        return
    workspace = _ask_text(
        "AI SDLC workspace folder ('.' keeps docs in the repo):",
        default=current.workspace_setting or ".",
    )
    if workspace is None:
        return
    layout = read_layout(base_dir, location, workspace)
    save_layout(layout)
    _print_lines(
        ["Saved locations."]
        + (describe_layout(layout) or ["Default layout: everything in the repo."])
        + ["Run a sync to install files in the new locations."],
        pause=True,
    )


def _print_lines(lines: List[str], pause: bool = False) -> None:
    """Print one clear line per operation/status item and separate from menus."""
    for line in lines:
        print(line)
    # Add a separating blank line so subsequent interactive menus start clearly.
    print()
    try:
        sys.stdout.flush()
    except Exception:
        pass
    if pause:
        _pause_after_interactive_output()


def interactive_init_main_menu(base_dir: Path) -> object:
    """Prompt for the next interactive init action."""
    if questionary is None:
        print(
            "Error: questionary is not installed. Run ./setup.sh first.",
            file=sys.stderr,
        )
        raise SystemExit(1)

    _print_menu_banner(
        "Init Menu",
        [
            f"Target: {base_dir}",
            "Choose an area to sync, run status, or exit the tool.",
        ],
    )

    # Keep the process workspace visible in the main menu so users understand
    # that core sync includes AI SDLC docs, not only assistant config files.
    choices = [
        questionary.Choice(
            _menu_title("Skills", "sync or change selected assistant skills"),
            value="skills",
        ),
        questionary.Choice(
            _menu_title(
                "AI SDLC/core docs and tooling",
                "sync docs, templates, validators, and .ai-dev skeletons",
            ),
            value="core",
        ),
        questionary.Choice(
            _menu_title(
                "AI SDLC system metadata/local paths",
                "manage cross-repo participants and local checkout paths",
            ),
            value="ai-sdlc-context",
        ),
        questionary.Choice(
            _menu_title(
                "Configure locations",
                "install skills globally or keep AI SDLC docs outside the repo",
            ),
            value="locations",
        ),
        questionary.Choice(
            _menu_title(
                "Sync everything",
                "sync core docs/tooling and selected skills",
            ),
            value="all",
        ),
        questionary.Choice(
            _menu_title("Run status", "check missing or outdated managed files"),
            value="status",
        ),
        questionary.Choice(
            _menu_title("Exit tool", "return to the shell"),
            value="quit",
        ),
    ]
    try:
        result = questionary.select(
            "Select an action:",
            choices=choices,
            style=_questionary_style(),
        ).ask()
    except KeyboardInterrupt:
        return _MENU_QUIT
    if result is None:
        return _MENU_QUIT
    # Normalize the explicit menu choice to the shared quit sentinel.
    if result == "quit":
        return _MENU_QUIT
    return result


def interactive_skill_menu(
    base_dir: Path,
    skills_scope: Optional[List[str]],
    scope_source: str,
) -> object:
    """Prompt for the next skill-specific action."""
    if questionary is None:
        print(
            "Error: questionary is not installed. Run ./setup.sh first.",
            file=sys.stderr,
        )
        raise SystemExit(1)

    _print_menu_banner(
        "Skills",
        [
            f"Target: {base_dir}",
            f"Current scope: {_scope_label(skills_scope, scope_source)}",
        ],
    )

    choices = [
        questionary.Choice(
            _menu_title(
                "Sync using current scope",
                "install the saved skill selection",
            ),
            value="sync-current",
        ),
        questionary.Choice(
            _menu_title(
                "Change selection and sync",
                "choose skills, save selection, then install",
            ),
            value="change-and-sync",
        ),
        questionary.Choice(
            _menu_title("Back to main menu", "choose another setup area"),
            value="back",
        ),
        questionary.Choice(
            _menu_title("Exit tool", "return to the shell"),
            value="quit",
        ),
    ]
    try:
        result = questionary.select(
            "Select a skill action:",
            choices=choices,
            style=_questionary_style(),
        ).ask()
    except KeyboardInterrupt:
        return _MENU_QUIT
    if result is None:
        return _MENU_QUIT
    if result == "back":
        return _MENU_BACK
    if result == "quit":
        return _MENU_QUIT
    return result


def interactive_init_session(
    base_dir: Path,
    available_skills: List[str],
    initial_scope: Optional[List[str]],
    initial_scope_source: str,
    update_outdated: bool,
    output_style: str,
    use_color: bool,
) -> int:
    """Run the interactive init loop until the user quits."""
    skills_scope = initial_scope
    scope_source = initial_scope_source

    while True:
        action = interactive_init_main_menu(base_dir)
        # Accept both the normalized sentinel and the raw menu value defensively.
        if action is _MENU_QUIT or action == "quit":
            return 0

        if action == "status":
            # Reuse the regular status renderer inside the init loop.
            _print_lines(
                status_tooling(
                    base_dir,
                    output_style=output_style,
                    use_color=use_color,
                    skills_scope=skills_scope,
                    scope_source=scope_source,
                ),
                pause=True,
            )
            continue

        if action == "core":
            # Sync only non-skill templates so AI SDLC docs and repo config can
            # be updated independently from the installed skill set.
            _print_lines(
                sync_tooling(
                    base_dir,
                    update_outdated=update_outdated,
                    output_style=output_style,
                    use_color=use_color,
                    skills_scope=skills_scope,
                    scope_source=scope_source,
                    include_core=True,
                    include_skills=False,
                ),
                pause=True,
            )
            continue

        if action == "ai-sdlc-context":
            # Keep system metadata setup explicit; normal init does not force it.
            interactive_ai_sdlc_context_setup(workspace_dir(base_dir))
            continue

        if action == "locations":
            interactive_configure_locations(base_dir)
            continue

        if action == "all":
            # Keep a one-step option for users who still want the legacy full sync.
            _print_lines(
                sync_tooling(
                    base_dir,
                    update_outdated=update_outdated,
                    output_style=output_style,
                    use_color=use_color,
                    skills_scope=skills_scope,
                    scope_source=scope_source,
                ),
                pause=True,
            )
            continue

        if action != "skills":
            continue

        while True:
            skill_action = interactive_skill_menu(base_dir, skills_scope, scope_source)
            if skill_action is _MENU_QUIT:
                return 0
            if skill_action is _MENU_BACK:
                break

            if skill_action == "change-and-sync":
                # Allow users to update the manifest-backed skill selection from the menu.
                result = interactive_skill_selector(
                    available_skills,
                    preselected=skills_scope,
                )
                if result is _SELECTOR_CANCELLED:
                    continue
                skills_scope = result
                scope_source = "interactive"
                _persist_skills_scope(base_dir, skills_scope)

            # Sync only skill templates so users can manage skills separately from docs/core.
            _print_lines(
                sync_tooling(
                    base_dir,
                    update_outdated=update_outdated,
                    output_style=output_style,
                    use_color=use_color,
                    skills_scope=skills_scope,
                    scope_source=scope_source,
                    include_core=False,
                    include_skills=True,
                ),
                pause=True,
            )
            break


def _render_projects_list(
    registry: Dict[str, Any],
    output_style: str,
) -> List[str]:
    """Render registered project paths for humans and scripts."""
    lines = _render_branded_header("Command: projects list", output_style)
    lines.append("")
    projects = registry.get("projects", [])
    if not projects:
        lines.extend(
            _render_section("Projects:", ["No projects registered."], output_style)
        )
        return lines

    project_lines = [
        f"{item.get('name', '<unnamed>')} | {item.get('path', '<missing-path>')}"
        for item in projects
    ]
    lines.extend(_render_section("Projects:", project_lines, output_style))
    return lines


def _status_reasons(status: Dict[str, Any]) -> List[str]:
    """Return clear reasons for a project's current dashboard state."""
    reasons = status.get("update_reasons")
    if isinstance(reasons, list) and reasons:
        return [str(reason) for reason in reasons]
    if not status.get("path_exists", False):
        return ["Project path is missing"]
    if status.get("update_available"):
        return ["Project metadata or managed files changed"]
    return ["No action needed"]


def _project_state_label(status: Dict[str, Any]) -> Tuple[str, str]:
    """Return a friendly label and color for the project status badge."""
    if not status.get("path_exists", False):
        return "MISSING PATH", "bold_red"
    if status.get("update_available"):
        return "ACTION NEEDED", "bold_yellow"
    return "UP TO DATE", "bold_green"


def _pretty_field(label: str, value: str, use_color: bool) -> str:
    """Color field labels so project cards are easier to scan."""
    return f"  {_colorize(label + ':', 'cyan', use_color)} {value}"


def _render_project_statuses(
    statuses: List[Dict[str, Any]],
    output_style: str,
    use_color: bool = False,
) -> List[str]:
    """Render fleet status in a compact, scan-friendly form."""
    lines = _render_branded_header("Command: projects status", output_style)
    lines.append("")
    if not statuses:
        lines.extend(
            _render_section("Projects:", ["No projects registered."], output_style)
        )
        return lines

    if output_style == "minimal":
        rendered = []
        for status in statuses:
            file_counts = status["file_counts"]
            marker = "update-available" if status["update_available"] else "up-to-date"
            reasons = "; ".join(_status_reasons(status))
            rendered.append(
                (
                    f"{status.get('registered_name', status['name'])} | "
                    f"{marker} | manifest={status['manifest_state']} | "
                    f"igniteforge={status['recorded_version']}->{status['current_version']} | "
                    f"missing={file_counts['missing']} outdated={file_counts['outdated']} | "
                    f"reasons={reasons} | "
                    f"{status['path']}"
                )
            )
        lines.extend(_render_section("Projects:", rendered, output_style))
        return lines

    rendered: List[str] = []
    for status in statuses:
        file_counts = status["file_counts"]
        project_name = status.get("registered_name", status["name"])
        state_label, state_color = _project_state_label(status)
        state_badge = _colorize(f"[{state_label}]", state_color, use_color)
        reasons = "; ".join(_status_reasons(status))

        # Put each project in a small card so paths, reasons, and counts do not blend together.
        rendered.extend(
            [
                f"{state_badge} {_colorize(project_name, 'bold', use_color)}",
                _pretty_field("Path", status["path"], use_color),
                _pretty_field("System", status["system_label"], use_color),
                _pretty_field("Needs", reasons, use_color),
                _pretty_field(
                    "IgniteForge",
                    f"{status['recorded_version']} -> {status['current_version']}",
                    use_color,
                ),
                _pretty_field(
                    "Files",
                    f"missing={file_counts['missing']}, "
                    f"outdated={file_counts['outdated']}, "
                    f"present={file_counts['present']}",
                    use_color,
                ),
                _pretty_field("Manifest", status["manifest_state"], use_color),
                "",
            ]
        )
    if rendered and rendered[-1] == "":
        rendered.pop()
    lines.extend(_render_section("Projects:", rendered, output_style))
    return lines


def _render_sync_preview(
    project_path: Path,
    plan: Dict[str, Any],
    output_style: str,
    use_color: bool,
) -> List[str]:
    """Render the planned changes for one project update."""
    lines = _render_branded_header("Command: projects update preview", output_style)
    lines.extend(["", f"Target: {project_path}", ""])
    actionable = [
        item
        for item in plan["folders"] + plan["files"]
        if item["state"] in {"CREATE", "UPDATE", "SKIP-OUTDATED", "DELETE", "PRESERVE"}
    ]
    if not actionable:
        preview_lines = [
            _format_event("OK", "No file changes required.", output_style, use_color)
        ]
    else:
        preview_lines = [
            _format_event(item["state"], item["path"], output_style, use_color)
            for item in actionable
        ]
    lines.extend(_render_section("Preview:", preview_lines, output_style))
    lines.append("")
    lines.extend(
        _render_section(
            "Summary:",
            [
                _render_summary("folders", plan["folder_counts"]),
                _render_summary("files", plan["file_counts"]),
            ],
            output_style,
        )
    )
    return lines


def _skills_scope_for_project(
    project_path: Path, available_skills: List[str]
) -> Optional[List[str]]:
    """Resolve a registered project's saved skill scope, defaulting safely to all."""
    manifest = read_manifest(project_path)
    if manifest is None:
        return None
    return resolve_skills_scope(None, manifest, available_skills)


def _confirm_update(project_path: Path, assume_yes: bool) -> bool:
    """Require a clear confirmation before modifying a registered project."""
    if assume_yes:
        return True
    if not sys.stdin.isatty():
        print(
            f"Refusing to update {project_path} without --yes in a non-interactive shell.",
            file=sys.stderr,
        )
        return False
    return _ask_confirm(f"Apply update to {project_path}?", default=False)


def _update_project_from_preview(
    project_path: Path,
    available_skills: List[str],
    output_style: str,
    use_color: bool,
    assume_yes: bool,
) -> int:
    """Preview then optionally apply updates for one project."""
    resolved = project_path.resolve()
    if not resolved.is_dir():
        print(f"Error: project path does not exist: {resolved}", file=sys.stderr)
        return 1

    skills_scope = _skills_scope_for_project(resolved, available_skills)
    plan = compute_sync_plan(resolved, skills_scope=skills_scope)
    _print_lines(_render_sync_preview(resolved, plan, output_style, use_color))
    if not _confirm_update(resolved, assume_yes):
        return 1

    _print_lines(
        sync_tooling(
            resolved,
            output_style=output_style,
            use_color=use_color,
            skills_scope=skills_scope,
            scope_source="manifest",
        )
    )
    register_project(resolved)
    return 0


def _project_registry_hints(statuses: List[Dict[str, Any]]) -> List[str]:
    """Summarize registry health at the top of the project TUI."""
    missing_paths = sum(1 for status in statuses if not status["path_exists"])
    updates = sum(1 for status in statuses if status["update_available"])
    ready = len(statuses) - missing_paths - updates
    missing_color = "bold_red" if missing_paths else "bold_green"
    return [
        _dashboard_dev_kit_hint(),
        (
            f"{_tty_metric('Registered', len(statuses), 'bold_blue')}  "
            f"{_tty_metric('Ready', ready, 'bold_green')}  "
            f"{_tty_metric('Updates', updates, 'bold_yellow')}  "
            f"{_tty_metric('Missing paths', missing_paths, missing_color)}"
        ),
    ]


def _dashboard_init_scope(
    target: Path,
    available_skills: List[str],
) -> Tuple[Optional[List[str]], str]:
    """Read a target project's saved skill choice before opening init tools."""
    manifest = read_manifest(target)
    if manifest is None:
        return None, "default"
    return resolve_skills_scope(None, manifest, available_skills), "manifest"


def _dashboard_target_choices(
    statuses: List[Dict[str, Any]],
) -> List[object]:
    """Build the project picker used before opening init tools."""
    valid = [status for status in statuses if status["path_exists"]]
    choices: List[object] = [
        questionary.Choice(
            _menu_title("Current directory", "use the shell's current working tree"),
            value=str(Path.cwd().resolve()),
        ),
        questionary.Choice(
            _menu_title("Enter another path", "type or autocomplete a project path"),
            value="__custom__",
        ),
    ]
    if valid:
        choices.append(questionary.Separator("-- Registered projects --"))
        choices.extend(
            questionary.Choice(
                f"{status.get('registered_name', status['name'])}  {status['path']}",
                value=status["path"],
            )
            for status in valid
        )
    choices.append(questionary.Separator("-- Navigation --"))
    choices.append(
        questionary.Choice(
            _menu_title("Back to dashboard", "return without opening init tools"),
            value="__back__",
        )
    )
    return choices


def _select_dashboard_init_target(
    statuses: List[Dict[str, Any]],
) -> Optional[Path]:
    """Ask which project should receive the init menu actions."""
    selected = questionary.select(
        "Open init tools for which project?",
        choices=_dashboard_target_choices(statuses),
        style=_questionary_style(),
    ).ask()
    if selected in (None, "__back__"):
        return None
    if selected == "__custom__":
        return _ask_path("Project path:")
    return Path(str(selected)).expanduser().resolve()


def _open_dashboard_init_tools(
    statuses: List[Dict[str, Any]],
    available_skills: List[str],
    output_style: str,
    use_color: bool,
) -> None:
    """Open the regular init menu from Dashboard for the selected project."""
    target = _select_dashboard_init_target(statuses)
    if target is None:
        return
    if not target.is_dir():
        print(f"Error: project path does not exist: {target}", file=sys.stderr)
        _pause_after_interactive_output()
        return
    skills_scope, scope_source = _dashboard_init_scope(target, available_skills)
    interactive_init_session(
        target,
        available_skills,
        initial_scope=skills_scope,
        initial_scope_source=scope_source,
        update_outdated=True,
        output_style=output_style,
        use_color=use_color,
    )


def interactive_projects_questionary(
    available_skills: List[str],
    output_style: str,
    use_color: bool,
) -> int:
    """Run the questionary dashboard."""
    if questionary is None:
        print(
            "Error: questionary is not installed. Run ./setup.sh first.",
            file=sys.stderr,
        )
        return 1

    while True:
        statuses = registered_project_statuses(available_skills)
        _print_menu_banner("Dashboard", _project_registry_hints(statuses))
        action = questionary.select(
            "Select an action:",
            choices=[
                questionary.Separator("-- Setup tools --"),
                questionary.Choice(
                    _menu_title(
                        "Open init tools",
                        "skills, core docs/tooling, AI SDLC context, sync, and status",
                    ),
                    value="init-tools",
                ),
                questionary.Separator("-- Project actions --"),
                questionary.Choice(
                    _menu_title(
                        "View status",
                        "readable health report for every registered project",
                    ),
                    value="status",
                ),
                questionary.Choice(
                    _menu_title("Register project", "add a repo to this dashboard"),
                    value="register",
                ),
                questionary.Choice(
                    _menu_title(
                        "Update project", "preview and apply IgniteForge files"
                    ),
                    value="update",
                ),
                questionary.Choice(
                    _menu_title(
                        "Remove missing project", "clean broken registry paths"
                    ),
                    value="remove",
                ),
                questionary.Separator("-- Session --"),
                questionary.Choice(
                    _menu_title("Exit", "return to the shell"),
                    value="exit",
                ),
            ],
            style=_questionary_style(),
        ).ask()
        if action in (None, "exit"):
            return 0
        if action == "init-tools":
            _open_dashboard_init_tools(
                statuses,
                available_skills,
                output_style,
                use_color,
            )
            continue
        if action == "status":
            _print_lines(
                _render_project_statuses(statuses, output_style, use_color),
                pause=True,
            )
            continue
        if action == "register":
            project_path = _ask_path("Project path:")
            if project_path is not None and project_path.is_dir():
                register_project(project_path)
            continue
        if action == "remove":
            missing = [status for status in statuses if not status["path_exists"]]
            if not missing:
                print("No missing registered projects.")
                continue
            selected = questionary.select(
                "Remove which project?",
                choices=[
                    questionary.Choice(status["path"], value=status["path"])
                    for status in missing
                ],
                style=_questionary_style(),
            ).ask()
            if selected:
                remove_registered_project(Path(selected))
            continue
        if action == "update":
            valid = [status for status in statuses if status["path_exists"]]
            if not valid:
                print("No valid registered projects to update.")
                continue
            selected = questionary.select(
                "Update which project?",
                choices=[
                    questionary.Choice(
                        f"{status.get('registered_name', status['name'])} | {status['path']}",
                        value=status["path"],
                    )
                    for status in valid
                ],
                style=_questionary_style(),
            ).ask()
            if selected:
                _update_project_from_preview(
                    Path(selected),
                    available_skills,
                    output_style,
                    use_color,
                    assume_yes=False,
                )


def _resolve_target_dir(target_arg: Optional[str]) -> Optional[Path]:
    """Resolve the target project directory from CLI arg or interactive prompt.

    Returns None if the user cancels the interactive prompt.
    """
    if target_arg is not None:
        target = Path(target_arg).resolve()
        if not target.is_dir():
            print(f"Error: target directory does not exist: {target}", file=sys.stderr)
            raise SystemExit(1)
        return target

    if sys.stdin.isatty() and questionary is not None:
        _print_menu_banner(
            BRAND_TITLE,
            [
                "Select the project directory where AI tooling will be set up.",
                "Type a path or use Tab to autocomplete.",
            ],
        )
        try:
            answer = questionary.path(
                "Target project directory:",
                only_directories=True,
                style=_questionary_style(),
            ).ask()
        except KeyboardInterrupt:
            return None
        if answer is None:
            return None
        target = Path(answer).resolve()
        if not target.is_dir():
            print(f"Error: target directory does not exist: {target}", file=sys.stderr)
            raise SystemExit(1)
        return target

    return Path.cwd()


def main() -> int:
    """Run CLI command from the current working directory."""
    parser = build_parser()
    args = parser.parse_args()
    use_color = _supports_color(getattr(args, "no_color", False))
    available_skills = discover_skills()

    if args.command == "projects":
        if args.projects_command == "register":
            base_dir = _resolve_target_dir(args.target)
            if base_dir is None:
                return 0
            entry = register_project(base_dir)
            _print_lines(
                _render_branded_header("Command: projects register", args.style)
                + [
                    "",
                    f"Registered: {entry['name']}",
                    f"Path: {entry['path']}",
                ]
            )
            return 0

        if args.projects_command == "list":
            _print_lines(_render_projects_list(read_project_registry(), args.style))
            return 0

        if args.projects_command == "status":
            if args.json:
                print(json.dumps(project_dashboard_json(available_skills), indent=2))
                return 0
            _print_lines(
                _render_project_statuses(
                    registered_project_statuses(available_skills),
                    args.style,
                    use_color,
                )
            )
            return 0

        if args.projects_command == "remove":
            target = Path(args.target).expanduser().resolve()
            removed = remove_registered_project(target)
            _print_lines(
                _render_branded_header("Command: projects remove", args.style)
                + [
                    "",
                    ("Removed" if removed else "Not registered") + f": {target}",
                ]
            )
            return 0 if removed else 1

        if args.projects_command == "update":
            if args.all:
                statuses = registered_project_statuses(available_skills)
                result = 0
                for status in statuses:
                    if not status["path_exists"]:
                        print(
                            f"Skipping missing project path: {status['path']}",
                            file=sys.stderr,
                        )
                        result = 1
                        continue
                    update_result = _update_project_from_preview(
                        Path(status["path"]),
                        available_skills,
                        args.style,
                        use_color,
                        assume_yes=args.yes,
                    )
                    result = result or update_result
                return result

            base_dir = _resolve_target_dir(args.target)
            if base_dir is None:
                return 0
            return _update_project_from_preview(
                base_dir,
                available_skills,
                args.style,
                use_color,
                assume_yes=args.yes,
            )

        if args.projects_command == "tui":
            return interactive_projects_questionary(
                available_skills,
                args.style,
                use_color,
            )

    if args.command == "system":
        base_dir = _resolve_target_dir(args.target)
        if base_dir is None:
            return 0
        # System metadata lives in the AI SDLC workspace, which may be outside the repo.
        base_dir = workspace_dir(base_dir)
        try:
            if args.system_command == "map-local-repo":
                map_local_system_repository(
                    base_dir,
                    args.repo_id,
                    Path(args.path).expanduser(),
                )
                _print_lines(
                    _render_branded_header("Command: system map-local-repo", args.style)
                    + [
                        "",
                        f"Mapped locally: {args.repo_id}",
                        f"Path: {Path(args.path).expanduser().resolve()}",
                        f"Updated: {AI_SDLC_LOCAL_CONFIG_FILE} (ignored by Git)",
                    ]
                )
                return 0

            if not args.confirm_admin_change:
                print(
                    "Error: adding a participant changes checked-in admin-managed metadata. "
                    "Pass --confirm-admin-change after team review.",
                    file=sys.stderr,
                )
                return 1
            add_admin_system_participant(base_dir, args.repo_id, args.role)
            _print_lines(
                _render_branded_header("Command: system add-participant", args.style)
                + [
                    "",
                    f"Added participant: {args.repo_id}",
                    f"Role: {args.role.strip()}",
                    f"Updated: {AI_SDLC_CONFIG_FILE} (checked in; review before commit)",
                ]
            )
            return 0
        except ValueError as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 1

    base_dir = _resolve_target_dir(args.target)
    if base_dir is None:
        return 0

    manifest = read_manifest(base_dir)
    layout = read_layout(base_dir, args.skills_location, args.workspace)

    if args.command == "init":
        # Determine scope source and resolve skills scope.
        if args.select_skills and args.skills is not None:
            print(
                "Error: --select-skills and --skills cannot be used together.",
                file=sys.stderr,
            )
            return 1

        if manifest is not None:
            skills_scope = resolve_skills_scope(None, manifest, available_skills)
            scope_source = "manifest"
        else:
            skills_scope = None
            scope_source = "default"

        if args.skills_location is not None or args.workspace is not None:
            # Save explicit layout choices so later runs and assistants reuse them.
            save_layout(layout)

        if (
            sys.stdin.isatty()
            and questionary is not None
            and args.skills is None
            and not args.select_skills
        ):
            return interactive_init_session(
                base_dir,
                available_skills,
                initial_scope=skills_scope,
                initial_scope_source=scope_source,
                update_outdated=not args.missing_only,
                output_style=args.style,
                use_color=use_color,
            )

        if args.select_skills:
            # Launch interactive selector.
            preselected = skills_scope
            print()
            print(f"  {_tty_title('Target:')} {base_dir}")
            print(
                f"  {_tty_hint('Select skills to install. Use ↑↓ to move, Space to toggle, Enter to confirm.')}"
            )
            print()
            result = interactive_skill_selector(available_skills, preselected)
            if result is _SELECTOR_CANCELLED:
                return 0
            skills_scope = result
            scope_source = "interactive"
            # Persist selection.
            _persist_skills_scope(base_dir, skills_scope)
        elif args.skills is not None:
            try:
                skills_scope = resolve_skills_scope(args.skills, None, available_skills)
            except ValueError as exc:
                print(f"Error: {exc}", file=sys.stderr)
                return 1
            scope_source = "cli"

        lines = sync_tooling(
            base_dir,
            update_outdated=not args.missing_only,
            output_style=args.style,
            use_color=use_color,
            skills_scope=skills_scope,
            scope_source=scope_source,
        )
    else:
        # status command
        if args.skills is not None:
            try:
                skills_scope = resolve_skills_scope(args.skills, None, available_skills)
            except ValueError as exc:
                print(f"Error: {exc}", file=sys.stderr)
                return 1
            scope_source = "cli"
        elif manifest is not None:
            skills_scope = resolve_skills_scope(None, manifest, available_skills)
            scope_source = "manifest"
        else:
            skills_scope = None
            scope_source = "default"

        if args.json:
            print(
                json.dumps(
                    status_tooling_json(
                        base_dir,
                        skills_scope=skills_scope,
                        scope_source=scope_source,
                        layout=layout,
                    ),
                    indent=2,
                )
            )
            return 0

        lines = status_tooling(
            base_dir,
            output_style=args.style,
            use_color=use_color,
            skills_scope=skills_scope,
            scope_source=scope_source,
            layout=layout,
        )

    _print_lines(lines)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
