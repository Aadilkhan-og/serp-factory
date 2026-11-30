"""SERP Factory control plane. Single worker, durable SQLite queue."""
import argparse
import contextlib
import datetime as dt
import json
import os
import re
import secrets
import sqlite3
import time
from pathlib import Path

def connect(path):
    db = sqlite3.connect(path, timeout=30)
    db.execute("PRAGMA journal_mode=WAL")
    db.execute("CREATE TABLE IF NOT EXISTS tasks (id TEXT PRIMARY KEY, title TEXT NOT NULL, deps TEXT NOT NULL, criteria TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'proposed')")
    db.execute("CREATE TABLE IF NOT EXISTS events (seq INTEGER PRIMARY KEY, task TEXT, action TEXT, at INTEGER)")
    db.execute("CREATE TABLE IF NOT EXISTS leases (task TEXT PRIMARY KEY, token TEXT, expires INTEGER)")
    db.execute("CREATE TABLE IF NOT EXISTS usage (month TEXT PRIMARY KEY, runs INTEGER NOT NULL)")
    db.commit()
    return db

def ready(db):
    rows = db.execute("SELECT id,title,deps,criteria,status FROM tasks ORDER BY id").fetchall()
    done = {r[0] for r in rows if r[4] == "done"}
    return [{"id":r[0],"title":r[1],"criteria":json.loads(r[3])} for r in rows if r[4]=="approved" and set(json.loads(r[2])) <= done]

@contextlib.contextmanager
def transaction(db):
    db.execute("BEGIN IMMEDIATE")
    try:
        yield
        db.commit()
    except BaseException:
        db.rollback()
        raise

def event(db, task, action):
    db.execute("INSERT INTO events(task,action,at) VALUES(?,?,?)",(task,action,int(time.time())))

def seed(db, tasks):
    ids = {t["id"] for t in tasks}
    if len(ids)!=len(tasks):
        raise ValueError("Duplicate task IDs")
    graph = {t["id"]:set(t["deps"]) for t in tasks}
    for t in tasks:
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}",t["id"]) or not t["title"] or not t["criteria"] or not graph[t["id"]] <= ids:
            raise ValueError("Invalid task")
    remaining = dict(graph)
    while remaining:
        roots = {k for k,v in remaining.items() if not v}
        if not roots:
            raise ValueError("Dependency cycle")
        remaining = {k:v-roots for k,v in remaining.items() if k not in roots}
    with transaction(db):
        for t in tasks:
            db.execute("INSERT OR IGNORE INTO tasks(id,title,deps,criteria) VALUES(?,?,?,?)",(t["id"],t["title"],json.dumps(t["deps"]),json.dumps(t["criteria"])))

def transition(db, task, action):
    allowed = {"approve":("proposed","approved"),"retry":("blocked","approved"),"accept":("review","done"),"reject":("review","blocked")}
    old,new = allowed[action]
    with transaction(db):
        if db.execute("UPDATE tasks SET status=? WHERE id=? AND status=?",(new,task,old)).rowcount!=1:
            raise ValueError("Invalid transition")
        event(db,task,action)

def claim(db, limit=40, ttl=7200):
    now=int(time.time())
    month=dt.datetime.now(dt.timezone.utc).strftime("%Y-%m")
    with transaction(db):
        for (task,) in db.execute("SELECT task FROM leases WHERE expires<=?",(now,)).fetchall():
            db.execute("UPDATE tasks SET status='blocked' WHERE id=? AND status='running'",(task,))
            db.execute("DELETE FROM leases WHERE task=?",(task,))
            event(db,task,"lease expired; inspect branch before retry")
        if db.execute("SELECT 1 FROM leases").fetchone():
            return None
        used=db.execute("SELECT runs FROM usage WHERE month=?",(month,)).fetchone()
        if (used and used[0]>=limit) or limit<=0:
            return None
        tasks=ready(db)
        if not tasks:
            return None
        task=tasks[0]
        token=secrets.token_urlsafe(32)
        db.execute("UPDATE tasks SET status='running' WHERE id=?",(task["id"],))
        db.execute("INSERT INTO leases VALUES(?,?,?)",(task["id"],token,now+ttl))
        db.execute("INSERT INTO usage VALUES(?,1) ON CONFLICT(month) DO UPDATE SET runs=runs+1",(month,))
        event(db,task["id"],"claimed")
        return dict(task,token=token)

def finish(db, task, token, passed, evidence):
    with transaction(db):
        if not db.execute("SELECT 1 FROM leases WHERE task=? AND token=? AND expires>?",(task,token,int(time.time()))).fetchone():
            raise ValueError("Invalid or expired lease")
        db.execute("UPDATE tasks SET status=? WHERE id=? AND status='running'",("review" if passed else "blocked",task))
        db.execute("DELETE FROM leases WHERE task=?",(task,))
        event(db,task,("review: " if passed else "blocked: ")+str(evidence)[:2000])

def status(db):
    return [{"id":a,"title":b,"status":c} for a,b,c in db.execute("SELECT id,title,status FROM tasks ORDER BY id")]

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--db",default=os.getenv("FACTORY_DB","factory.db"))
    p.add_argument("command",choices=["seed","ready","status","approve","retry","accept","reject","events","serve"])
    p.add_argument("arg",nargs="?")
    a=p.parse_args()
    if a.command=="serve":
        from server import serve
        serve(a.db)
        return
    with contextlib.closing(connect(a.db)) as db:
        if a.command=="seed":
            seed(db,json.loads(Path(a.arg or "backlog.json").read_text()))
        elif a.command in {"approve","retry","accept","reject"}:
            transition(db,a.arg,a.command)
        elif a.command=="events":
            print(json.dumps(db.execute("SELECT * FROM events ORDER BY seq DESC LIMIT 100").fetchall(),indent=2))
        else:
            print(json.dumps(ready(db) if a.command=="ready" else status(db),indent=2))

if __name__=="__main__":
    main()
