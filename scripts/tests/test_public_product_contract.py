from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock


ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))

import build_plugin_package as plugin_builder  # noqa: E402


def tree_digest(root: Path) -> str:
    digest = hashlib.sha256()
    for path in sorted(item for item in root.rglob("*") if item.is_file()):
        digest.update(path.relative_to(root).as_posix().encode("utf-8"))
        digest.update(b"\0")
        digest.update(path.read_bytes())
        digest.update(b"\0")
    return digest.hexdigest()


class PublicProductContractTests(unittest.TestCase):
    def build(self, output: Path) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(SCRIPTS / "build_plugin_package.py"), "--output", str(output)],
            cwd=ROOT,
            text=True,
            encoding="utf-8",
            capture_output=True,
            timeout=60,
            check=False,
        )

    def test_readmes_publish_exact_install_invocation_examples_and_release(self) -> None:
        for filename in ("README.md", "README.en.md"):
            text = (ROOT / filename).read_text(encoding="utf-8")
            with self.subTest(filename=filename):
                self.assertIn("git clone https://github.com/Roblis0n/Read-between.git", text)
                self.assertIn("$read-between", text)
                self.assertIn("examples/ambiguous-signal.md", text)
                self.assertIn("github/v/release", text)
                self.assertNotIn("version-v4.0", text)

        practical_files = list((ROOT / "references" / "practical").glob("*.md"))
        self.assertEqual(len(practical_files), 24)
        self.assertIn("23 份场景指南 + 1 份伦理使用边界", (ROOT / "README.md").read_text(encoding="utf-8"))

    def test_examples_are_synthetic_and_cover_core_contracts(self) -> None:
        examples = {
            "ambiguous-signal.md": ("合成案例", "可确认", "合理推测", "关键未知", "停止"),
            "boundary-and-exit.md": ("合成案例", "事实拆解", "用户利益判断", "首选建议", "行动闭合"),
            "safety-and-privacy.md": ("合成案例", "安全", "证据", "隐私", "不建议"),
        }
        for filename, markers in examples.items():
            text = (ROOT / "examples" / filename).read_text(encoding="utf-8")
            with self.subTest(filename=filename):
                for marker in markers:
                    self.assertIn(marker, text)

    def test_full_validator_has_no_errors_or_advisory_noise(self) -> None:
        result = subprocess.run(
            [sys.executable, str(SCRIPTS / "validate_skill.py")],
            cwd=ROOT,
            text=True,
            encoding="utf-8",
            capture_output=True,
            timeout=60,
            check=False,
        )
        output = result.stdout + result.stderr
        self.assertEqual(result.returncode, 0, output)
        self.assertNotIn("[WARN]", output)
        self.assertNotIn("[ERROR]", output)

    def test_plugin_build_is_canonical_clean_deterministic_and_safe(self) -> None:
        manifest = json.loads((ROOT / ".codex-plugin" / "plugin.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["version"], "4.2.0")
        self.assertIn("$read-between", manifest["interface"]["defaultPrompt"][0])

        with tempfile.TemporaryDirectory() as tmp:
            tmp_root = Path(tmp)
            first = tmp_root / "first"
            second = tmp_root / "second"
            self.assertEqual(self.build(first).returncode, 0)
            self.assertEqual(self.build(second).returncode, 0)
            self.assertEqual(tree_digest(first), tree_digest(second))

            packaged_skill = first / "skills" / "read-between"
            staged_skill = subprocess.run(
                ["git", "show", ":SKILL.md"],
                cwd=ROOT,
                capture_output=True,
                check=True,
            ).stdout
            self.assertEqual((packaged_skill / "SKILL.md").read_bytes(), staged_skill)
            self.assertTrue((packaged_skill / "scripts" / "validate_skill.py").is_file())
            self.assertFalse((packaged_skill / "scripts" / "build_plugin_package.py").exists())
            self.assertFalse((packaged_skill / "scripts" / "tests").exists())
            self.assertFalse(any(path.name == "__pycache__" for path in first.rglob("*")))
            self.assertFalse(any(path.suffix == ".pyc" for path in first.rglob("*")))
            self.assertTrue((first / "assets" / "social-preview.png").is_file())
            self.assertTrue((packaged_skill / "examples" / "ambiguous-signal.md").is_file())
            self.assertTrue((packaged_skill / ".github" / "SECURITY.md").is_file())

            validation = subprocess.run(
                [sys.executable, str(packaged_skill / "scripts" / "validate_skill.py")],
                cwd=packaged_skill,
                text=True,
                encoding="utf-8",
                capture_output=True,
                timeout=60,
                check=False,
            )
            self.assertEqual(validation.returncode, 0, validation.stdout + validation.stderr)
            self.assertNotIn("[WARN]", validation.stdout + validation.stderr)

            existing = self.build(first)
            self.assertNotEqual(existing.returncode, 0)
            self.assertIn("new directory", existing.stdout + existing.stderr)

        in_source = self.build(ROOT / "dist" / "unsafe")
        self.assertNotEqual(in_source.returncode, 0)
        self.assertIn("outside the source root", in_source.stdout + in_source.stderr)
        self.assertFalse((ROOT / "dist" / "unsafe").exists())

    def test_plugin_build_ignores_untracked_source_material_and_cleans_failures(self) -> None:
        private_note = ROOT / "references" / "local-private-note.txt"
        self.assertFalse(private_note.exists())
        private_note.write_text("private fixture that must never ship", encoding="utf-8")
        try:
            with tempfile.TemporaryDirectory() as tmp:
                output = Path(tmp) / "plugin"
                result = self.build(output)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertFalse(any(path.name == private_note.name for path in output.rglob("*")))
        finally:
            private_note.unlink(missing_ok=True)

        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "plugin"
            with mock.patch.object(
                plugin_builder,
                "staged_bytes",
                side_effect=OSError("injected staged-blob failure"),
            ):
                with self.assertRaises(OSError):
                    plugin_builder.build_plugin(output)
            self.assertFalse(output.exists())
            self.assertEqual(list(output.parent.glob(f".{output.name}.tmp-*")), [])


if __name__ == "__main__":
    unittest.main()
