# Contributing to KasaPG

Use an isolated clone and synthetic archives. Open a small issue describing expected and actual behavior before proposing a large change. Follow [SECURITY](SECURITY.md) for sensitive reports.

## Local checks

The PostgreSQL parser ships native Linux and macOS wheels. Use Linux containers or WSL for the Python checks on Windows.

Use Python 3.13 in a virtual environment, Node.js 24 and Docker with Compose v2. Run from the repository root.

```sh
python -m pip install -r requirements.txt
python -B -m unittest discover -s tests -v
npm --prefix frontend ci
npm --prefix frontend run build
docker compose config --quiet
python tests/run_integration.py
git diff --check
```

The integration runner creates two disposable PostgreSQL 16/PostGIS databases on a private network, generates its own passwords and removes its own Compose project. Do not pass it live credentials. For browser changes verify the local route and an HTTPS subpath, including small screens, keyboard use and error states.

## Review checklist

- Use English for commit messages, including the body. Use a short imperative subject. Keep operator-facing strings in Turkish.
- Include a failing test for a defect, its fix and the test results. Document new API fields and safety boundaries.
- Keep backup mounts read-only. Scope each operation to one approved package and a named target. Never hide omissions or overwrite existing objects.
- Inspect the staged file list. Git and Docker use separate allowlists. Add new sources deliberately and keep generated files out.
- Submit only code and assets you are entitled to contribute under [Apache-2.0](LICENSE). Preserve required third-party notices.

See the [development guide](docs/tr/GELISTIRME.md) and [technical decisions](docs/tr/KARARLAR.md) for deeper checks.
