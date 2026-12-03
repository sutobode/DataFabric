#!/bin/sh
# Renders the S3 identity file from env vars (secrets stay in .env), then starts SeaweedFS.
set -eu
CONF=/etc/seaweedfs/s3.json
mkdir -p /etc/seaweedfs
rw() { # bucket -> scoped Read/Write/List/Tagging actions
  for b in "$@"; do printf '"Read:%s","Write:%s","List:%s","Tagging:%s",' "$b" "$b" "$b" "$b"; done | sed 's/,$//'
}
ro() { # bucket -> scoped Read/List actions (read-only consumers)
  for b in "$@"; do printf '"Read:%s","List:%s",' "$b" "$b"; done | sed 's/,$//'
}
ident() { # name access secret actions
  printf '{"name":"%s","credentials":[{"accessKey":"%s","secretKey":"%s"}],"actions":[%s]}' "$1" "$2" "$3" "$4"
}
{
  printf '{"identities":['
  ident admin     "$S3_ADMIN_ACCESS_KEY"     "$S3_ADMIN_SECRET_KEY"     '"Admin","Read","Write","List","Tagging"'; printf ','
  ident polaris   "$S3_POLARIS_ACCESS_KEY"   "$S3_POLARIS_SECRET_KEY"   "$(rw warehouse)"; printf ','
  ident spark     "$S3_SPARK_ACCESS_KEY"     "$S3_SPARK_SECRET_KEY"     "$(rw warehouse raw-files staging spark-checkpoints)"; printf ','
  ident trino     "$S3_TRINO_ACCESS_KEY"     "$S3_TRINO_SECRET_KEY"     "$(rw warehouse)"; printf ','
  ident ingestion "$S3_INGESTION_ACCESS_KEY" "$S3_INGESTION_SECRET_KEY" "$(rw raw-files staging)"
  # Streaming (M5): signal-replayer only reads the TPEHG WFDB files.
  if [ -n "${S3_REPLAYER_ACCESS_KEY:-}" ]; then
    printf ','
    ident replayer "$S3_REPLAYER_ACCESS_KEY" "${S3_REPLAYER_SECRET_KEY:?}" "$(ro raw-files)"
  fi
  printf ']}\n'
} > "$CONF"
exec weed server \
  -dir=/data \
  -ip=seaweedfs -ip.bind=0.0.0.0 \
  -master.volumeSizeLimitMB=1024 \
  -volume.max=0 \
  -s3 -s3.port=8333 -s3.config="$CONF"
