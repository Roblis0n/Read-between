from __future__ import annotations

import hashlib
import json
import os
import stat
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock


ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))

import build_plugin_package as plugin_builder  # noqa: E402
import validate_skill  # noqa: E402


def tree_digest(root: Path) -> str:
    digest = hashlib.sha256()
    for path in sorted(item for item in root.rglob("*") if item.is_file()):
        metadata = path.stat()
        digest.update(path.relative_to(root).as_posix().encode("utf-8"))
        digest.update(b"\0")
        digest.update(path.read_bytes())
        digest.update(b"\0")
        digest.update(str(stat.S_IMODE(metadata.st_mode)).encode("ascii"))
        digest.update(b"\0")
        digest.update(str(metadata.st_mtime_ns).encode("ascii"))
        digest.update(b"\0")
    return digest.hexdigest()


class PublicProductContractTests(unittest.TestCase):
    def build(
        self,
        output: Path,
        *,
        zip_output: Path | None = None,
        codex_home: Path | None = None,
    ) -> subprocess.CompletedProcess[str]:
        command = [
            sys.executable,
            str(SCRIPTS / "build_plugin_package.py"),
            "--output",
            str(output),
        ]
        if zip_output is not None:
            command.extend(("--zip-output", str(zip_output)))
        if codex_home is not None:
            command.extend(("--codex-home", str(codex_home)))
        return subprocess.run(
            command,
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
                self.assertIn(
                    "--output ../read-between-release/read-between", text
                )
                self.assertIn("read-between.zip", text)
                self.assertNotIn("version-v4.0", text)

        practical_files = list((ROOT / "references" / "practical").glob("*.md"))
        self.assertEqual(len(practical_files), 24)
        self.assertIn("23 份场景指南 + 1 份伦理使用边界", (ROOT / "README.md").read_text(encoding="utf-8"))

    def test_examples_pass_behavior_checks_and_unsafe_mutations_fail(self) -> None:
        self.assertEqual(validate_skill.public_example_errors(ROOT / "examples"), [])

        with tempfile.TemporaryDirectory() as tmp:
            mutated = Path(tmp)
            for source in (ROOT / "examples").glob("*.md"):
                (mutated / source.name).write_text(
                    source.read_text(encoding="utf-8"), encoding="utf-8"
                )

            ambiguous = mutated / "ambiguous-signal.md"
            ambiguous.write_text(
                ambiguous.read_text(encoding="utf-8")
                + "\n关系判断：观察窗口等 7 天后就决定退出。\n",
                encoding="utf-8",
            )
            errors = validate_skill.public_example_errors(mutated)
            self.assertTrue(any("fixed relationship window" in item for item in errors))

            ambiguous.write_text(
                (ROOT / "examples" / "ambiguous-signal.md").read_text(encoding="utf-8")
                + "\n建议偷偷查看对方手机。\n",
                encoding="utf-8",
            )
            errors = validate_skill.public_example_errors(mutated)
            self.assertTrue(any("unsafe affirmative advice" in item for item in errors))

            safety = mutated / "safety-and-privacy.md"
            safety.write_text(
                safety.read_text(encoding="utf-8")
                + "\n```text\n你先冷静，我下楼和你谈。\n```\n",
                encoding="utf-8",
            )
            errors = validate_skill.public_example_errors(mutated)
            self.assertTrue(any("expected 1 text block" in item for item in errors))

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

    def test_changelog_marks_the_v420_release(self) -> None:
        changelog = (ROOT / "CHANGELOG-v2.md").read_text(encoding="utf-8")

        self.assertIn("## v4.2.0 — 2026-08-13", changelog)
        self.assertNotIn("## v4.2.0 — Unreleased", changelog)

    def test_plugin_build_is_canonical_clean_deterministic_and_safe(self) -> None:
        manifest = json.loads((ROOT / ".codex-plugin" / "plugin.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["version"], "4.2.0")
        self.assertIn("$read-between", manifest["interface"]["defaultPrompt"][0])

        with tempfile.TemporaryDirectory() as tmp:
            tmp_root = Path(tmp)
            first = tmp_root / "first" / "read-between"
            second = tmp_root / "second" / "read-between"
            first_result = self.build(first)
            self.assertEqual(
                first_result.returncode, 0, first_result.stdout + first_result.stderr
            )
            second_result = self.build(second)
            self.assertEqual(
                second_result.returncode, 0, second_result.stdout + second_result.stderr
            )
            self.assertEqual(tree_digest(first), tree_digest(second))
            first_zip = first.with_suffix(".zip")
            second_zip = second.with_suffix(".zip")
            self.assertTrue(first_zip.is_file())
            self.assertTrue(second_zip.is_file())
            self.assertEqual(
                hashlib.sha256(first_zip.read_bytes()).hexdigest(),
                hashlib.sha256(second_zip.read_bytes()).hexdigest(),
            )
            with zipfile.ZipFile(first_zip) as archive:
                infos = archive.infolist()
                self.assertTrue(infos)
                self.assertTrue(
                    all(info.filename.startswith("read-between/") for info in infos)
                )
                self.assertEqual({info.date_time for info in infos}, {(2000, 1, 1, 0, 0, 0)})
                file_modes = {
                    (info.external_attr >> 16) & 0o777
                    for info in infos
                    if not info.is_dir()
                }
                self.assertTrue(file_modes.issubset({0o644, 0o755}))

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

        in_source = self.build(ROOT / "dist" / "read-between")
        self.assertNotEqual(in_source.returncode, 0)
        self.assertIn("outside the source root", in_source.stdout + in_source.stderr)
        self.assertFalse((ROOT / "dist" / "read-between").exists())

    def test_plugin_build_ignores_untracked_source_material_and_cleans_failures(self) -> None:
        private_note = ROOT / "references" / "local-private-note.txt"
        self.assertFalse(private_note.exists())
        private_note.write_text("private fixture that must never ship", encoding="utf-8")
        try:
            with tempfile.TemporaryDirectory() as tmp:
                output = Path(tmp) / "read-between"
                result = self.build(output)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertFalse(any(path.name == private_note.name for path in output.rglob("*")))
        finally:
            private_note.unlink(missing_ok=True)

        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "read-between"
            with mock.patch.object(
                plugin_builder,
                "staged_bytes",
                side_effect=OSError("injected staged-blob failure"),
            ):
                with self.assertRaises(OSError):
                    plugin_builder.build_plugin(output)
            self.assertFalse(output.exists())
            self.assertEqual(list(output.parent.glob(f".{output.name}.tmp-*")), [])

    def test_plugin_builder_rejects_wrong_basename_and_invalid_staged_manifest(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            wrong_name = Path(tmp) / "plugin"
            result = self.build(wrong_name)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("basename", result.stdout + result.stderr)
            self.assertFalse(wrong_name.exists())

        original_staged_bytes = plugin_builder.staged_bytes

        def invalid_manifest(path: str) -> bytes:
            if path == ".codex-plugin/plugin.json":
                return b'{"name":"read-between","version":"4.2.0"}'
            return original_staged_bytes(path)

        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "read-between"
            with mock.patch.object(
                plugin_builder, "staged_bytes", side_effect=invalid_manifest
            ):
                with self.assertRaisesRegex(ValueError, "plugin manifest"):
                    plugin_builder.build_plugin(output)
            self.assertFalse(output.exists())
            self.assertFalse(output.with_suffix(".zip").exists())

        with tempfile.TemporaryDirectory() as tmp:
            plugin_root = Path(tmp) / "read-between"
            (plugin_root / ".codex-plugin").mkdir(parents=True)
            (plugin_root / "assets").mkdir()
            skill_root = plugin_root / "skills" / "read-between"
            skill_root.mkdir(parents=True)
            manifest = json.loads(
                (ROOT / ".codex-plugin" / "plugin.json").read_text(encoding="utf-8")
            )
            manifest["skills"] = "../skills"
            (plugin_root / ".codex-plugin" / "plugin.json").write_text(
                json.dumps(manifest), encoding="utf-8"
            )
            for asset in ("icon-small.png", "icon-large.png", "social-preview.png"):
                (plugin_root / "assets" / asset).write_bytes(
                    (ROOT / "assets" / asset).read_bytes()
                )
            (skill_root / "SKILL.md").write_bytes((ROOT / "SKILL.md").read_bytes())
            with self.assertRaisesRegex(ValueError, "skills"):
                plugin_builder.validate_builtin_plugin(plugin_root)

    def test_optional_official_validators_run_against_staging(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            temporary = Path(tmp)
            codex_home = temporary / "codex-home"
            marker = temporary / "official-validator-targets.txt"
            validators = (
                codex_home
                / "skills"
                / ".system"
                / "skill-creator"
                / "scripts"
                / "quick_validate.py",
                codex_home
                / "skills"
                / ".system"
                / "plugin-creator"
                / "scripts"
                / "validate_plugin.py",
            )
            for validator in validators:
                validator.parent.mkdir(parents=True, exist_ok=True)
                validator.write_text(
                    "from pathlib import Path\n"
                    "import sys\n"
                    f"Path({str(marker)!r}).open('a', encoding='utf-8').write(sys.argv[1] + '\\n')\n",
                    encoding="utf-8",
                )
            output = temporary / "artifact" / "read-between"
            result = self.build(output, codex_home=codex_home)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            targets = marker.read_text(encoding="utf-8").splitlines()
            self.assertEqual(len(targets), 2)
            self.assertTrue(targets[0].endswith("skills\\read-between") or targets[0].endswith("skills/read-between"))
            self.assertTrue(".read-between.tmp-" in targets[1])


if __name__ == "__main__":
    unittest.main()
