#!/bin/sh
# Export / import a full lakehouse snapshot (Bronze data + catalog + Airflow state) so another
# machine gets the loaded lakehouse without re-downloading the sources (ADR 0010).
#
# The archive holds the Docker volumes pg-data, seaweedfs-data, kafka-data and the .env of the
# source machine (passwords, S3 keys and the Kafka cluster id are baked into those volumes).
# It therefore contains secrets: share it only inside the team.
#
# Run through Compose (profile "snapshot", see infra/compose/snapshot.yml):
#   export:  docker compose stop && docker compose --profile snapshot run --rm snapshot-export
#   import:  docker compose --profile snapshot run --rm snapshot-import <file.tar>
set -eu

VOLUMES="pg-data seaweedfs-data kafka-data"
SRC=/volumes          # the named volumes, mounted as /volumes/<name>
BACKUPS=/backups      # ./backups in the repo (git-ignored)
ENV_FILE=/repo/.env   # the repo's .env (read-only)

die() { echo "ERROR: $*" >&2; exit 1; }

export_snapshot() {
  # A running PostgreSQL keeps postmaster.pid; copying live files gives a corrupt snapshot.
  [ ! -e "$SRC/pg-data/postmaster.pid" ] || die "stack is running - run 'docker compose stop' first"
  for v in $VOLUMES; do [ -n "$(ls -A "$SRC/$v")" ] || die "volume $v is empty - nothing to export"; done
  name="datafabric-snapshot-$(date -u +%Y%m%dT%H%M%SZ).tar"
  work=$(mktemp -d)
  cp "$ENV_FILE" "$work/.env"
  {
    echo "created_utc=$(date -u +%Y-%m-%dT%H:%M:%SZ)"
    echo "volumes=$VOLUMES"
    grep -E '^(COMPOSE_PROJECT_NAME|[A-Z_]+_VERSION)=' "$ENV_FILE"
    for v in $VOLUMES; do echo "size_$v=$(du -sk "$SRC/$v" | cut -f1)KB"; done
  } > "$work/SNAPSHOT_INFO"
  echo "writing $BACKUPS/$name ..."
  tar -cf "$BACKUPS/$name.part" --numeric-owner -C "$work" .env SNAPSHOT_INFO -C "$SRC" $VOLUMES
  mv "$BACKUPS/$name.part" "$BACKUPS/$name"
  (cd "$BACKUPS" && sha256sum "$name" > "$name.sha256")
  rm -rf "$work"
  ls -l "$BACKUPS/$name"
  echo "done: $name (+ .sha256). Restart the stack: docker compose up -d"
}

import_snapshot() {
  file="${1:-}"
  [ -n "$file" ] || die "usage: snapshot-import <file.tar in ./backups>"
  path="$BACKUPS/$(basename "$file")"
  [ -f "$path" ] || die "$path not found (put the snapshot in ./backups)"
  if [ -f "$path.sha256" ]; then
    echo "verifying checksum ..."
    (cd "$BACKUPS" && sha256sum -c "$(basename "$path").sha256") || die "checksum mismatch"
  fi
  # Never overwrite existing data: the target volumes must be empty (fresh machine).
  for v in $VOLUMES; do
    [ -z "$(ls -A "$SRC/$v")" ] || die "volume $v is not empty - import only into a fresh stack"
  done
  # The volumes only work with the secrets they were created with. Ports, versions and the
  # project name may differ; only values baked into the volumes must match.
  secrets() {  # tr: a .env edited on Windows may have CRLF line endings
    tr -d '\r' \
      | grep -E '^(POSTGRES_PASSWORD|[A-Z_]+_DB_PASSWORD|S3_[A-Z_]+_(ACCESS|SECRET)_KEY|POLARIS_(REALM|ROOT_CLIENT_ID|ROOT_CLIENT_SECRET|CATALOG)|AIRFLOW_(FERNET_KEY|SECRET_KEY|JWT_SECRET)|KAFKA_CLUSTER_ID)=' \
      | sort | sha256sum
  }
  [ "$(tar -xOf "$path" .env | secrets)" = "$(secrets < "$ENV_FILE")" ] \
    || die ".env secrets differ from the snapshot's - extract its .env first (docs/runbook/local-setup.md 3A.2)"
  echo "restoring $VOLUMES ..."
  tar -xf "$path" --numeric-owner --same-owner -C "$SRC" $VOLUMES
  tar -xOf "$path" SNAPSHOT_INFO
  echo "done. Start the stack: docker compose up -d"
}

case "${1:-}" in
  export) export_snapshot ;;
  import) shift; import_snapshot "$@" ;;
  *) die "usage: snapshot.sh export | import <file.tar>" ;;
esac
