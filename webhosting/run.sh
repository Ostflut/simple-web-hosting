#!/bin/sh
set -eu
umask 077
mkdir -p /data/sites
chown nginx:nginx /data/sites
id nginx
python3 /opt/restore_diagnose.py
cp /data/options.json /tmp/webhosting-options.json
chown nginx:nginx /tmp/webhosting-options.json
exec su-exec nginx python3 -u /opt/sync.py
