# Server access & deployment — Dashboard-Bots on EC2

Everything needed to reach, redeploy or debug the live instance, from any machine/session (not just this one).

## AWS account
- **Account: `208214699015`** (console sign-in: https://208214699015.signin.aws.amazon.com/console) — this is a
  company account, separate from any personal/other AWS account. Never provision this app's infra in any other
  account.
- Region: **`ap-south-1`** (Mumbai).
- No AWS CLI profile is set up for this account in these sessions — everything so far was done via the AWS
  Console (by the repo owner, who doesn't have IAM-user-creation rights there) plus SSH/git/Docker, which need
  no AWS API access at all.

## The instance
- EC2, Amazon Linux 2023, `t3.small`, key pair name **`ai-dashboard`**.
- **Elastic IP: `13.204.211.30`** (fixed — won't change on stop/start/reboot).
- SSH user: **`ec2-user`**.
- Security group `sg-0ca8802c54febc73c`: inbound `80`/`443` open to everyone (the public app), `22` (SSH)
  restricted to a specific IP ("My IP" at setup time) — if SSH ever times out from a new machine/network, that's
  almost certainly why; the security group's SSH rule needs that machine's current public IP added
  (EC2 → Security Groups → `sg-0ca8802c54febc73c` → Edit inbound rules).

### SSH in
```bash
ssh -i /path/to/ai-dashboard.pem ec2-user@13.204.211.30
```
The private key (`ai-dashboard.pem`) is **not** stored in this repo or on the server — it only ever lived on the
machine(s) that downloaded it at instance-launch time. To give a new machine/session access: copy that `.pem`
file to it out-of-band (never commit it, never paste its contents anywhere), `chmod 400` it, and use the command
above. If the key is lost, a new key pair has to be associated with the instance (via AWS Systems Manager /
stopping the instance to swap the key) — there's no way to recover a lost `.pem`.

## What's running on the instance
- Repo cloned at `~/Dashboard-Bots` (this repo, branch tracks whichever branch was last deployed).
- GitHub access for `git pull`: a **read-only deploy key** (`~/.ssh/dashboard_bots_deploy_key` on the instance,
  registered on GitHub as a Deploy Key on this repo, no write access).
- App secrets: `~/dashboard.env` (one directory above the repo clone — this is what `docker-compose.yml`'s
  `env_file` points at). Contains `ANTHROPIC_API_KEY`, `JWT_SECRET`, `SUPERADMIN_*`, `BUCKY_*`, etc. — same keys
  as this repo's own `.env.example`. **Never commit this file or print its contents.**
- Compose variable file: `~/Dashboard-Bots/.env` (a *different* file from `dashboard.env` above — this one is
  read automatically by `docker compose` itself, from the same directory as `docker-compose.yml`, for variable
  substitution like `${DASHBOARD_DOMAIN}`). Currently sets:
  ```
  DASHBOARD_DOMAIN=aidashboard.bucketlistt.com
  ```
- Two containers: `dashboard` (this app, built from the repo's own `Dockerfile`) and `caddy` (reverse proxy +
  automatic HTTPS via Let's Encrypt, config at `deploy/Caddyfile`).
- Docker, Docker Compose (v2/v5 plugin) and `docker buildx` (needs ≥0.17.0 — the version Amazon Linux 2023's
  `dnf` package ships is too old; it was manually upgraded) are installed system-wide.

## Live URL
**https://aidashboard.bucketlistt.com/** — DNS: an `A` record in the `bucketlistt.com` Route 53 hosted zone
pointing at `13.204.211.30`. Caddy obtains its TLS certificate automatically (lazily, on first real request to
the domain) — no manual cert management needed, as long as DNS keeps pointing here.

## CI/CD (already set up — see `.github/workflows/deploy.yml`)
- Push to `main` or `dev` → GitHub Actions runs the `Deploy to EC2` workflow.
- It runs on a **self-hosted runner installed on the instance itself** (not GitHub's cloud runners) — this
  avoids ever needing to open inbound SSH to GitHub's unpredictable runner IPs. The runner reaches *out* to
  GitHub; nothing reaches *in*.
- Runner service (systemd, auto-starts on boot):
  ```bash
  sudo systemctl status actions.runner.darsh-del-Dashboard-Bots.ec2-dashboard-bots
  ```
- The workflow itself just does `git fetch`/`checkout`/`reset --hard` to the pushed branch, then
  `docker compose up -d --build`, then checks `/health`.
- No GitHub Actions secrets are needed for this (the SSH-based version was replaced with the self-hosted
  runner specifically to avoid needing any).

## Manual redeploy (if you ever need to bypass CI/CD)
```bash
ssh -i /path/to/ai-dashboard.pem ec2-user@13.204.211.30
cd ~/Dashboard-Bots
git pull
docker compose up -d --build
curl -fs http://127.0.0.1:8000/health
```

## Debugging
```bash
# container status
docker compose -f ~/Dashboard-Bots/docker-compose.yml ps
# app logs
docker logs --tail 50 dashboard
# proxy/TLS logs
docker logs --tail 50 caddy
# confirm the app answers locally on the box
curl -s http://127.0.0.1:8000/health
```

## Admin accounts
Logins for `https://aidashboard.bucketlistt.com/` are managed in Settings → People once logged in as a super
admin (`SUPERADMIN_EMAIL`/`SUPERADMIN_USERNAME` + `SUPERADMIN_PASSWORD` from `~/dashboard.env`, set once at
first boot). See this repo's own `CLAUDE.md` "Roles (RBAC)" section for what `admin` vs. super admin can do.
