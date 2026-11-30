import subprocess
import unittest
from unittest.mock import patch

from worker import implement


class WorkerReviewTests(unittest.TestCase):
    def test_codex_only_uses_second_read_only_pass_and_does_not_publish_on_failure(self):
        task = {"id": "P01", "title": "Offline task", "criteria": ["Tests pass"]}

        def checked(args, cwd, timeout=120):
            if args[:3] == ["git", "rev-parse", "HEAD"]:
                return "base-commit"
            if args[:3] == ["git", "diff", "--cached"]:
                return "core.py"
            return ""

        with patch("worker.checked", side_effect=checked) as commands, \
             patch("worker.shutil.which", side_effect=lambda p: "/bin/codex" if p == "codex" else None), \
             patch("worker.run", return_value=subprocess.CompletedProcess([], 0, "ok")) as agent:
            with self.assertRaisesRegex(RuntimeError, "review did not pass"):
                implement(task, "https://github.com/example/product.git", [["python", "-m", "unittest"]], ["codex", "claude"])
        self.assertEqual(agent.call_count, 3)  # Implementation, quality gate, and Codex review.
        self.assertIn("read-only", agent.call_args.args[0])
        self.assertFalse(any(call.args[0][:2] in (["git", "push"], ["git", "commit"], ["gh", "pr"]) for call in commands.call_args_list))
