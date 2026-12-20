#!/bin/sh
set -eu
if [ "$POSTGRES_PASSWORD" = GENERATE ]; then
  [ "$ENV" = development ] || { echo "Set a production POSTGRES_PASSWORD" >&2; exit 1; }
  umask 077
  for name in database signing; do
    f="/run/catalog/$name"
    if [ ! -s "$f" ]; then
      head -c 48 /dev/urandom | base64 | tr -d '\n' | tr '/+' '_-' > "$f"
    fi
    chown 10001:10001 "$f"
    chmod 400 "$f"
  done
  export POSTGRES_PASSWORD="$(cat /run/catalog/database)"
fi
umask 022
mkdir -p "$PGDATA"
chown -R postgres:postgres /var/lib/postgresql/18
exec docker-entrypoint.sh postgres
