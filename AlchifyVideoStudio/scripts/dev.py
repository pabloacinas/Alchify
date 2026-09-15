"""Launch all three local processes without visible helper windows or exposed credentials."""
import json
import os
from pathlib import Path
import secrets
import signal
import subprocess
import sys
import time

root=Path(__file__).resolve().parents[1]
data=root/".studio"
data.mkdir(exist_ok=True)
access=data/"local-access.json"
if not access.exists():
    access.write_text(json.dumps({"username":"studio","password":secrets.token_urlsafe(18),"api_token":secrets.token_urlsafe(32)},indent=2),encoding="utf-8")
credentials=json.loads(access.read_text(encoding="utf-8"))
env=dict(os.environ,STUDIO_API_TOKEN=credentials["api_token"],STUDIO_UI_PASSWORD=credentials["password"],PYTHONUTF8="1")
env.setdefault("STUDIO_RENDER_ENGINE","remotion")
flags=subprocess.CREATE_NO_WINDOW if os.name=="nt" else 0
commands=[("api",[sys.executable,"-m","uvicorn","studio.api:create_app","--factory","--host","127.0.0.1","--port","8015"]),
          ("worker",[sys.executable,"-m","studio.cli","worker"]),
          ("web",["node","node_modules/next/dist/bin/next","dev","web","--hostname","127.0.0.1","--port","3015"])]
children=[]
def interrupt(*_):raise KeyboardInterrupt
signal.signal(signal.SIGTERM,interrupt)
try:
    for name,command in commands:
        log=(data/f"{name}.log").open("ab")
        process=subprocess.Popen(command,cwd=root,env=env,stdout=log,stderr=log,creationflags=flags)
        children.append((process,log))
    print(f"Studio: http://127.0.0.1:3015\nCredenciales locales: {access}\nCtrl+C detiene API, worker y web.",flush=True)
    while all(p.poll() is None for p,_ in children):time.sleep(1)
    if any(p.poll() not in (None,0) for p,_ in children):raise RuntimeError("Un servicio falló; consulta .studio/*.log")
except KeyboardInterrupt:
    pass
finally:
    for process,log in children:
        if process.poll() is None:process.terminate()
    for process,log in children:
        try:process.wait(timeout=10)
        except subprocess.TimeoutExpired:process.kill()
        log.close()
