# KasaPG

[**Türkçe kullanım kılavuzu**](docs/tr/README.md) · [Install with an AI agent](docs/agent-install.md) · [Troubleshooting](docs/troubleshooting.md) · [Contributing](CONTRIBUTING.md)

KasaPG copies the rows of any selection of tables from one schema from a PostgreSQL 16 custom archive, including supported encrypted Databasus backups. Browse a local folder or SFTP source, inspect metadata, choose new destination names and rehearse the selection before approving a transfer.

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

## Recover tables

1. Choose **Yedek kaynakları → Yedek kaynağı ekle**. Set up a local directory or SFTP source. For a host folder, configure the read-only mount before starting Compose. See [installation and mounts](docs/agent-install.md).
2. Add an existing PostgreSQL 16 database under **Hedef veritabanları**. Prefer a dedicated, limited role and verified TLS. You can associate a default target with each source database.
3. Open **Yedekler**, choose an archive and check one or more tables in a single schema under **İçerik**. The schema checkbox toggles matching tables with archived data. Search preserves previous selections. Choose **Geri yüklemeyi planla** and check the target names. Existing objects cannot be overwritten.
4. **Prova başlat** runs a rehearsal in disposable staging databases. Check the destination and row counts. **Onayla ve hedefe yükle** writes to the target. Approval expires in 15 minutes and is single use.

Each table starts with its source name. Edit any destination name under **Hedef tablo** or use **Adları sıfırla** to restore the original names. Review the source, destination and row count for each table before approval. All tables share one destination schema, rehearsal, approval and transaction. A conflict stops the entire transfer. Each new table contains only the column names, types and archived rows. Numeric IDs keep their values. Keys, constraints, defaults, identity generation, sequences, indexes, triggers, functions, views and grants are excluded. Tables with missing data entries or generated column values cannot be copied. See [data and PostGIS requirements](docs/troubleshooting.md).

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
