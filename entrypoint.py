"""Prepare the writable state volume, then permanently drop privileges."""
import os
import pwd

state_dir=os.path.dirname(os.environ.get("FACTORY_DB","/data/factory.db"))
if state_dir != "/data":
    raise SystemExit("FACTORY_DB must use the /data volume")
os.makedirs(state_dir, exist_ok=True)
account=pwd.getpwnam("factory")
os.chown(state_dir,account.pw_uid,account.pw_gid)
os.setgroups([])
os.setgid(account.pw_gid)
os.setuid(account.pw_uid)
os.execvp("python",["python","factory.py","serve"])
