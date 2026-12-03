#!/bin/bash
# Polaris realm bootstrap. Idempotent: admin-tool 1.9.1 skips an already-bootstrapped realm and exits 0.
# Requires the PostgreSQL schema from currentSchema to exist (created by postgres init script).
set -euo pipefail
exec java -jar /deployments/polaris-admin-tool.jar bootstrap \
  --realm="$POLARIS_REALM" \
  --credential="$POLARIS_REALM,$POLARIS_ROOT_CLIENT_ID,$POLARIS_ROOT_CLIENT_SECRET"
