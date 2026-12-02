#!/bin/sh
# Sauvegarde ponctuelle de la base Docker Compose vers ./backups (avant une mise à jour, par exemple).
#   ./ops/backup/sauvegarder.sh
set -eu
cd "$(dirname "$0")/../.."
mkdir -p backups
fichier="backups/dari-$(date -u +%Y%m%dT%H%M%SZ).dump"
docker compose exec -T db sh -c 'pg_dump --format=custom --no-owner -U "$POSTGRES_USER" "$POSTGRES_DB"' > "$fichier"
echo "Sauvegarde : $fichier"
