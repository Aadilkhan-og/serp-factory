#!/bin/sh
# Safe Codex workspace-write sandbox capability test. Never reads /worker-state
# auth, never bypasses the sandbox. Uses a throwaway CODEX_HOME and git repo.
# Run as the worker user:  setpriv --reuid=10002 --regid=10002 --init-groups --no-new-privs sandbox-check
set -u
T=$(mktemp -d /var/tmp/sbxcheck.XXXXXX) || exit 2
trap 'rm -rf "$T"' EXIT
export HOME="$T/home" CODEX_HOME="$T/home/.codex"
mkdir -p "$CODEX_HOME" "$T/ws"; cd "$T/ws" && git init -q .
echo "uid=$(id -u) pid1=$(tr '\0' ' ' </proc/1/cmdline) kernel=$(uname -r)"
grep -E 'NoNewPrivs|Seccomp:' /proc/self/status | tr '\n' ' '; echo
echo "max_user_namespaces=$(cat /proc/sys/user/max_user_namespaces 2>&1)"
fail=0
step(){ n=$1; shift; if "$@" >"$T/out" 2>&1; then echo "PASS $n"; else echo "FAIL $n: $(head -c 300 "$T/out")"; fail=1; fi; }
step userns        unshare --user --map-root-user true
step bwrap-userns  bwrap --unshare-user --ro-bind / / --dev /dev true
# informational: fails under Docker-in-Docker masked /proc; Codex falls back
bwrap --unshare-all --ro-bind / / --dev /dev --proc /proc true >/dev/null 2>&1 || echo "WARN bwrap --proc unavailable (Codex falls back)"
step codex-write   codex sandbox -c 'sandbox_mode="workspace-write"' -- sh -c 'echo ok > smoke.txt && test -s smoke.txt'
step codex-blocked sh -c 'codex sandbox -c "sandbox_mode=\"workspace-write\"" -- sh -c "echo x > /etc/sbx-escape 2>/dev/null; echo rc=\$?" 2>/dev/null | grep -qx "rc=[1-9].*"'
[ $fail -eq 0 ] && echo "SANDBOX OK" || echo "SANDBOX NOT USABLE"
exit $fail
