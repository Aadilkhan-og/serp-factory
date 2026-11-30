"""Authenticated Railway control plane; no coding credentials stored here."""
import contextlib
import hmac
from pathlib import Path
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from factory import connect, claim, finish, status, transition

def create_server(path):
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
    return ThreadingHTTPServer((os.getenv("HOST","127.0.0.1"),int(os.getenv("PORT","8080"))),Handler)


def serve(path):
    with create_server(path) as server:
        server.serve_forever()

DASHBOARD = Path(__file__).with_name("dashboard.html").read_text(encoding="utf-8")
