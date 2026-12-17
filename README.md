# KasaPG

[**Türkçe kullanım kılavuzu**](docs/tr/README.md) · [Install with an AI agent](docs/agent-install.md) · [Troubleshooting](docs/troubleshooting.md) · [Contributing](CONTRIBUTING.md)

KasaPG recovers one table or schema from a PostgreSQL 16 custom archive, including supported encrypted Databasus backups. Browse a local folder or SFTP source, inspect metadata, choose new destination names and rehearse the selection before approving a transfer.

The web interface is in Turkish. This single-operator pilot uses an isolated PostgreSQL staging service and a separate destination database. **Only use trusted archives.** Restore operations can execute code from the source. Keep the panel private.

## Quick start

From a clean checkout with a running Docker engine, Linux containers and Docker Compose v2 with `--wait` support, run

```sh
docker compose config --quiet
docker compose up -d --build --wait
docker compose exec -T web /opt/venv/bin/python -m kasapg.verify
```

Open [the local panel](http://127.0.0.1:8080/) and set a unique password of at least 16 characters. The first local visitor can enroll. Use a trusted host. Docker builds the UI and installs the server dependencies. The default installation starts with empty volumes and needs no `.env` file.

For an agent-assisted installation, open the cloned repository in your agent and send this prompt.

> Read AGENTS.md and docs/agent-install.md. Install KasaPG locally with Docker Compose, verify it and give me the loopback URL. I will set the password. Do not connect to external databases or real backups.

## Recover a table

1. Choose **Yedek kaynakları → Yedek kaynağı ekle**. Set up a local directory or SFTP source. For a host folder, configure the read-only mount before starting Compose. See [installation and mounts](docs/agent-install.md).
2. Add an existing PostgreSQL 16 database under **Hedef veritabanları**. Prefer a dedicated, limited role and verified TLS. You can associate a default target with each source database.
3. Open **Yedekler**, choose an archive and select the table under **İçerik**. Choose **Geri yüklemeyi planla** and check the target names. Existing objects cannot be overwritten.
4. **Prova başlat** runs a rehearsal in disposable staging databases. Check the destination, row counts and any omissions. **Onayla ve hedefe yükle** writes to the target. Approval expires in 15 minutes and is single use.

For a whole schema, choose a new schema name. For structure only, select **Yalnızca yapı**. An independent table copy requires explicit consent to omit triggers and foreign keys. CHECK constraints are preserved. Review the function signatures and new schemas in the rehearsal plan. A single final approval covers the role and function list. Identical functions are reused. Conflicts stop the transfer. Cross-schema foreign keys are preserved by default and need matching parent tables at the destination. See [PostGIS and dependency limits](docs/troubleshooting.md).

## Operations

`docker compose stop` and `docker compose start` preserve volumes. Secure the encrypted profile store and its key separately. Removing volumes can permanently destroy access. Review the [security policy](SECURITY.md) before connecting a real source. The [Turkish operator guide](docs/tr/README.md) covers SSH, HTTPS subpaths and external key storage.

| Location | Contents |
| --- | --- |
| [kasapg](kasapg/) | FastAPI service, catalog, profiles, staging, restore and installation checks |
| [frontend](frontend/) | React, TypeScript and shadcn UI |
| [tests](tests/) | Unit tests and disposable PostgreSQL/PostGIS integration stack |
| [docs](docs/) | Agent setup, troubleshooting and [Turkish architecture notes](docs/tr/MIMARI.md) |

## License

KasaPG is distributed under the [Apache License 2.0](LICENSE). See [NOTICE](NOTICE) for attribution.
