#!/bin/sh
# Sauvegarde périodique de la base (service "backup" de docker-compose.yml).
# pg_dump au format custom (compressé, restaurable table par table), rotation après BACKUP_KEEP_DAYS jours.
set -eu
mkdir -p /backups
while true; do
  fichier="/backups/dari-$(date -u +%Y%m%dT%H%M%SZ).dump"
  if pg_dump --format=custom --no-owner --file="$fichier.tmp"; then
    mv "$fichier.tmp" "$fichier"
    echo "$(date -u +%FT%TZ) sauvegarde OK : $fichier ($(du -h "$fichier" | cut -f1))"
  else
    rm -f "$fichier.tmp"
    echo "$(date -u +%FT%TZ) ECHEC de la sauvegarde" >&2
  fi
  find /backups -name 'dari-*.dump' -mtime +"${BACKUP_KEEP_DAYS:-14}" -delete
  sleep "${BACKUP_INTERVAL_SECONDS:-86400}"
done
