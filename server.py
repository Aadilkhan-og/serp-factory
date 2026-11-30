"""Authenticated Railway control plane; no coding credentials stored here."""
import contextlib
import hmac
import html
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from factory import connect, claim, finish, status, transition

def serve(path):
    secret=os.environ["FACTORY_TOKEN"]
    if len(secret)<32:
        raise ValueError("FACTORY_TOKEN must contain at least 32 characters")
    limit=int(os.getenv("MONTHLY_RUN_LIMIT","40"))
    class Handler(BaseHTTPRequestHandler):
        def send(self, code, body, kind="application/json"):
            data=body.encode()
            self.send_response(code)
            self.send_header("Content-Type",kind)
            self.send_header("Content-Length",str(len(data)))
            self.send_header("Cache-Control","no-store")
            self.send_header("X-Content-Type-Options","nosniff")
            self.end_headers()
            self.wfile.write(data)
        def authorized(self):
            return hmac.compare_digest(self.headers.get("Authorization","").encode(),("Bearer "+secret).encode())
        def do_GET(self):
            if self.path=="/health":
                return self.send(200,'{"ok":true}')
            if self.path=="/":
                return self.send(200,DASHBOARD,"text/html; charset=utf-8")
            if not self.authorized():
                return self.send(401,'{"error":"unauthorized"}')
            if self.path!="/status":
                return self.send(404,"{}")
            with contextlib.closing(connect(path)) as db:
                self.send(200,json.dumps({"tasks":status(db),"events":db.execute("SELECT task,action,at FROM events ORDER BY seq DESC LIMIT 30").fetchall()}))
        def do_POST(self):
            if not self.authorized():
                return self.send(401,'{"error":"unauthorized"}')
            try:
                length=int(self.headers.get("Content-Length","0"))
                if not 0<length<=16384:
                    return self.send(400,"{}")
                body=json.loads(self.rfile.read(length))
                with contextlib.closing(connect(path)) as db:
                    if self.path=="/claim":
                        result=claim(db,limit)
                    elif self.path=="/finish":
                        if type(body["passed"]) is not bool:
                            raise ValueError("Expected boolean")
                        finish(db,body["id"],body["token"],body["passed"],body["evidence"])
                        result={"ok":True}
                    elif self.path=="/transition":
                        transition(db,body["id"],body["action"])
                        result={"ok":True}
                    elif self.path=="/seed":
                        from factory import seed
                        seed(db,body["tasks"])
                        result={"ok":True}
                    else:
                        return self.send(404,"{}")
                self.send(200,json.dumps(result))
            except (ValueError,KeyError,TypeError):
                self.send(400,'{"error":"invalid request or transition"}')
    with contextlib.closing(connect(path)):
        pass
    ThreadingHTTPServer(("0.0.0.0",int(os.getenv("PORT","8080"))),Handler).serve_forever()

DASHBOARD="""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>SERP Factory</title><style>body{font:16px system-ui;max-width:850px;margin:48px auto;padding:16px;color:#182230}input,button{padding:10px;margin:4px}pre{white-space:pre-wrap;background:#f0f3f6;padding:16px}</style><h1>SERP Factory</h1><p>Founder control plane</p><input id="token" type="password" placeholder="Access token"><button onclick="load()">Refresh</button><input id="task" placeholder="Task ID"><select id="action"><option>approve</option><option>retry</option><option>accept</option><option>reject</option></select><button onclick="change()">Apply</button><pre id="out">Enter your access token.</pre><script>const el=id=>document.getElementById(id);async function call(path,body){const r=await fetch(path,{method:body?'POST':'GET',headers:{Authorization:'Bearer '+el('token').value,'Content-Type':'application/json'},body:body?JSON.stringify(body):undefined});return await r.json()}async function load(){try{el('out').textContent=JSON.stringify(await call('/status'),null,2)}catch(e){el('out').textContent='Request failed'}}async function change(){try{const r=await call('/transition',{id:el('task').value,action:el('action').value});if(r.error){el('out').textContent=r.error;return}await load()}catch(e){el('out').textContent='Request failed'}}</script></html>"""
