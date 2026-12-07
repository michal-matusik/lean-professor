#!/usr/bin/env python3
"""Create a lean study workspace and install the skill for Claude Code and/or Codex."""

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1]
INSTALL = {"claude": ".claude", "codex": ".agents"}


def install_skill(dest: Path, agents):
    for agent in agents:
        target = dest / INSTALL[agent] / "skills" / SKILL.name
        if target.exists():
            print(f"skill already installed at {target}, left unchanged")
            continue
        target.mkdir(parents=True)
        shutil.copy2(SKILL / "SKILL.md", target / "SKILL.md")
        shutil.copytree(SKILL / "references", target / "references")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("workspace", type=Path)
    p.add_argument("--agent", choices=("claude", "codex", "both", "none"), default="both")
    p.add_argument("--install-only", action="store_true", help="only install the skill into an existing workspace")
    a = p.parse_args()
    dest = a.workspace.expanduser().resolve()
    agents = {"both": ("claude", "codex"), "none": ()}.get(a.agent, (a.agent,))
    if a.install_only:
        if not (dest / "study.py").exists():
            p.exit(2, "not a study workspace (no study.py)\n")
    else:
        if dest.exists() and any(dest.iterdir()):
            p.exit(2, f"{dest} exists and is not empty; refusing to overwrite\n")
        shutil.copytree(SKILL / "assets" / "starter", dest, dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache", "log.jsonl"))
        (dest / "log.jsonl").touch()
        perms = dest / "claude-settings.json"
        if perms.exists():  # agent permissions: deny writes to work/, archive/, log.jsonl
            (dest / ".claude").mkdir(exist_ok=True)
            perms.replace(dest / ".claude" / "settings.json")
        subprocess.run([sys.executable, "study.py", "change", "--what", "workspace created",
                        "--reason", "initial map, sources and rules"], cwd=dest, check=True)
    install_skill(dest, agents)
    print(f"workspace ready: {dest}\nnext: cd {dest} && python3 study.py status")


if __name__ == "__main__":
    main()
