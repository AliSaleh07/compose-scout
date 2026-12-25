"""Lab runner: the only component that talks to Docker.

It accepts no image names, mounts, flags or host commands from callers. A caller supplies a session id
and two scripts, and both run as an unprivileged user inside a locked-down, network-less container.
"""
import asyncio
import contextlib
import hmac
import json
import logging
import re
import threading
import time
from typing import Annotated

import docker
import jwt
from docker.errors import APIError, NotFound
from docker.types import Ulimit
from fastapi import Depends, FastAPI, Header, HTTPException, Path, WebSocket, WebSocketDisconnect
from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings, SettingsConfigDict

logging.basicConfig(level=logging.INFO, format='{"ts":"%(asctime)s","level":"%(levelname)s","logger":"%(name)s","msg":"%(message)s"}')
log = logging.getLogger("lab-runner")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="RUNNER_", extra="ignore")
    token: str = Field(min_length=32)
    ticket_key: str = Field(min_length=32)
    image: str = "cyber-academy-sandbox:latest"
    runtime: str = ""  # e.g. "runsc" when gVisor is installed
    allowed_origins: str = Field(min_length=1)  # comma separated, e.g. https://academy.example.com
    max_sessions: int = 3
    memory: str = "384m"
    cpus: float = 0.75
    pids: int = 128
    idle_minutes: int = 25


cfg = Settings()
client = docker.from_env(timeout=30)
LABEL = "cyber-academy.lab"
HOME = "/home/student"
used_tickets: dict[str, float] = {}
last_seen: dict[str, float] = {}
start_lock = threading.Lock()


def sandbox_options(ttl: int) -> dict:
    """Every restriction in one place. tests/test_isolation.py checks each of them from inside a live container."""
    return dict(
        image=cfg.image, command=["sleep", str(ttl)], detach=True, init=True, auto_remove=True,
        user="1000:1000", working_dir=HOME, hostname="lab", environment={"HOME": HOME, "LANG": "C.UTF-8"},
        network_mode="none", cap_drop=["ALL"], security_opt=["no-new-privileges:true"], privileged=False, read_only=True,
        tmpfs={HOME: "rw,exec,nosuid,nodev,size=64m,uid=1000,gid=1000,mode=0750", "/tmp": "rw,exec,nosuid,nodev,size=32m,mode=1777"},
        mem_limit=cfg.memory, memswap_limit=cfg.memory, nano_cpus=int(cfg.cpus * 1e9), pids_limit=cfg.pids,
        ulimits=[Ulimit(name="nofile", soft=1024, hard=1024), Ulimit(name="core", soft=0, hard=0)],
        log_config={"type": "none"}, **({"runtime": cfg.runtime} if cfg.runtime else {}))


# Wrapped around every check script: @task("id") functions return (ok, message).
PRELUDE = '''
import json, os, re, stat, subprocess, sys
H = "/home/student"
_out = []
def sh(cmd, timeout=6):
    r = subprocess.run(["bash", "-c", cmd], capture_output=True, text=True, timeout=timeout, cwd=H)
    return r.returncode, (r.stdout + r.stderr).strip()
def read(path):
    with open(os.path.join(H, path), encoding="utf-8", errors="replace") as f:
        return f.read()
def task(tid):
    def wrap(fn):
        try:
            ok, msg = fn()
        except FileNotFoundError as e:
            ok, msg = False, "الملف ده مش موجود: " + str(e.filename)
        except Exception as e:
            ok, msg = False, "الفحص وقف عند: " + type(e).__name__ + ": " + str(e)[:200]
        _out.append({"id": tid, "ok": bool(ok), "message": msg})
        return fn
    return wrap
'''
EPILOGUE = '''
print("\\n@@RESULT " + json.dumps(_out))
'''


def auth(authorization: str = Header("")):
    if not hmac.compare_digest(authorization.encode(), f"Bearer {cfg.token}".encode()):
        raise HTTPException(401, "bad token")


Sid = Annotated[str, Path(pattern=r"^[0-9a-f]{32}$")]


def container(sid: str):
    try:
        c = client.containers.get(f"academy-lab-{sid}")
        if c.labels.get(LABEL) != sid or c.status != "running":
            raise HTTPException(404, "no such session")
        return c
    except NotFound:
        raise HTTPException(404, "no such session")


def run_script(c, script: str, interpreter: list[str], seconds: int) -> tuple[int, bytes]:
    """Feed the script over argv, so check scripts never exist as a file the learner can read or edit."""
    r = c.exec_run(["timeout", "-k", "2", str(seconds), *interpreter, script], user="1000:1000", workdir=HOME, demux=False)
    return r.exit_code, (r.output or b"")[-20000:]


def sweep() -> None:
    for c in client.containers.list(filters={"label": LABEL}):
        sid = c.labels[LABEL]
        if time.time() > float(c.labels["expires"]) or time.time() - last_seen.setdefault(sid, time.time()) > cfg.idle_minutes * 60:
            log.info("removing expired lab %s", sid)
            with contextlib.suppress(APIError):
                c.remove(force=True)
            last_seen.pop(sid, None)


@contextlib.asynccontextmanager
async def lifespan(_: FastAPI):
    async def loop():
        while True:
            try:
                await asyncio.to_thread(sweep)
            except Exception:
                log.exception("sweep failed")
            await asyncio.sleep(30)
    task = asyncio.create_task(loop())
    yield
    task.cancel()


app = FastAPI(title="lab-runner", docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)


class Start(BaseModel):
    id: str = Field(pattern=r"^[0-9a-f]{32}$")
    setup: str = Field("", max_length=60000)
    ttl_seconds: int = Field(3600, ge=60, le=4 * 3600)


class Check(BaseModel):
    script: str = Field(max_length=60000)


@app.get("/healthz")
def healthz():
    return {"status": "ok"}


@app.get("/health", dependencies=[Depends(auth)])
def health():
    try:
        client.images.get(cfg.image)
        image = True
    except NotFound:
        image = False
    return {"docker": client.version()["Version"], "image_ready": image, "runtime": cfg.runtime or "runc",
            "sessions": len(client.containers.list(filters={"label": LABEL})), "max_sessions": cfg.max_sessions}


@app.post("/sessions", dependencies=[Depends(auth)], status_code=201)
def start(body: Start):
    with start_lock:
        if len(client.containers.list(filters={"label": LABEL})) >= cfg.max_sessions:
            raise HTTPException(429, "too many labs running")
        c = client.containers.run(name=f"academy-lab-{body.id}", labels={LABEL: body.id, "expires": str(time.time() + body.ttl_seconds)},
                                  **sandbox_options(body.ttl_seconds))
    last_seen[body.id] = time.time()
    if body.setup:
        code, out = run_script(c, body.setup, ["bash", "-c"], 25)
        if code != 0:
            log.error("setup failed for %s: %s", body.id, out[-500:].decode("utf-8", "replace").replace('"', "'").replace("\n", " | "))
            c.remove(force=True)
            raise HTTPException(500, "setup failed")
    return {"id": body.id}


@app.post("/sessions/{sid}/check", dependencies=[Depends(auth)])
def check(sid: Sid, body: Check):
    last_seen[sid] = time.time()
    code, out = run_script(container(sid), PRELUDE + body.script + EPILOGUE, ["python3", "-I", "-c"], 20)
    text = out.decode("utf-8", "replace")
    m = re.search(r"^@@RESULT (.*)$", text, re.M)
    if not m:
        log.error("check for %s gave no result, exit %s: %s", sid, code, text[-400:].replace('"', "'").replace("\n", " | "))
        raise HTTPException(500, "check script failed")
    return {"results": json.loads(m.group(1))}


@app.delete("/sessions/{sid}", dependencies=[Depends(auth)])
def stop(sid: Sid):
    c = container(sid)
    c.remove(force=True)
    last_seen.pop(sid, None)
    for _ in range(50):  # wait for the name to be free: a reset reuses it
        try:
            client.containers.get(c.id)
            time.sleep(0.1)
        except NotFound:
            break
    return {"stopped": True}


def redeem(ticket: str) -> str | None:
    try:
        t = jwt.decode(ticket, cfg.ticket_key, algorithms=["HS256"], audience="lab-terminal", options={"require": ["exp", "jti"]})
    except jwt.PyJWTError:
        return None
    for k in [k for k, exp in used_tickets.items() if exp < time.time()]:
        del used_tickets[k]
    if t["jti"] in used_tickets:
        return None
    used_tickets[t["jti"]] = t["exp"]
    return t["sid"]


@app.websocket("/ws/terminal")
async def terminal(ws: WebSocket):
    if ws.headers.get("origin", "") not in {o.strip() for o in cfg.allowed_origins.split(",")}:
        return await ws.close(4403)
    await ws.accept()
    try:
        # The ticket is the first message, so it never lands in a URL or an access log.
        first = json.loads(await asyncio.wait_for(ws.receive_text(), 10))
        sid = redeem(first.get("ticket", ""))
        if not sid:
            return await ws.close(4401)
        c = await asyncio.to_thread(container, sid)
    except (HTTPException, ValueError, AttributeError, asyncio.TimeoutError):
        return await ws.close(4404)
    except WebSocketDisconnect:
        return

    api = client.api
    ex = await asyncio.to_thread(lambda: api.exec_create(c.id, ["bash", "-l"], stdin=True, tty=True, user="1000:1000", workdir=HOME,
                                                         environment={"TERM": "xterm-256color", "HOME": HOME}))
    stream = await asyncio.to_thread(lambda: api.exec_start(ex["Id"], tty=True, socket=True))
    sock = getattr(stream, "_sock", stream)
    sock.settimeout(None)

    async def output():
        while data := await asyncio.to_thread(sock.recv, 8192):
            last_seen[sid] = time.time()
            await ws.send_bytes(data)
        await ws.close(1000)

    async def keyboard():
        while True:
            msg = json.loads(await ws.receive_text())
            last_seen[sid] = time.time()
            if msg.get("t") == "i":
                await asyncio.to_thread(sock.sendall, str(msg["d"])[:8192].encode())
            elif msg.get("t") == "r":
                rows, cols = max(2, min(int(msg["rows"]), 300)), max(2, min(int(msg["cols"]), 500))
                await asyncio.to_thread(lambda: api.exec_resize(ex["Id"], height=rows, width=cols))

    tasks = [asyncio.create_task(output()), asyncio.create_task(keyboard())]
    try:
        done, _ = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
        for t in done:
            t.exception()
    finally:
        for t in tasks:
            t.cancel()
        # Unblocks the reader thread; without it each closed tab would leak one.
        with contextlib.suppress(OSError):
            import socket as s
            sock.shutdown(s.SHUT_RDWR)
        with contextlib.suppress(OSError):
            stream.close()
