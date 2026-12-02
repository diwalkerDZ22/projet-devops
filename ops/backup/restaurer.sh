#!/bin/sh
# Restaure une sauvegarde dans la base Docker Compose. ÉCRASE les données actuelles.
#   ./ops/backup/restaurer.sh backups/dari-20270115T020000Z.dump
set -eu
[ $# -eq 1 ] || { echo "usage : $0 <fichier .dump>" >&2; exit 2; }
[ -f "$1" ] || { echo "fichier introuvable : $1" >&2; exit 2; }
cd "$(dirname "$0")/../.."
docker compose stop backend
docker compose exec -T db sh -c 'pg_restore --clean --if-exists --no-owner -U "$POSTGRES_USER" -d "$POSTGRES_DB"' < "$1"
docker compose start backend
echo "Base restaurée depuis $1"
