#!/bin/bash
# Superset entrypoint: migrate the metadata DB, ensure the admin user, then serve.
# Idempotent: every step is safe to repeat on each container start.
set -euo pipefail
superset db upgrade
if ! superset fab list-users 2>/dev/null | grep -q "username:admin"; then
  superset fab create-admin --username admin --firstname Admin --lastname M6 \
    --email admin@localhost --password "${SUPERSET_ADMIN_PASSWORD:?}"
fi
superset init
exec /usr/bin/run-server.sh
