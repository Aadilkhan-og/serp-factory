import tempfile
import unittest
from pathlib import Path
from factory import connect,seed,transition,claim,finish,status
from worker import agent_command,limited

class FactoryTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.path=Path(self.tmp.name)/"state.db"
        self.db=connect(self.path)
        seed(self.db,[{"id":"A","title":"First","deps":[],"criteria":["test"]},{"id":"B","title":"Second","deps":["A"],"criteria":["test"]}])
    def tearDown(self):
        self.db.close()
        self.tmp.cleanup()
    def test_lifecycle(self):
        self.assertIsNone(claim(self.db))
        transition(self.db,"A","approve")
        transition(self.db,"B","approve")
        task=claim(self.db)
        self.assertEqual(task["id"],"A")
        self.assertIsNone(claim(self.db))
        with self.assertRaises(ValueError):
            finish(self.db,"A","wrong",True,"fake")
        finish(self.db,"A",task["token"],True,"PR")
        self.assertIsNone(claim(self.db))
        transition(self.db,"A","accept")
        self.assertEqual(claim(self.db)["id"],"B")
    def test_quota_and_recovery(self):
        transition(self.db,"A","approve")
        task=claim(self.db,1)
        finish(self.db,"A",task["token"],False,"blocked")
        transition(self.db,"A","retry")
        self.assertIsNone(claim(self.db,1))
        self.db.close()
        self.db=connect(self.path)
        self.assertEqual(status(self.db)[0]["status"],"approved")
    def test_invalid_transition(self):
        with self.assertRaises(ValueError):
            transition(self.db,"A","accept")
    def test_provider(self):
        self.assertIn("read-only",agent_command("codex","review",True))
        self.assertTrue(limited("usage limit reached"))
        self.assertFalse(limited("success"))
    def test_cycle(self):
        with self.assertRaises(ValueError):
            seed(self.db,[{"id":"C","title":"cycle","deps":["C"],"criteria":["test"]}])
