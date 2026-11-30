#!/bin/sh
set -eu
umask 077
export HOME=/worker-state
export CODEX_HOME=/worker-state/.codex
export GH_CONFIG_DIR=/worker-state/.config/gh
mkdir -p "$CODEX_HOME" "$GH_CONFIG_DIR"
chown -R coder:coder /worker-state
chmod 700 /worker-state
exec setpriv --reuid=10002 --regid=10002 --init-groups --no-new-privs "$@"
