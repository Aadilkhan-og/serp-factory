"""Run on a trusted Linux host with authorized CLI logins; not on the control plane."""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import time
import urllib.request
import uuid

def request(path, body=None):
    base=os.environ["FACTORY_URL"].rstrip("/")
    if not base.startswith("https://") and not base.startswith("http://127.0.0.1:"):
        raise ValueError("HTTPS required")
    req=urllib.request.Request(base+path,data=None if body is None else json.dumps(body).encode(),headers={"Authorization":"Bearer "+os.environ["FACTORY_TOKEN"],"Content-Type":"application/json"})
    with urllib.request.urlopen(req,timeout=30) as response:
        return json.load(response)

def run(args, cwd, timeout=900, env=None):
    return subprocess.run(args,cwd=cwd,env=env,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=timeout,check=False)

def checked(args,cwd,timeout=120):
    result=run(args,cwd,timeout)
    if result.returncode:
        raise RuntimeError("Command failed: "+args[0]+" "+args[1])
    return result.stdout.strip()

def agent_env():
    # Keep provider CLI login in HOME; do not pass control-plane or GitHub tokens.
    return {k:v for k,v in os.environ.items() if k in {"HOME","PATH","LANG","LC_ALL","USER","TMPDIR","XDG_CONFIG_HOME","CODEX_HOME"}}

def agent_command(provider,prompt,review=False):
    if provider=="codex":
        return ["codex","exec","--sandbox","read-only" if review else "workspace-write",prompt]
    if provider=="claude":
        return ["claude","-p","--permission-mode","plan" if review else "default",prompt]
    raise ValueError("Unsupported provider")

def limited(output):
    return bool(re.search(r"rate.limit|usage.limit|quota.exceeded|too many requests|hit your limit",output,re.I))

def implement(task,repo,checks,providers):
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}",task["id"]):
        raise ValueError("Invalid task ID")
    branch="factory/"+task["id"]+"-"+uuid.uuid4().hex[:8]
    with tempfile.TemporaryDirectory(prefix="serp-factory-") as tmp:
        root=Path(tmp)/"product"
        checked(["git","clone","--no-local",repo,str(root)],tmp)
        checked(["git","checkout","-b",branch],root)
        base=checked(["git","rev-parse","HEAD"],root)
        prompt="Implement only this approved task. Do not access secrets, deploy, push, modify CI or weaken tests. Add tests and document limitations. Task: "+json.dumps({k:task[k] for k in ("id","title","criteria")})
        selected=None
        for provider in providers:
            if not shutil.which(provider):
                continue
            result=run(agent_command(provider,prompt),root,timeout=1200,env=agent_env())
            if result.returncode==0 and not limited(result.stdout):
                selected=provider
                break
            if not limited(result.stdout):
                raise RuntimeError("Coding agent failed; manual inspection required")
            # Discard incomplete tracked/untracked work before switching provider.
            checked(["git","reset","--hard",base],root)
            checked(["git","clean","-fdx"],root)
        if not selected:
            raise RuntimeError("No authorized provider available; retry after quota reset")
        checked(["git","add","-A"],root)
        changed=checked(["git","diff","--cached","--name-only"],root).splitlines()
        if not changed:
            raise RuntimeError("No changes produced")
        if any(p.startswith((".github/","infra/","infrastructure/")) or Path(p).name in {".env","Dockerfile","railway.toml"} or Path(p).name.startswith(".env.") for p in changed):
            raise RuntimeError("Sensitive changes require separate manual workflow")
        for command in checks:
            result=run(command,root,timeout=300,env=agent_env())
            if result.returncode:
                raise RuntimeError("Quality gate failed: "+command[0])
        reviewers=[p for p in providers if p!=selected and shutil.which(p)]
        if not reviewers:
            reviewers=[selected]  # separate session, same provider; not independent model
        review=run(agent_command(reviewers[0],"Read-only review of git diff --cached against task "+prompt+" . Do not edit files. Output final line exactly REVIEW_PASS only if acceptance criteria are met and no blocking issue exists.",True),root,timeout=600,env=agent_env())
        if review.returncode or limited(review.stdout) or not review.stdout.strip().endswith("REVIEW_PASS"):
            raise RuntimeError("Separate-session review did not pass")
        if checked(["git","diff","--name-only"],root):
            raise RuntimeError("Unexpected unstaged changes after evaluation")
        checked(["git","commit","-m","Implement "+task["id"]],root)
        checked(["git","push","origin",branch],root)
        url=checked(["gh","pr","create","--head",branch,"--title",task["id"]+": "+task["title"],"--body","Local configured checks passed; separate-session agent review passed. Founder must inspect CI and acceptance evidence before merging."],root)
        return url

def main():
    p=argparse.ArgumentParser()
    p.add_argument("command",choices=["run","once","status","seed","approve","retry","accept","reject"])
    p.add_argument("arg",nargs="?")
    a=p.parse_args()
    if a.command=="status":
        print(json.dumps(request("/status"),indent=2)); return
    if a.command=="seed":
        print(request("/seed",{"tasks":json.loads(Path(a.arg).read_text())})); return
    if a.command in {"approve","retry","accept","reject"}:
        print(request("/transition",{"id":a.arg,"action":a.command})); return
    repo=os.environ["PRODUCT_REPO"]
    if not re.fullmatch(r"https://github\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+(?:\.git)?",repo):
        raise ValueError("Use a GitHub HTTPS clone URL without credentials")
    checks=json.loads(os.environ["QUALITY_CHECKS_JSON"])
    if not isinstance(checks,list) or not checks or any(not isinstance(c,list) or not c or any(not isinstance(v,str) for v in c) for c in checks):
        raise ValueError("Configure nonempty argv quality checks")
    providers=os.getenv("PROVIDERS","codex,claude").split(",")
    while True:
        task=request("/claim",{})
        if task:
            try:
                evidence=implement(task,repo,checks,providers)
                passed=True
            except (RuntimeError,subprocess.TimeoutExpired,OSError,ValueError) as exc:
                evidence=type(exc).__name__+": "+str(exc) if isinstance(exc,RuntimeError) else type(exc).__name__
                passed=False
            request("/finish",{"id":task["id"],"token":task["token"],"passed":passed,"evidence":evidence})
        if a.command=="once":
            return
        time.sleep(60)

if __name__=="__main__":
    main()
