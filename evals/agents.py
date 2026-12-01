"""Headless coding-agent adapters with one interface: run(prompt, workspace, log_dir)."""

import json
import subprocess
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Dict, List, Optional


@dataclass
class AgentResult:
    exit_code: int
    duration_s: float
    final_message: str = ""
    cost_usd: Optional[float] = None
    usage: Dict = field(default_factory=dict)
    timed_out: bool = False

    def to_dict(self) -> Dict:
        return asdict(self)


def _run(cmd: List[str], cwd: Path, log_dir: Path, timeout_s: int):
    log_dir.mkdir(parents=True, exist_ok=True)
    (log_dir / "command.json").write_text(json.dumps(cmd, indent=2) + "\n")
    start = time.monotonic()
    try:
        proc = subprocess.run(
            cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout_s, stdin=subprocess.DEVNULL
        )
        stdout, stderr, code, timed_out = proc.stdout, proc.stderr, proc.returncode, False
    except subprocess.TimeoutExpired as exc:
        stdout = exc.stdout.decode() if isinstance(exc.stdout, bytes) else (exc.stdout or "")
        stderr = exc.stderr.decode() if isinstance(exc.stderr, bytes) else (exc.stderr or "")
        code, timed_out = -1, True
    duration = round(time.monotonic() - start, 1)
    (log_dir / "stdout.txt").write_text(stdout)
    (log_dir / "stderr.txt").write_text(stderr)
    return stdout, code, timed_out, duration


class ClaudeAdapter:
    """Claude Code in print mode, limited to file tools and git, without user-level settings."""

    name = "claude"
    TOOLS = "Read,Grep,Glob,Edit,Write,Skill,Bash(git:*),Bash(ls:*)"

    def __init__(self, model: Optional[str] = None):
        self.model = model

    def command(self, prompt: str) -> List[str]:
        cmd = [
            "claude", "-p", prompt,
            "--output-format", "json",
            "--permission-mode", "acceptEdits",
            "--allowedTools", self.TOOLS,
            "--setting-sources", "project,local",
            "--no-session-persistence",
        ]
        if self.model:
            cmd += ["--model", self.model]
        return cmd

    def run(self, prompt: str, workspace: Path, log_dir: Path, timeout_s: int) -> AgentResult:
        stdout, code, timed_out, duration = _run(self.command(prompt), workspace, log_dir, timeout_s)
        result = AgentResult(exit_code=code, duration_s=duration, timed_out=timed_out)
        try:
            data = json.loads(stdout)
        except json.JSONDecodeError:
            result.final_message = stdout[-2000:]
            return result
        result.final_message = str(data.get("result", ""))
        result.cost_usd = data.get("total_cost_usd")
        result.usage = data.get("usage") or {}
        if data.get("is_error") and result.exit_code == 0:
            result.exit_code = 1
        return result


class CodexAdapter:
    """Codex CLI exec mode with a workspace-write sandbox."""

    name = "codex"

    def __init__(self, model: Optional[str] = None):
        self.model = model

    def command(self, prompt: str, workspace: Path, last_message: Path) -> List[str]:
        cmd = [
            "codex", "exec",
            "-C", str(workspace),
            "-s", "workspace-write",
            "--skip-git-repo-check",
            "--json",
            "-o", str(last_message),
        ]
        if self.model:
            cmd += ["-m", self.model]
        return cmd + [prompt]

    def run(self, prompt: str, workspace: Path, log_dir: Path, timeout_s: int) -> AgentResult:
        log_dir.mkdir(parents=True, exist_ok=True)
        last_message = log_dir / "last_message.txt"
        stdout, code, timed_out, duration = _run(
            self.command(prompt, workspace, last_message), workspace, log_dir, timeout_s
        )
        result = AgentResult(exit_code=code, duration_s=duration, timed_out=timed_out)
        if last_message.exists():
            result.final_message = last_message.read_text()
        # JSONL events; keep the last reported token usage, whatever its event shape.
        for line in stdout.splitlines():
            try:
                event = json.loads(line)
            except json.JSONDecodeError:
                continue
            usage = _find_key(event, "usage")
            if isinstance(usage, dict):
                result.usage = usage
        return result


def _find_key(obj, key):
    if isinstance(obj, dict):
        if key in obj:
            return obj[key]
        for value in obj.values():
            found = _find_key(value, key)
            if found is not None:
                return found
    elif isinstance(obj, list):
        for value in obj:
            found = _find_key(value, key)
            if found is not None:
                return found
    return None


def make_agent(name: str, model: Optional[str] = None):
    adapters = {"claude": ClaudeAdapter, "codex": CodexAdapter}
    if name not in adapters:
        raise ValueError(f"unknown agent {name!r}; choose from {sorted(adapters)}")
    return adapters[name](model)
