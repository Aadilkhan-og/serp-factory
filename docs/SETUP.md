# SERP Strategists harness setup

The harness repository is `Aadilkhan-og/serp-factory`. Its product target is
`https://github.com/Aadilkhan-og/serp-strategists.git`. Keep these repositories
separate: the worker changes the product, not its own control plane.

## Local control plane on Windows

From the harness directory in PowerShell:

```powershell
$env:FACTORY_TOKEN = python -c "import secrets; print(secrets.token_urlsafe(32))"
$env:FACTORY_DB = Join-Path (Get-Location) 'factory.db'
$env:FACTORY_URL = 'http://127.0.0.1:8080'
$env:HOST = '127.0.0.1'
$env:PORT = '8080'
python -m unittest discover -v
python factory.py seed product-backlog.json
python factory.py serve
```

Open http://127.0.0.1:8080. The token lives in this terminal's environment;
copy it privately into the dashboard password field. Do not paste it into chat,
commit it, or reuse this development token in Railway. Stop with Ctrl+C.
Tasks remain proposed until individually approved. Seeding does not run agents.
The worker requires a dedicated Linux environment, even though the local queue
and dashboard run on Windows.

## Existing Railway services

Verified on 2026-11-30 using Railway service inspection:

| Service | Source | State volume | Role |
| --- | --- | --- | --- |
| serp-factory-control | serp-factory main | /data | Queue and operator dashboard |
| serp-factory-worker | serp-factory main, Dockerfile.worker | /worker-state | Isolated CLI worker |

The dashboard is https://serp-factory-control-production.up.railway.app.
Its public `/health` returned HTTP 200. Both deployments were marked successful.
The worker start command was `/usr/local/bin/worker-entrypoint sleep infinity`:
deployed, but deliberately idle. No task processing is established by a
successful worker deployment. These observations are a dated snapshot.

A read-only Railway SSH readiness probe did not return and was stopped. Provider
login, GitHub login, the worker's configured variable values, and live queue
contents remain unverified. The connector exposed variable names in the service
inventory; that does not prove their values or credential validity.

For the control service, use the root `Dockerfile`, one replica, `/data` volume,
`FACTORY_DB=/data/factory.db`, a private `FACTORY_TOKEN` of at least 32 characters,
and `MONTHLY_RUN_LIMIT=40`. Its image sets `HOST=0.0.0.0`; use `/health` for the
Railway health check. Retain the existing shared token rather than replacing it.

For the worker, use `Dockerfile.worker`, one replica, `/worker-state` volume,
no public domain and no HTTP health check. Configure these variables privately:

```text
FACTORY_URL=https://serp-factory-control-production.up.railway.app
FACTORY_TOKEN=<same private token as control service>
PRODUCT_REPO=https://github.com/Aadilkhan-og/serp-strategists.git
PROVIDERS=codex,claude
HOME=/worker-state
CODEX_HOME=/worker-state/.codex
GH_CONFIG_DIR=/worker-state/.config/gh
```

The worker container's Python comes from Debian; the existing worker image does
not pin Python 3.12. The harness control image and CI use Python 3.12.

Use Railway SSH and execute provider login and Git configuration as `coder`
(UID/GID 10002), with the environment paths above. Root login writes a different
credential store. Use supported interactive CLI login methods; do not copy
desktop credentials into Railway. Check `codex login status`,
`claude auth status`, and `gh auth status` as that same user. Restrict GitHub
access to the product repository and configure Git user.name and user.email.

## Product bootstrap and activation

The product repository contained only README.md when inspected. There are no
product tests or CI yet. The proposed P01 task creates the offline audit core
and tests; P02 and P03 depend on completion and acceptance of earlier tasks.
Do not approve the entire backlog implicitly.

For P01, a quality command must fail when no tests are discovered. The following
standard-library command does so; use it as the initial QUALITY_CHECKS_JSON value:

```json
[["python3","-c","import unittest; suite=unittest.defaultTestLoader.discover('.'); assert suite.countTestCases() > 0, 'No product tests discovered'; result=unittest.TextTestRunner(verbosity=2).run(suite); raise SystemExit(not result.wasSuccessful())"]]
```

Configure trusted product-specific gates as the product grows. Before continuous
execution, add required product CI, branch protection and a staging preview
workflow as described in OPERATIONS.md. With Codex only, review is a separate
read-only Codex session, advisory rather than independent. Founder review and
acceptance of the PR remain mandatory.

The worker's `once` and `run` commands publish branches and open PRs when checks
pass. Do not start either without explicit authorization for that publication.
Keep `sleep infinity` until the login checks, task approval, quality gates and
publication authorization are resolved. A supervised continuous command would
be `/usr/local/bin/worker-entrypoint python3 /app/worker.py run`; enabling it is
a separate operational step after a successful approved single-task smoke run.

No live task approvals, provider coding calls, Git pushes, merges or service
configuration changes were performed during this setup. Local changes must be
reviewed and deployed before they affect the existing Railway services.
