"""Reference solutions, used only by the test-suite. Kept out of content/ so the app never serves them."""
SOLUTIONS = {
"linux-deleted-log": r"""
P=$(ls -l /proc/[0-9]*/fd 2>/dev/null | awk '/^\/proc/{d=$1} /app.log \(deleted\)/{split(d,a,"/"); print a[3]; exit}')
F=$(ls -l /proc/$P/fd | awk '/app.log/{print $9}')
echo $P > ~/answer_pid; cp /proc/$P/fd/$F ~/recovered.log; : > /proc/$P/fd/$F
""",
"linux-permissions-triage": r"""
find ~/app -type d -exec chmod 750 {} +; find ~/app -type f -exec chmod 640 {} +
chmod 600 ~/app/config/.env; chmod 750 ~/app/bin/deploy.sh
""",
"net-refused": r"""
echo 127.0.0.2:8008 > ~/listening; cd ~/svc; ./stop.sh; printf 'BIND=127.0.0.1\nPORT=8080\n' > app.conf; ./start.sh
""",
"docker-isolation-evidence": r"""
M=$(cat /sys/fs/cgroup/memory.max 2>/dev/null || cat /sys/fs/cgroup/memory/memory.limit_in_bytes)
g() { awk -v k="$1:" '$1==k{print $2}' /proc/self/status; }
jq -n --arg p "$(readlink /proc/self/ns/pid | tr -dc 0-9)" --arg c "$(g CapEff)" --argjson s "$(g Seccomp)" --argjson n "$(g NoNewPrivs)" --argjson m "$M" --arg i "$(cat /proc/1/comm)" \
 '{pid_ns:$p,cap_eff:$c,seccomp_mode:$s,no_new_privs:$n,memory_limit_bytes:$m,pid1:$i}' > ~/evidence.json
""",
"docker-harden-image": r"""
cd ~/api; printf '.env\n.git\nnode_modules\ndist\n' > .dockerignore
cat > Dockerfile <<'D'
FROM node:22-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN --mount=type=secret,id=npm_token \
    npm ci
COPY . .
RUN npm run build && npm prune --omit=dev
FROM node:22-alpine
WORKDIR /app
COPY --from=build --chown=node:node /app/dist ./dist
COPY --from=build --chown=node:node /app/node_modules ./node_modules
USER node
HEALTHCHECK CMD wget -qO- http://127.0.0.1:8080/health || exit 1
CMD ["node", "dist/server.js"]
D
""",
"cicd-harden-workflow": r"""
cat > ~/repo/.github/workflows/ci.yml <<'Y'
name: ci
on:
  push:
  pull_request:
permissions:
  contents: read
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@0123456789abcdef0123456789abcdef01234567 # v4
      - name: Show title
        env:
          TITLE: ${{ github.event.pull_request.title }}
        run: echo "Checking $TITLE"
      - run: npm ci && npm test
  deploy:
    needs: test
    if: github.event_name == 'push' && github.ref == 'refs/heads/main'
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@0123456789abcdef0123456789abcdef01234567 # v4
      - run: ./deploy.sh
Y
""",
"aws-least-privilege": r"""
cat > ~/policy.json <<'J'
{"Version":"2012-10-17","Statement":[
 {"Sid":"Read","Effect":"Allow","Action":"s3:GetObject","Resource":"arn:aws:s3:::acme-billing/invoices/*"},
 {"Sid":"List","Effect":"Allow","Action":"s3:ListBucket","Resource":"arn:aws:s3:::acme-billing","Condition":{"StringLike":{"s3:prefix":["invoices/*"]}}}]}
J
""",
"cloudsec-cloudtrail": r"""
IP=192.0.2.166
E=$(jq "[.Records[] | select(.sourceIPAddress==\"$IP\")] | sort_by(.eventTime)" ~/trail.json)
jq -n --argjson e "$E" '($e|map(select(.eventName=="CreateAccessKey" and .errorCode==null))[0]) as $p |
 {access_key:$e[0].userIdentity.accessKeyId, source_ip:$e[0].sourceIPAddress, first_event:$e[0].eventName, persistence_event:$p.eventName, new_principal:$p.requestParameters.userName}' > ~/report.json
""",
"terraform-review": r"""
cd ~/infra; printf '*.tfstate\n*.tfstate.*\n.terraform/\n*.tfvars\n' > .gitignore
sed -i 's/"Sup3rS3cret-example"/var.db_password/; s#0.0.0.0/0#203.0.113.0/24#' main.tf
printf 'variable "db_password" {\n  type      = string\n  sensitive = true\n}\n' > variables.tf
printf 'terraform {\n  backend "s3" {\n    bucket       = "acme-tfstate"\n    key          = "billing/terraform.tfstate"\n    region       = "eu-central-1"\n    encrypt      = true\n    use_lockfile = true\n  }\n}\n' > backend.tf
""",
"k8s-broken-deployment": r"""
python3 - <<'P'
import yaml
p="/home/student/k8s/app.yaml"; d=list(yaml.safe_load_all(open(p)))
s=d[0]["spec"]["template"]["spec"]; s["securityContext"]={"runAsNonRoot":True,"seccompProfile":{"type":"RuntimeDefault"}}
c=s["containers"][0]; c["securityContext"]={"allowPrivilegeEscalation":False,"capabilities":{"drop":["ALL"]}}
c["readinessProbe"]={"httpGet":{"path":"/ready","port":8080}}; c["livenessProbe"]={"httpGet":{"path":"/live","port":8080}}
c["resources"]={"requests":{"cpu":"100m","memory":"128Mi"},"limits":{"memory":"256Mi"}}
d[1]["spec"]["selector"]={"app":"billing"}; d[1]["spec"]["ports"][0]["targetPort"]=8080
yaml.safe_dump_all(d,open(p,"w"))
P
""",
"devsecops-leaked-secret": r"""
cd ~/shop; git log -S'AKIA' --format=%H --reverse | head -1 > ~/leak_commit
FILTER_BRANCH_SQUELCH_WARNING=1 git filter-branch --tree-filter "sed -i '/AKIA/d' config.ini 2>/dev/null || true" -- --all >/dev/null 2>&1
printf '#!/bin/sh\ngit diff --cached -U0 | grep -qE "^\\+.*AKIA[0-9A-Z]{16}" && { echo blocked; exit 1; }\nexit 0\n' > .git/hooks/pre-commit; chmod +x .git/hooks/pre-commit
""",
}
