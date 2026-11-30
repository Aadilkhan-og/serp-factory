# SERP Factory v1.0 candidate

A small continuous development control plane and separate subscription-authenticated coding worker. Python 3.12, standard library only.

## Railway
Make this repository private if desired. Create a Railway service from this repository, attach a persistent volume at /data writable by the container factory user, and use one replica. Set FACTORY_DB=/data/factory.db, FACTORY_TOKEN to a random secret of at least 32 characters, MONTHLY_RUN_LIMIT=40. Generate a Railway HTTPS domain. Health endpoint: /health. Never commit the token. If volume permissions prevent startup, correct ownership before proceeding. The service does not execute coding agents.

## Dedicated Linux worker
Install Python 3.12, Git, GitHub CLI, Codex CLI and Claude Code using official instructions. Authenticate interactively using supported subscription login methods. Authenticate gh with access limited to the separate product repo and configure Git credentials using gh auth setup-git. Configure Git user.name and user.email. Do not copy session tokens into Railway or the repo.

Set these environment variables privately:
- FACTORY_URL: Railway HTTPS domain
- FACTORY_TOKEN: same secret as Railway
- PRODUCT_REPO: HTTPS clone URL of an initialized separate product repo
- QUALITY_CHECKS_JSON: trusted JSON array of argv arrays, e.g. [["python","-m","unittest","discover","-v"]]. Configure actual product-specific tests; empty test discovery is not sufficient.
- PROVIDERS: codex,claude

Run:
```sh
python -m unittest discover -v
python worker.py seed product-backlog.json
python worker.py approve P01
python worker.py approve P02
python worker.py approve P03
python worker.py once
python worker.py status
```
Review PR and CI, merge manually, then run python worker.py accept P01. Start python worker.py run under a supervised service on the dedicated worker after a successful smoke test. The worker polls every 60 seconds. A blocked task requires inspection and retry approval. The Railway dashboard supports approval and status.

## Local control plane
Set FACTORY_TOKEN and FACTORY_DB (e.g. factory.db), then python factory.py serve. For a loopback test use FACTORY_URL=http://127.0.0.1:8080.

The server binds to `127.0.0.1` by default. The control-plane Docker image sets
`HOST=0.0.0.0` for Railway routing. See [setup and verified status](docs/SETUP.md)
for local PowerShell commands and the SERP Strategists Railway configuration.

## Scope and limits
This is a candidate, not certified production software. No automatic product planning, staging deployment, monetary metering, account rotation, or automatic merge. The starter backlog is proposed. Provider CLI compatibility and subscription eligibility must be verified on your host. The second provider must be available for independent review; if not, work blocks. Temporary clones are discarded after each attempt; persistent queue state and pushed branches survive. See docs/OPERATIONS.md for mandatory isolation and security steps.
