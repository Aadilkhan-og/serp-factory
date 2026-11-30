"""Minimal persistent task planner. No autonomous command execution."""
import argparse
import json
import sqlite3
from pathlib import Path

def connect(path):
    db = sqlite3.connect(path)
    db.execute("CREATE TABLE IF NOT EXISTS tasks (id TEXT PRIMARY KEY, title TEXT NOT NULL, deps TEXT NOT NULL, criteria TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'proposed')")
    return db

def ready(db):
    rows = db.execute("SELECT id,title,deps,criteria,status FROM tasks ORDER BY id").fetchall()
    done = {r[0] for r in rows if r[4] == "done"}
    return [{"id":r[0],"title":r[1],"criteria":json.loads(r[3])} for r in rows if r[4]=="approved" and set(json.loads(r[2])) <= done]

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--db", default="factory.db")
    p.add_argument("command", choices=["seed","ready","status"])
    args = p.parse_args()
    with connect(args.db) as db:
        if args.command == "seed":
            tasks = json.loads(Path(__file__).with_name("backlog.json").read_text())
            for t in tasks:
                db.execute("INSERT OR IGNORE INTO tasks(id,title,deps,criteria) VALUES (?,?,?,?)", (t["id"],t["title"],json.dumps(t["deps"]),json.dumps(t["criteria"])))
        elif args.command == "ready":
            print(json.dumps(ready(db), indent=2))
        else:
            print(json.dumps(db.execute("SELECT id,title,status FROM tasks ORDER BY id").fetchall(), indent=2))

if __name__ == "__main__":
    main()
