import unittest
import json
from factory import connect, ready

class PlannerTests(unittest.TestCase):
    def test_dependencies_and_approval(self):
        with connect(":memory:") as db:
            for row in [("A","first","[]","[]","approved"),("B","second",'["A"]',"[]","approved"),("C","third","[]","[]","proposed")]:
                db.execute("INSERT INTO tasks VALUES (?,?,?,?,?)",row)
            self.assertEqual([t["id"] for t in ready(db)],["A"])
            db.execute("UPDATE tasks SET status='done' WHERE id='A'")
            self.assertEqual([t["id"] for t in ready(db)],["B"])

if __name__ == "__main__":
    unittest.main()
