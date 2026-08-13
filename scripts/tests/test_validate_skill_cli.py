import os
from pathlib import Path
import subprocess
import sys
import unittest


SKILL_ROOT = Path(__file__).resolve().parents[2]
VALIDATOR = SKILL_ROOT / "scripts" / "validate_skill.py"


class ValidateSkillCliTests(unittest.TestCase):
    def test_cli_emits_utf8_when_inherited_encoding_is_cp1252(self):
        env = os.environ.copy()
        env["PYTHONIOENCODING"] = "cp1252"
        env["PYTHONUTF8"] = "0"

        result = subprocess.run(
            [sys.executable, str(VALIDATOR), "--runtime"],
            cwd=SKILL_ROOT,
            env=env,
            capture_output=True,
            check=False,
        )

        stdout = result.stdout.decode("utf-8")
        stderr = result.stderr.decode("utf-8")
        self.assertEqual(result.returncode, 0, stderr)
        self.assertIn("=== Validation Report ===", stdout)


if __name__ == "__main__":
    unittest.main()
