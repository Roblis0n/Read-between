#!/usr/bin/env python3
"""Parse and smoke-test read-between PowerShell release entry points.

Windows uses Windows PowerShell 5.1 deliberately. Other platforms use pwsh.
The validator is standard-library-only so it can run in a staged plugin tree.
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


def find_powershell(explicit: str | None = None) -> str:
    if explicit:
        resolved = shutil.which(explicit) or (
            explicit if Path(explicit).is_file() else None
        )
    elif os.name == "nt":
        resolved = shutil.which("powershell.exe")
    else:
        resolved = shutil.which("pwsh")
    if not resolved:
        expected = "powershell.exe (Windows PowerShell 5.1)" if os.name == "nt" else "pwsh"
        raise RuntimeError(f"Required PowerShell executable not found: {expected}")
    return str(Path(resolved).resolve())


def powershell_prefix(executable: str) -> list[str]:
    command = [executable, "-NoLogo", "-NoProfile", "-NonInteractive"]
    if Path(executable).name.lower() == "powershell.exe":
        command.extend(("-ExecutionPolicy", "Bypass"))
    return command


def run_checked(command: list[str], cwd: Path, env: dict[str, str] | None = None) -> str:
    result = subprocess.run(
        command,
        cwd=cwd,
        env=env,
        text=True,
        encoding="utf-8",
        errors="replace",
        capture_output=True,
        timeout=120,
        check=False,
    )
    if result.returncode != 0:
        rendered = " ".join(command)
        raise RuntimeError(
            f"Command failed ({result.returncode}): {rendered}\n"
            f"{result.stdout}{result.stderr}"
        )
    return result.stdout


def validate_parse(skill_root: Path, executable: str) -> int:
    scripts = sorted(skill_root.rglob("*.ps1"))
    if not scripts:
        raise RuntimeError(f"No PowerShell scripts found under {skill_root}")
    parser = (
        "$tokens=$null; $errors=$null; "
        "[System.Management.Automation.Language.Parser]::ParseFile("
        "$env:RB_PS_PARSE_TARGET, [ref]$tokens, [ref]$errors) | Out-Null; "
        "if ($errors.Count -gt 0) { "
        "$errors | ForEach-Object { [Console]::Error.WriteLine($_.ToString()) }; "
        "exit 1 }"
    )
    for script in scripts:
        environment = os.environ.copy()
        environment["RB_PS_PARSE_TARGET"] = str(script.resolve())
        run_checked(
            powershell_prefix(executable) + ["-Command", parser],
            skill_root,
            environment,
        )
    return len(scripts)


def validate_smokes(skill_root: Path, executable: str) -> None:
    scripts_dir = skill_root / "scripts"
    required = (
        scripts_dir / "validate_contract.ps1",
        scripts_dir / "redact_transcript.ps1",
        scripts_dir / "validate_memory_store.ps1",
    )
    missing = [str(path) for path in required if not path.is_file()]
    if missing:
        raise RuntimeError("Missing PowerShell smoke entry points: " + ", ".join(missing))

    prefix = powershell_prefix(executable)
    run_checked(prefix + ["-File", str(required[0])], skill_root)

    with tempfile.TemporaryDirectory(prefix="read-between-ps-") as directory:
        temporary = Path(directory)
        transcript = temporary / "transcript.txt"
        redacted = temporary / "redacted.txt"
        transcript.write_text(
            "SyntheticName called 13800138000.\n",
            encoding="utf-8-sig",
        )
        run_checked(
            prefix
            + [
                "-File",
                str(required[1]),
                "-InputFile",
                str(transcript),
                "-OutputFile",
                str(redacted),
                "-NamesToRedact",
                "SyntheticName",
            ],
            skill_root,
        )
        content = redacted.read_text(encoding="utf-8-sig")
        for secret in ("SyntheticName", "13800138000"):
            if secret in content:
                raise RuntimeError(f"Redaction smoke leaked fixture value: {secret}")
        for placeholder in ("[Person_1]", "[REDACTED_PHONE]"):
            if placeholder not in content:
                raise RuntimeError(
                    f"Redaction smoke omitted expected placeholder: {placeholder}"
                )

        run_checked(
            prefix
            + [
                "-File",
                str(required[2]),
                "-DataRoot",
                str(temporary / "not-initialized"),
            ],
            skill_root,
        )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--skill-root",
        type=Path,
        default=Path(__file__).resolve().parents[1],
        help="Root Skill or staged plugin Skill directory",
    )
    parser.add_argument(
        "--powershell",
        help="Explicit PowerShell executable (mainly for controlled CI)",
    )
    args = parser.parse_args(argv)

    skill_root = args.skill_root.resolve()
    if not (skill_root / "SKILL.md").is_file():
        print(f"ERROR: Not a read-between Skill root: {skill_root}", file=sys.stderr)
        return 2
    try:
        executable = find_powershell(args.powershell)
        count = validate_parse(skill_root, executable)
        validate_smokes(skill_root, executable)
    except (OSError, RuntimeError, subprocess.SubprocessError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1

    print(
        f"PowerShell compatibility validation passed: {count} scripts; "
        "parser, contract, redaction, and memory smokes."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
