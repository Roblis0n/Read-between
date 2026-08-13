from contextlib import redirect_stdout
import importlib.util
import io
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SKILL_ROOT = Path(__file__).resolve().parents[2]
VALIDATOR = SKILL_ROOT / "scripts" / "validate_skill.py"


def load_validator_module():
    spec = importlib.util.spec_from_file_location("read_between_validate_skill", VALIDATOR)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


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


class ValidateSkillBehaviorTests(unittest.TestCase):
    def setUp(self):
        self.validator = load_validator_module()
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.root = Path(self.temp_dir.name)
        self.validator.SKILL_ROOT = self.root
        self.validator.ERRORS = []
        self.validator.WARNINGS = []

    def write(self, relative_path, content):
        path = self.root / relative_path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")

    @staticmethod
    def rel(relative_path):
        return str(Path(relative_path))

    def test_placeholder_scan_ignores_detector_literals_but_reports_real_placeholders(self):
        self.write(
            "scripts/validate_record.ps1",
            "if ($body -match '\\[TODO\\]|\\[FIXME\\]') {\n"
            '    $warnings += "body contains placeholder text ([TODO] or [FIXME])"\n'
            "}\n",
        )
        self.write(
            "scripts/validate_skill.py",
            "PLACEHOLDER_RE = re.compile(r'(?<![A-Za-z0-9_])(TODO|FIXME|TBD)')\n",
        )
        self.write(
            "scripts/single_detector.py",
            "TODO_PATTERN = re.compile(r'(?<![A-Za-z0-9_])TODO(?![A-Za-z0-9_])')\n",
        )
        self.write(
            "scripts/multiline_detector.py",
            "PLACEHOLDER_RE = re.compile(\n"
            "    r'(?<![A-Za-z0-9_])(TODO|FIXME|TBD)'\n"
            ")\n",
        )
        self.write(
            "scripts/human_message.py",
            "PLACEHOLDER_MESSAGE = 'validator 的 TODO/FIXME 项需要处理'\n",
        )
        self.write(
            ".superpowers/sdd/review.md",
            "Review fixture quotes TODO/FIXME/TBD detector cases.\n",
        )
        self.write("references/validator-notes.md", "validator 的 TODO/FIXME 项需要处理。\n")
        self.write("scripts/unfinished.py", "# FIXME: implement the actual branch\n")
        self.write("references/draft.md", "TODO: replace this draft paragraph.\n")

        with redirect_stdout(io.StringIO()):
            self.validator.check_placeholders()

        self.assertCountEqual(
            self.validator.WARNINGS,
            [
                f"Placeholder found: {self.rel('references/draft.md')}: TODO",
                f"Placeholder found: {self.rel('references/validator-notes.md')}: FIXME",
                f"Placeholder found: {self.rel('references/validator-notes.md')}: TODO",
                f"Placeholder found: {self.rel('scripts/human_message.py')}: FIXME",
                f"Placeholder found: {self.rel('scripts/human_message.py')}: TODO",
                f"Placeholder found: {self.rel('scripts/unfinished.py')}: FIXME",
            ],
        )

    def test_fixed_threshold_scan_only_flags_relationship_decision_windows(self):
        self.write("SKILL.md", "---\nname: fixture\n---\n")
        self.write(
            "references/relationship.md",
            "用户可以在接下来 1-2 周内做验证动作。\n"
            "选择最近 5-7 次互动作为观察窗口。\n"
            "总计 2-3 次验证动作后仍模糊就停止升级。\n"
            "## 关系判断\n"
            "以下数字决定是否继续推进：\n"
            "连续 3 次后停止。\n"
            "## 观察窗口\n"
            "用于判断是否停止升级：\n"
            "5-7 次。\n"
            "观察窗口达到 2 次后复核，4 次后停止升级。\n"
            "连续 6 次练习后停止追求。\n",
        )
        self.write(
            "references/allowed.md",
            "如果地点是你选的，至少提前15分钟到达。\n"
            "会议持续 30 分钟。\n"
            "冲突升级时先冷静20分钟再继续。\n"
            "过去两周她主动联系了你 4 次。\n"
            "结束后用 5 分钟复盘。\n"
            "## 关系判断前的稳定动作\n"
            "为验证感受先冷静 20 分钟，暂停结束后再按观察窗口判断。\n",
        )

        with redirect_stdout(io.StringIO()):
            self.validator.check_consistency()

        self.assertCountEqual(
            self.validator.WARNINGS,
            [
                f"Possible fixed relationship threshold: {self.rel('references/relationship.md')}:1: '1-2 周' (week range threshold)",
                f"Possible fixed relationship threshold: {self.rel('references/relationship.md')}:2: '5-7 次' (count threshold)",
                f"Possible fixed relationship threshold: {self.rel('references/relationship.md')}:3: '2-3 次' (count threshold)",
                f"Possible fixed relationship threshold: {self.rel('references/relationship.md')}:6: '3 次' (count threshold)",
                f"Possible fixed relationship threshold: {self.rel('references/relationship.md')}:9: '5-7 次' (count threshold)",
                f"Possible fixed relationship threshold: {self.rel('references/relationship.md')}:10: '2 次' (count threshold)",
                f"Possible fixed relationship threshold: {self.rel('references/relationship.md')}:10: '4 次' (count threshold)",
                f"Possible fixed relationship threshold: {self.rel('references/relationship.md')}:11: '6 次' (count threshold)",
            ],
        )

    def test_fixed_threshold_scan_inherits_distant_current_heading_without_crossing_sections(self):
        self.write("SKILL.md", "---\nname: fixture\n---\n")
        self.write(
            "references/sections.md",
            "## 关系判断\n"
            "先整理事实。\n"
            "再记录未知。\n"
            "最后核对假设。\n"
            "连续 3 次后停止。\n"
            "## 约会活动\n"
            "流程按现场需要调整。\n"
            "5 分钟。\n",
        )

        with redirect_stdout(io.StringIO()):
            self.validator.check_consistency()

        self.assertEqual(
            self.validator.WARNINGS,
            [
                f"Possible fixed relationship threshold: {self.rel('references/sections.md')}:5: '3 次' (count threshold)",
            ],
        )

    def test_fixed_threshold_scan_classifies_each_same_line_match_by_local_purpose(self):
        self.write("SKILL.md", "---\nname: fixture\n---\n")
        self.write(
            "references/mixed-purpose.md",
            "## 关系判断\n"
            "先冷静 20 分钟；如果连续 3 次邀约仍无回应，就停止追求。\n"
            "先练习 20 分钟；如果连续 4 次互动仍无变化，就停止投入。\n",
        )

        with redirect_stdout(io.StringIO()):
            self.validator.check_consistency()

        self.assertCountEqual(
            self.validator.WARNINGS,
            [
                f"Possible fixed relationship threshold: {self.rel('references/mixed-purpose.md')}:2: '3 次' (count threshold)",
                f"Possible fixed relationship threshold: {self.rel('references/mixed-purpose.md')}:3: '4 次' (count threshold)",
            ],
        )


if __name__ == "__main__":
    unittest.main()
