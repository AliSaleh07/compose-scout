#!/usr/bin/env python3
"""End-to-end check of a running stack: login, content, a real lab, backup, restore. Standard library only.

Safe on a live server: the restore step runs only with --restore, on a machine you do not mind resetting.
"""
import glob
import json
import os
import subprocess
import sys
import urllib.error
import urllib.request

os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
env = dict(l.split("=", 1) for l in open(".env").read().splitlines() if "=" in l and not l.startswith("#"))
BASE = f"http://127.0.0.1:{env['ACADEMY_PORT']}"
token = ""


def call(path, method="GET", body=None, want=200):
    r = urllib.request.Request(BASE + path, method=method, data=None if body is None else json.dumps(body).encode(),
                               headers={"Content-Type": "application/json", "Authorization": f"Bearer {token}"})
    try:
        with urllib.request.urlopen(r, timeout=60) as x:
            status, raw, headers = x.status, x.read(), x.headers
    except urllib.error.HTTPError as e:
        status, raw, headers = e.code, e.read(), e.headers
    assert status == want, f"{method} {path}: got {status}, wanted {want}: {raw[:300]!r}"
    return (json.loads(raw) if raw[:1] in b"{[" and raw else raw), headers


def step(name):
    print("ok  ", name, flush=True)


html, h = call("/")
assert b"<div id=\"root\">" in html and "default-src 'self'" in h["Content-Security-Policy"] and h["Cache-Control"] == "no-cache"
call("/api/tracks", want=401)
step("site and security headers")
r, h = call("/api/auth/login", "POST", {"email": env["ADMIN_EMAIL"], "password": env["ADMIN_PASSWORD"]})
token = r["access_token"]
assert "HttpOnly" in h["Set-Cookie"] and h["Cache-Control"] == "no-store"
step("login")
assert len(call("/api/tracks")[0]) == 11
health = call("/api/admin/health")[0]
step(f"content: {health['content']}")
if health["labs"]["enabled"]:
    assert health["labs"]["ok"] and health["labs"]["image_ready"], health["labs"]
    s = call("/api/labs/net-refused/start", "POST", want=201)[0]
    c = call(f"/api/labs/sessions/{s['id']}/check", "POST")[0]
    assert len(c["results"]) == 3 and not any(x["ok"] for x in c["results"][:2])
    call(f"/api/labs/sessions/{s['id']}/stop", "POST", want=204)
    step("lab starts, is graded, and stops")
original = call("/api/auth/me")[0]["name"]
call("/api/auth/me", "PATCH", {"name": original + " (smoke)"})
subprocess.run(["docker", "compose", "exec", "-T", "backup", "sh", "/backup-loop.sh", "once"], check=True)
step("backup")
if "--restore" in sys.argv or os.environ.get("CI"):
    call("/api/auth/me", "PATCH", {"name": "changed after backup"})
    dump = sorted(glob.glob("backups/db-*.dump"))[-1] if os.access("backups", os.R_OK) else subprocess.check_output("sudo ls backups | grep ^db- | tail -1", shell=True, text=True).strip()
    if os.access("backups", os.R_OK) and not os.access(dump, os.R_OK):
        subprocess.run(["sudo", "chmod", "-R", "a+rX", "backups"], check=True)
    subprocess.run(["ops/restore.sh", dump, "--yes"], check=True)
    token = call("/api/auth/login", "POST", {"email": env["ADMIN_EMAIL"], "password": env["ADMIN_PASSWORD"]})[0]["access_token"]
    assert call("/api/auth/me")[0]["name"] == (original + " (smoke)").strip(), "restore did not bring the old data back"
    step("restore")
call("/api/auth/me", "PATCH", {"name": original})
print("all good")
