import subprocess
import unittest
from unittest.mock import patch

from worker import implement


class WorkerReviewTests(unittest.TestCase):
    def test_missing_independent_provider_blocks_before_publish(self):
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
            with self.assertRaisesRegex(RuntimeError, "second authorized provider"):
                implement(task, "https://github.com/example/product.git", [["python", "-m", "unittest"]], ["codex", "claude"])
        self.assertEqual(agent.call_count, 2)  # Implementation and quality gate only.
        self.assertFalse(any(call.args[0][:2] in (["git", "push"], ["git", "commit"], ["gh", "pr"]) for call in commands.call_args_list))
