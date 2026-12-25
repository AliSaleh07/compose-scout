"""Each claim about the sandbox is checked from the inside, plus the runner's own front door."""
import contextlib
import json
import time
import uuid

import jwt
import pytest
from starlette.websockets import WebSocketDisconnect

from runner import main


def sh(sid, cmd):
    code, out = main.run_script(main.container(sid), cmd, ["bash", "-c"], 15)
    return code, out.decode().strip()


def test_sandbox_restrictions(session):
    sid = session()
    status = dict(l.split(":", 1) for l in sh(sid, "cat /proc/self/status")[1].splitlines() if ":" in l)
    assert int(status["CapEff"], 16) == 0 and int(status["CapBnd"], 16) == 0
    assert status["NoNewPrivs"].strip() == "1" and status["Seccomp"].strip() == "2"
    assert sh(sid, "id -u")[1] == "1000"
    assert sh(sid, "touch /etc/x /usr/bin/x")[0] != 0
    assert sh(sid, "ls /var/run/docker.sock /run/docker.sock")[0] != 0
    assert sh(sid, "ls /sys/class/net | sort | xargs")[1].split() == ["lo"]
    assert sh(sid, "curl -s -m 3 http://1.1.1.1")[0] != 0
    assert sh(sid, "find / -xdev -perm /6000 -type f 2>/dev/null")[1] == ""
    host = main.client.containers.get(f"academy-lab-{sid}").attrs["HostConfig"]
    assert not host["Privileged"] and not host["Binds"] and host["Memory"] == host["MemorySwap"] == 384 * 1024 ** 2


def test_limits_hold(session):
    sid = session()
    forks = """
import os, time
n = 0
try:
    while n < 400:
        if os.fork() == 0:
            time.sleep(4); os._exit(0)
        n += 1
except OSError:
    pass
print(n, flush=True)
"""
    _, out = main.run_script(main.container(sid), forks, ["python3", "-c"], 10)
    assert 20 < int(out) < 128, "pids limit"
    sid2 = session()
    assert sh(sid2, "head -c 100M /dev/zero > ~/big")[0] != 0, "disk quota"
    code, _ = sh(sid2, "python3 -c \"x = bytearray(700 * 1024 * 1024); print(len(x))\"")
    assert code != 0, "memory limit"


def test_front_door(api, session):
    assert api.post("/sessions", json={"id": "0" * 32}, headers={"Authorization": "Bearer nope"}).status_code == 401
    assert api.delete("/sessions/not-an-id").status_code == 422
    assert api.post("/sessions", json={"id": "../../etc"}).status_code == 422
    session(), session()
    assert api.post("/sessions", json={"id": uuid.uuid4().hex}).status_code == 429


def test_expired_labs_are_removed(api, session):
    sid = session()
    main.last_seen[sid] = time.time() - 3600
    main.sweep()
    time.sleep(1)
    assert api.post(f"/sessions/{sid}/check", json={"script": "pass"}).status_code == 404


def ticket(sid, key="k" * 40, exp=30):
    return jwt.encode({"sid": sid, "jti": uuid.uuid4().hex, "aud": "lab-terminal", "exp": time.time() + exp}, key, "HS256")


@contextlib.contextmanager
def open_terminal(api, t, origin="http://academy.test"):
    with api.websocket_connect("/ws/terminal", headers={"origin": origin}) as s:
        s.send_text(json.dumps({"ticket": t}))
        yield s


def test_terminal_runs_commands(api, session):
    with open_terminal(api, ticket(session())) as s:
        s.send_text(json.dumps({"t": "r", "rows": 31, "cols": 97}))
        s.send_text(json.dumps({"t": "i", "d": "echo sum=$((40+2)); stty size\n"}))
        seen = b""
        while b"31 97" not in seen or b"sum=42" not in seen:
            seen += s.receive_bytes()


@pytest.mark.parametrize("make", [lambda s: ticket(s, key="x" * 40), lambda s: ticket(s, exp=-1), lambda s: "junk"])
def test_terminal_refuses_bad_tickets(api, session, make):
    with open_terminal(api, make(session())) as s, pytest.raises(WebSocketDisconnect) as e:
        s.receive_bytes()
    assert e.value.code == 4401


def test_ticket_is_single_use_and_origin_is_checked(api, session):
    t = ticket(session())
    with open_terminal(api, t) as s:
        s.receive_bytes()
    with open_terminal(api, t) as s, pytest.raises(WebSocketDisconnect):
        s.receive_bytes()
    with pytest.raises(WebSocketDisconnect) as e, open_terminal(api, t, origin="https://evil.example"):
        pass
    assert e.value.code == 4403
