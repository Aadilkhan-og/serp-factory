# Operating policy

Railway hosts only the control plane. Subscription CLI credentials remain on a dedicated Linux worker that you control. Use a separate OS user or disposable VM, with no production credentials, no unrelated repositories, and a GitHub identity limited to the product repository. Git clone isolation is not an OS sandbox. Claude default permissions may block unattended operations; do not disable safety prompts to force execution.

One task lease at a time; founder approves tasks and accepts merged work. Monthly run limit is a count, not a monetary cap. Set Railway usage alerts/limits separately and track subscription charges. A failed run consumes one quota unit. No production deployment or automatic merge.

Before enabling continuous execution: configure branch protection, mandatory CI, independent security/performance tests and a staging preview pipeline in the product repository. Use a trusted fixed quality-check command list. Do not execute untrusted repositories on the worker. Agent review is advisory and does not prove security.

If a lease expires, inspect GitHub for an existing branch or PR before retrying. If provider quota is reached, fail over only to another legitimately authorized provider or wait. No same-provider account rotation. With Codex only, a second read-only Codex session is advisory, not independent; founder review and acceptance remain mandatory.

Backup the Railway volume regularly. Restore into a stopped single-replica service. Rotate the shared token if compromised. The token grants full control-plane access; keep it private. The dashboard is a minimal operator interface, not multi-user authentication.

## Codex workspace-write sandbox on the worker

Codex uses bubblewrap, which needs unprivileged user namespaces. Run `setpriv --reuid=10002 --regid=10002 --init-groups --no-new-privs sandbox-check` in the worker (throwaway CODEX_HOME and repo; never touches /worker-state). Expect `SANDBOX OK`.
Measured: under a default Docker seccomp profile `unshare --user` and `bwrap` fail with "No permissions to create new namespace" (Codex reports "shell sandbox failed to start"); with namespaces permitted, workspace-write succeeds and writes outside the workspace are blocked. Never fix this by disabling the sandbox. If the check fails on Railway, move the worker to a VM/VPS where it passes.
The entrypoint drops to UID 10002, so PID 1 is nonroot `sleep`; Railway SSH sessions are separate root shells, so test as the coder user, not as root.
