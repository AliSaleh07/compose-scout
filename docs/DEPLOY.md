# Deployment

Needs Docker Engine with Compose v2, about 1.5 GB of RAM and 4 GB of disk. The stack is a separate Compose project named `cyber-academy` with its own networks and volumes. It publishes one port, on loopback only.

## 1. Look before you touch anything

```bash
free -h; df -h /; docker ps --format 'table {{.Names}}\t{{.Ports}}'; ss -ltn; ls /opt
```

Pick a directory and a port that are free.

## 2. Install

```bash
sudo mkdir /opt/cyber-academy && sudo chown "$USER" /opt/cyber-academy
git clone --single-branch -b cyber-academy https://github.com/AliSaleh07/compose-scout /opt/cyber-academy && cd /opt/cyber-academy
ops/setup.sh https://academy.example.com you@example.com 8088   # prints the first password once
docker compose build
docker compose up -d --wait
python3 ops/smoke.py
```

`ops/setup.sh` stops if the port is taken and never overwrites `.env`. After the first login, change the password in Settings and empty `ADMIN_PASSWORD` in `.env`.

## 3. HTTPS

Add a new site to the reverse proxy you already run. Do not edit the existing ones.

nginx:

```nginx
server {
  listen 443 ssl;
  server_name academy.example.com;
  # ssl_certificate ...
  client_max_body_size 21m;
  location / {
    proxy_pass http://127.0.0.1:8088;
    proxy_http_version 1.1;
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-For $remote_addr;
    proxy_set_header X-Forwarded-Proto https;
    proxy_set_header Upgrade $http_upgrade;        # lab terminal
    proxy_set_header Connection "upgrade";
    proxy_read_timeout 2h;
  }
}
```

Run `sudo nginx -t` before `sudo systemctl reload nginx`. Caddy: `academy.example.com { reverse_proxy 127.0.0.1:8088 }`.

`PUBLIC_ORIGIN` in `.env` must be exactly the address in the browser, otherwise the lab terminal refuses to connect.

## 4. Labs (optional, off by default)

**Risk:** the lab runner needs a Docker socket, and whoever controls a rootful Docker socket controls the host. The runner has a narrow API, a secret token and no route from the internet except the ticket-protected terminal. The sandboxes have no network, no root, no capabilities, a read-only filesystem and memory, CPU, process, disk and time limits. They still share the host kernel. Keep registration closed (it is: there is no sign-up) and prefer one of these:

| Option | A container escape reaches |
|---|---|
| Another small server or VM just for the whole academy | a machine with nothing else on it |
| Rootless Docker under a dedicated user | an unprivileged user on the host |
| Rootless plus gVisor (`LAB_RUNTIME=runsc`) | gVisor first, then that user |
| The host's own Docker socket | root on the host |

Rootless setup ([official guide](https://docs.docker.com/engine/security/rootless/)), with a user such as `labs`:

```bash
sudo useradd -m -s /bin/bash labs && sudo loginctl enable-linger labs
sudo -iu labs   # then follow the official guide: dockerd-rootless-setuptool.sh install
```

Then in `.env`, using the uid and gid from `id labs`:

```
LAB_DOCKER_SOCK=/run/user/<uid>/docker.sock
LAB_DOCKER_GID=<gid>
LAB_RUNNER_URL=http://lab-runner:8100
COMPOSE_PROFILES=labs
```

Build the sandbox image **in the daemon the runner talks to**, then start:

```bash
sudo docker -H unix:///run/user/<uid>/docker.sock build -t cyber-academy-sandbox:latest lab-runner/sandbox
docker compose up -d --build --wait && python3 ops/smoke.py
```

To switch labs off: empty `LAB_RUNNER_URL` and `COMPOSE_PROFILES`, then `docker compose up -d --remove-orphans`.

## 5. Backups

The `backup` service writes `backups/db-*.dump` and `backups/assets-*.tar.gz` at start and every 24 hours, verifies each dump is readable, and keeps 14 days. **They are on the same disk.** Copy them elsewhere, for example nightly with `rsync` or `rclone`.

```bash
docker compose exec backup sh /backup-loop.sh once      # now
ops/restore.sh backups/db-20261225-030000.dump          # saves the current state first, then replaces it
```

Restore on a spare machine once in a while: `python3 ops/smoke.py --restore` does the full cycle. Keep a copy of `.env` in your password manager too.

## 6. Update and roll back

```bash
docker compose exec backup sh /backup-loop.sh once
git log -1 --format=%H            # write this down
git pull && docker compose up -d --build --wait && python3 ops/smoke.py
```

Roll back: `git checkout <previous commit> && docker compose up -d --build --wait`. If the update included a database migration, restore the dump as well.

## 7. Troubleshooting

| Symptom | Look at |
|---|---|
| `api` restarts | `docker compose logs api`: a weak or missing secret stops it on purpose |
| Login works, then every page asks to log in again | `COOKIE_SECURE=true` over plain http |
| Terminal says disconnected | `PUBLIC_ORIGIN`, and the `Upgrade` headers in your proxy |
| "Labs are off" | `LAB_RUNNER_URL` and `COMPOSE_PROFILES` in `.env` |
| Lab does not start | Admin → health: `image_ready` false means the sandbox image is missing in that daemon |
| Forgot the password | `docker compose exec api python -m app.cli reset-password you@example.com` |

Remove everything, data included: `docker compose --profile labs down -v`.
