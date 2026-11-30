#!/bin/sh
set -eu
umask 077
chown -R coder:coder /worker-state
chmod 700 /worker-state
exec setpriv --reuid=10002 --regid=10002 --init-groups --no-new-privs "$@"
