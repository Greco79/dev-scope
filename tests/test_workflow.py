import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from intent_harness.workflow import analyze, apply, run


def git(repo: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True)


class WorkflowTest(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.repo = self.root / "project"
        self.repo.mkdir()
        git(self.repo, "init", "-q")
        git(self.repo, "config", "user.name", "Test")
        git(self.repo, "config", "user.email", "test@example.com")
        (self.repo / "README.md").write_text("sample\n")
        git(self.repo, "add", ".")
        git(self.repo, "commit", "-qm", "initial")

    def fake_codex(self, workspace: Path, prompt: str, sandbox: str, output_dir: Path) -> int:
        if sandbox == "workspace-write":
            (workspace / "answer.txt").write_text("fixed")
        (output_dir / "response.md").write_text("已查看需求和代码。")
        return 0

    def test_full_flow(self) -> None:
        with patch("intent_harness.workflow.run_codex", side_effect=self.fake_codex):
            run_dir = analyze(self.repo, "生成正确结果", self.root / "runs")
            result = run(
                run_dir,
                ["结果为 fixed"],
                ['python3 -c "from pathlib import Path; assert Path(\'answer.txt\').read_text() == \'fixed\'"'],
            )
        self.assertEqual(json.loads((run_dir / "result.json").read_text())["status"], "tests_passed")
        self.assertFalse((self.repo / "answer.txt").exists())
        self.assertEqual(result["changed_files"], 1)
        self.assertEqual(json.loads((run_dir / "task.json").read_text())["acceptance_conditions"], ["结果为 fixed"])
        apply(run_dir)
        self.assertEqual((self.repo / "answer.txt").read_text(), "fixed")
        self.assertTrue(json.loads((run_dir / "result.json").read_text())["applied"])

    def test_dirty_repo_is_rejected(self) -> None:
        (self.repo / "local.txt").write_text("unfinished")
        with self.assertRaisesRegex(RuntimeError, "未提交"):
            analyze(self.repo, "生成正确结果", self.root / "runs")

    def test_changed_base_cannot_apply(self) -> None:
        with patch("intent_harness.workflow.run_codex", side_effect=self.fake_codex):
            run_dir = analyze(self.repo, "生成正确结果", self.root / "runs")
            run(run_dir, ["结果为 fixed"], ['python3 -c "from pathlib import Path; assert Path(\'answer.txt\').exists()"'])
        (self.repo / "other.txt").write_text("new")
        git(self.repo, "add", ".")
        git(self.repo, "commit", "-qm", "new commit")
        with self.assertRaisesRegex(RuntimeError, "基础提交已变化"):
            apply(run_dir)


if __name__ == "__main__":
    unittest.main()
