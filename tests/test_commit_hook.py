"""Tests for .githooks/commit-msg and the .gitmessage template."""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HOOK = ROOT / ".githooks" / "commit-msg"
TEMPLATE = ROOT / ".gitmessage"


def run_hook(message: str) -> subprocess.CompletedProcess:
    """Run the hook on `message` the way git would, and return the result."""
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "COMMIT_EDITMSG"
        path.write_text(message, encoding="utf-8")
        return subprocess.run(
            [sys.executable, str(HOOK), str(path)],
            capture_output=True,
            text=True,
        )


class AcceptsTests(unittest.TestCase):
    def assertAccepts(self, message: str) -> None:
        result = run_hook(message)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_simple_subject(self) -> None:
        self.assertAccepts("feat(cli): add --week period\n")

    def test_chinese_subject(self) -> None:
        self.assertAccepts("docs: 安装说明改为源码安装，PyPI 尚未发布\n")
        self.assertAccepts("ci: 固定测试运行器为 ubuntu-22.04，修复 3.9 无可用构建\n")

    def test_breaking_bang(self) -> None:
        self.assertAccepts("refactor(parsers)!: drop the legacy text reader\n")

    def test_body_and_footers(self) -> None:
        message = (
            "fix(pace): handle the leap day in required-per-day\n"
            "\n"
            "February 29th made the remaining-day count one short, so the\n"
            "per-day figure was inflated.\n"
            "\n"
            "Closes #12\n"
            "Co-authored-by: Someone <someone@example.com>\n"
        )
        self.assertAccepts(message)

    def test_breaking_change_footer(self) -> None:
        message = (
            "refactor(parsers)!: drop the legacy text reader\n"
            "\n"
            "BREAKING CHANGE: `import` no longer accepts .txt logs.\n"
        )
        self.assertAccepts(message)

    def test_git_written_messages_pass(self) -> None:
        self.assertAccepts("Merge branch 'fix/leap-day' into main\n")
        self.assertAccepts('Revert "feat(cli): add --week period"\n')
        self.assertAccepts("fixup! feat(cli): add --week period\n")

    def test_comment_lines_are_ignored(self) -> None:
        message = (
            "feat(cli): add --week period\n"
            "#\n"
            "# Please enter the commit message for your changes.\n"
            "# On branch main\n"
        )
        self.assertAccepts(message)


class RejectsTests(unittest.TestCase):
    def assertRejects(self, message: str, needle: str = "") -> None:
        result = run_hook(message)
        self.assertEqual(result.returncode, 1, f"accepted: {message!r}")
        if needle:
            self.assertIn(needle, result.stderr)

    def test_empty_message(self) -> None:
        self.assertRejects("", "empty")
        self.assertRejects("\n\n# only comments\n", "empty")

    def test_missing_type(self) -> None:
        self.assertRejects("fixed stuff\n", "type(scope): summary")

    def test_unknown_type(self) -> None:
        self.assertRejects("feature(cli): add --week\n", "unknown type")

    def test_missing_space_after_colon(self) -> None:
        self.assertRejects("feat(cli):add --week\n", "type(scope): summary")

    def test_empty_summary(self) -> None:
        self.assertRejects("feat(cli): \n", "summary after the colon is empty")

    def test_trailing_period(self) -> None:
        self.assertRejects("fix: handle the leap day.\n", "trailing period")
        self.assertRejects("fix: 处理闰日。\n", "trailing period")

    def test_scope_must_be_kebab_case(self) -> None:
        self.assertRejects("feat(Cli): add --week\n", "kebab-case")
        self.assertRejects("feat(parse_rs): add --week\n", "kebab-case")

    def test_header_too_long(self) -> None:
        self.assertRejects("feat: " + "a" * 80 + "\n", "characters")

    def test_body_without_blank_line(self) -> None:
        self.assertRejects(
            "feat(cli): add --week period\nalso fixes the leap day\n",
            "blank line",
        )

    def test_lowercase_breaking_change(self) -> None:
        message = (
            "refactor(parsers)!: drop the reader\n"
            "\n"
            "breaking change: `import` no longer accepts .txt\n"
        )
        self.assertRejects(message, "capitals")

    def test_prints_the_spec_pointer(self) -> None:
        self.assertRejects("nope\n", "docs/commit-convention.md")


class FilesTests(unittest.TestCase):
    def test_hook_is_executable(self) -> None:
        if os.name == "nt":
            self.skipTest("no executable bit on Windows")
        self.assertTrue(os.access(HOOK, os.X_OK), "chmod +x .githooks/commit-msg")

    def test_hook_has_shebang(self) -> None:
        self.assertTrue(HOOK.read_text(encoding="utf-8").startswith("#!/usr/bin/env python3"))

    def test_template_is_entirely_comments(self) -> None:
        """Every template line is a comment, so it never leaks into a message."""
        for line in TEMPLATE.read_text(encoding="utf-8").splitlines():
            self.assertTrue(
                line == "" or line.startswith("#"),
                f"not a comment: {line!r}",
            )

    def test_template_names_the_spec(self) -> None:
        self.assertIn("docs/commit-convention.md", TEMPLATE.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
