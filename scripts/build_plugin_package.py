#!/usr/bin/env python3
"""Build an installable Codex plugin from the staged canonical skill."""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import uuid
from pathlib import Path, PurePosixPath


ROOT = Path(__file__).resolve().parents[1]
SKILL_NAME = "read-between"
ROOT_FILES = {
    "SKILL.md",
    "README.md",
    "README.en.md",
    "ARCHITECTURE.md",
    "CHANGELOG-v1.md",
    "CHANGELOG-v2.md",
    "LICENSE",
}
SKILL_PREFIXES = ("agents/", "assets/", "references/", "examples/")
COMMUNITY_FILES = {
    ".github/CODE_OF_CONDUCT.md",
    ".github/CONTRIBUTING.md",
    ".github/SECURITY.md",
    ".github/SUPPORT.md",
}
PLUGIN_ASSETS = {
    "assets/icon-small.png",
    "assets/icon-large.png",
    "assets/social-preview.png",
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output",
        required=True,
        type=Path,
        help="New plugin package directory; content is read from the Git index",
    )
    return parser.parse_args()


def git_index() -> dict[str, str]:
    result = subprocess.run(
        ["git", "ls-files", "--stage", "-z"],
        cwd=ROOT,
        capture_output=True,
        check=True,
    )
    entries: dict[str, str] = {}
    for record in result.stdout.split(b"\0"):
        if not record:
            continue
        metadata, raw_path = record.split(b"\t", 1)
        mode, _object_id, stage = metadata.decode("ascii").split()
        path = raw_path.decode("utf-8")
        if stage != "0":
            raise ValueError(f"unmerged Git index entry cannot be packaged: {path}")
        if mode == "120000":
            raise ValueError(f"symbolic links are not allowed in the plugin package: {path}")
        if mode not in {"100644", "100755"}:
            raise ValueError(f"unsupported Git mode {mode} for package file: {path}")
        entries[path] = mode
    return entries


def staged_bytes(path: str) -> bytes:
    return subprocess.run(
        ["git", "show", f":{path}"],
        cwd=ROOT,
        capture_output=True,
        check=True,
    ).stdout


def is_runtime_script(path: str) -> bool:
    pure = PurePosixPath(path)
    return (
        pure.parent == PurePosixPath("scripts")
        and pure.suffix in {".py", ".ps1"}
        and pure.name != "build_plugin_package.py"
    )


def skill_paths(entries: dict[str, str]) -> list[str]:
    selected = []
    for path in entries:
        if path in ROOT_FILES or path in COMMUNITY_FILES:
            selected.append(path)
        elif path.startswith(SKILL_PREFIXES):
            selected.append(path)
        elif is_runtime_script(path):
            selected.append(path)
    return sorted(selected)


def write_index_file(destination: Path, source_path: str, mode: str) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(staged_bytes(source_path))
    if mode == "100755" and os.name != "nt":
        destination.chmod(0o755)


def ensure_safe_output(output: Path) -> Path:
    output = output.expanduser().resolve()
    if output == ROOT or output.is_relative_to(ROOT):
        raise ValueError("output must be outside the source root to prevent recursive packaging")
    if output.exists():
        raise ValueError(f"output must be a new directory: {output}")
    return output


def build_plugin(output: Path) -> Path:
    output = ensure_safe_output(output)
    entries = git_index()
    required = {".codex-plugin/plugin.json", "SKILL.md", *PLUGIN_ASSETS}
    missing = sorted(required - entries.keys())
    if missing:
        raise ValueError(
            "required package files are not staged in the Git index: " + ", ".join(missing)
        )

    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = output.parent / f".{output.name}.tmp-{uuid.uuid4().hex}"
    if temporary.exists():
        raise ValueError(f"temporary package path unexpectedly exists: {temporary}")

    try:
        write_index_file(
            temporary / ".codex-plugin" / "plugin.json",
            ".codex-plugin/plugin.json",
            entries[".codex-plugin/plugin.json"],
        )
        for path in sorted(PLUGIN_ASSETS):
            write_index_file(temporary / path, path, entries[path])

        packaged_skill = temporary / "skills" / SKILL_NAME
        for path in skill_paths(entries):
            write_index_file(packaged_skill / Path(PurePosixPath(path)), path, entries[path])

        if (packaged_skill / "SKILL.md").read_bytes() != staged_bytes("SKILL.md"):
            raise ValueError("packaged SKILL.md does not match the canonical Git index entry")
        temporary.replace(output)
    except BaseException:
        shutil.rmtree(temporary, ignore_errors=True)
        raise

    return output


def main() -> None:
    args = parse_args()
    try:
        plugin_root = build_plugin(args.output)
    except (OSError, subprocess.CalledProcessError, ValueError) as error:
        raise SystemExit(str(error)) from error
    print(f"Plugin package built from Git index: {plugin_root}")


if __name__ == "__main__":
    main()
