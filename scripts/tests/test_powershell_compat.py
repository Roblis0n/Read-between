from __future__ import annotations

import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[2]
COMPATIBILITY_VALIDATOR = ROOT / "scripts" / "validate_powershell_compat.py"


def powershell_executable() -> str | None:
    if os.name == "nt":
        return shutil.which("powershell.exe")
    return shutil.which("pwsh")


class PowerShellCompatibilityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.powershell = powershell_executable()
        if cls.powershell is None:
            raise unittest.SkipTest("PowerShell is unavailable on this platform")

    def run_powershell(
        self, *arguments: str, expected: int = 0
    ) -> subprocess.CompletedProcess[str]:
        command = [self.powershell, "-NoLogo", "-NoProfile", "-NonInteractive"]
        if Path(self.powershell).name.lower() == "powershell.exe":
            command.extend(("-ExecutionPolicy", "Bypass"))
        command.extend(arguments)
        result = subprocess.run(
            command,
            cwd=ROOT,
            text=True,
            encoding="utf-8",
            errors="replace",
            capture_output=True,
            timeout=60,
            check=False,
        )
        self.assertEqual(result.returncode, expected, result.stdout + result.stderr)
        return result

    def test_all_tracked_powershell_scripts_parse(self) -> None:
        tracked = subprocess.run(
            ["git", "ls-files", "--", "*.ps1"],
            cwd=ROOT,
            text=True,
            encoding="utf-8",
            capture_output=True,
            check=True,
        ).stdout.splitlines()
        self.assertTrue(tracked)
        parser = (
            "$tokens=$null; $errors=$null; "
            "[System.Management.Automation.Language.Parser]::ParseFile("
            "$env:RB_PS_PARSE_TARGET, [ref]$tokens, [ref]$errors) | Out-Null; "
            "if ($errors.Count -gt 0) { "
            "$errors | ForEach-Object { [Console]::Error.WriteLine($_.ToString()) }; "
            "exit 1 }"
        )
        failures = []
        for relative in tracked:
            environment = os.environ.copy()
            environment["RB_PS_PARSE_TARGET"] = str(ROOT / relative)
            result = subprocess.run(
                [
                    self.powershell,
                    "-NoLogo",
                    "-NoProfile",
                    "-NonInteractive",
                    "-Command",
                    parser,
                ],
                cwd=ROOT,
                env=environment,
                text=True,
                encoding="utf-8",
                errors="replace",
                capture_output=True,
                timeout=30,
                check=False,
            )
            if result.returncode != 0:
                failures.append(f"{relative}: {result.stdout}{result.stderr}")
        self.assertEqual(failures, [], "\n".join(failures))

    def test_redaction_and_memory_validation_smokes(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            temporary = Path(directory)
            transcript = temporary / "transcript.txt"
            redacted = temporary / "redacted.txt"
            transcript.write_text(
                "SyntheticName called 13800138000.\n",
                encoding="utf-8-sig",
            )
            self.run_powershell(
                "-File",
                str(ROOT / "scripts" / "redact_transcript.ps1"),
                "-InputFile",
                str(transcript),
                "-OutputFile",
                str(redacted),
                "-NamesToRedact",
                "SyntheticName",
            )
            content = redacted.read_text(encoding="utf-8-sig")
            self.assertNotIn("SyntheticName", content)
            self.assertNotIn("13800138000", content)
            self.assertIn("[Person_1]", content)
            self.assertIn("[REDACTED_PHONE]", content)

            self.run_powershell(
                "-File",
                str(ROOT / "scripts" / "validate_memory_store.ps1"),
                "-DataRoot",
                str(temporary / "not-initialized"),
            )

    def test_contract_entry_point_smoke(self) -> None:
        self.run_powershell(
            "-File", str(ROOT / "scripts" / "validate_contract.ps1")
        )

    def test_release_compatibility_validator_runs_all_checks(self) -> None:
        result = subprocess.run(
            [
                sys.executable,
                "-B",
                str(COMPATIBILITY_VALIDATOR),
                "--skill-root",
                str(ROOT),
            ],
            cwd=ROOT,
            text=True,
            encoding="utf-8",
            errors="replace",
            capture_output=True,
            timeout=120,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("PowerShell compatibility validation passed", result.stdout)


if __name__ == "__main__":
    unittest.main()
