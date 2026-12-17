# Install KasaPG with an AI agent

**Goal** — Run an isolated, local installation from a clone. Verify public health endpoints, static files, session protection and the staging socket. The operator completes enrollment privately. This procedure never restores data.

Türkçe komut örneği

> AGENTS.md ve docs/agent-install.md dosyalarını oku. Docker Compose ile yerel kurulum yap. Servisleri ve erişim sınırlarını doğrula, giriş adresini paylaş. İlk parolayı ben gireceğim. Mevcut kurulum, gerçek veri, anahtar veya uzak sunucu üzerinde değişiklik yapma.

## 1. Inspect before changing anything

Work from the root containing [compose.yaml](../compose.yaml). Read [AGENTS.md](../AGENTS.md) and [SECURITY.md](../SECURITY.md). Use the operator’s Docker context. Never switch to a remote context without authorization.

```sh
git status --short --branch
docker context show
docker version
docker compose version
docker compose ls --all
docker compose config --quiet
docker compose config --services
docker compose ps --all
docker volume ls --filter label=com.docker.compose.project=kasapg
```

Expect Linux containers and Compose v2 supporting `up --wait`. Expect services `stage` and `web`. Confirm that loopback port 8080 is free and that the host has space for images and future temporary data. Check for inherited overrides, Compose files and mount variables without printing their values. If a different deployment, occupied port, unexpected mounts or existing volumes are found, identify their owner and purpose before proceeding. Do not reset anything. For an already healthy installation, verify it and report the result. An upgrade is a separate task.

## 2. Prepare optional mounts

The default empty install needs no credentials, host paths, Node.js, Python installation or external PostgreSQL. Do not create an example target, demo data or a shared password.

For a requested host mount, set only the required shell variables before creating the containers. Reuse the same settings on later Compose runs. Never mount a home directory, filesystem root, Docker socket or a production database data directory.

| Optional variable | Intended use |
| --- | --- |
| `KASAPG_BACKUPS` | Existing absolute host directory of trusted backups, mounted read-only at `/backups` |
| `KASAPG_PRIVATE` | Dedicated read-only secrets directory mounted at `/run/private`. The operator provisions its contents privately. |
| `KASAPG_STAGE_IMAGE` | Compatible PostgreSQL 16 + PostGIS build using the official entrypoint and matching Unix identity |

Application profiles live in the UI. Use a relative source subfolder within the backup mount. For SFTP, verify the host key out of band. Never ask the operator to paste private keys or passwords into chat.

## 3. Start and verify

```sh
docker compose up -d --build --wait --wait-timeout 180
docker compose ps
docker compose port web 8000
docker compose exec -T web /opt/venv/bin/python -m kasapg.verify
```

Expect two healthy containers, only `127.0.0.1:8080` published for web, and no stage TCP port. The verifier expects a working page, CSS, JavaScript, an anonymous session and HTTP 401 for the protected API. It checks PostgreSQL 16 and PostGIS availability through the staging socket. It makes no application writes and never opens a target profile.

Open [the local panel](http://127.0.0.1:8080/) from the same host. For an explicitly authorized remote installation, keep the loopback binding and use a local SSH tunnel. Do not modify a reverse proxy, open firewall ports or publish the setup route as part of this procedure.

## 4. Hand off

Give the operator the access URL, short Git revision, service health, port binding and whether enrollment is pending. Ask them to set a unique password of at least 16 characters directly in the browser. For an existing installation, use the current sign-in screen. Do not replace a verifier or take over a session.

Keep setup, profile creation, rehearsal and writes to a destination as distinct actions. Report anything you could not verify. Never claim a restore passed based on installation checks.

## Recovery and repeat runs

If a build or health check fails, inspect only the affected service and redact diagnostic output. Check the [troubleshooting guide](troubleshooting.md). For a new installation that you started, `docker compose stop` stops services while retaining data. Resume with `docker compose start`. Never run `down -v`, prune unrelated resources or remove existing volumes. Before a requested upgrade, confirm no jobs or plans are pending, preserve deployment settings and secure a rollback image. Restarting web invalidates sessions and plans.
