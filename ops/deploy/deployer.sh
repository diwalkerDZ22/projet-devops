#!/bin/sh
# Déploiement d'une version sur le serveur, avec retour arrière automatique.
#
#   ./deployer.sh <version>      # version = SHA du commit, tag des images Docker Hub
#
# 1. sauvegarde la base (si elle est gérée par Docker Compose) ;
# 2. télécharge les images de la version, applique les migrations, redémarre ;
# 3. vérifie /api/health et la version servie ;
# 4. en cas d'échec : redémarre la version précédente et sort en erreur.
# Retour arrière manuel : relancer le script avec une version précédente (fichier .versions).
set -eu
cd "$(dirname "$0")"

NOUVELLE="${1:?usage : $0 <version>}"
PRECEDENTE="$(cat .version-courante 2>/dev/null || true)"
PORT="$(grep -E '^HTTP_PORT=' .env | cut -d= -f2 || true)"
URL="http://127.0.0.1:${PORT:-8080}/api/health"
COMPOSE="docker compose -f docker-compose.yml -f docker-compose.prod.yml"

lancer() {
  VERSION="$1" APP_VERSION="$1" $COMPOSE pull --quiet
  VERSION="$1" APP_VERSION="$1" $COMPOSE up -d --remove-orphans
}

en_bonne_sante() {
  i=0
  while [ $i -lt 30 ]; do
    if curl -fsS "$URL" 2>/dev/null | grep -q "\"version\":\"$1\""; then return 0; fi
    i=$((i + 1)); sleep 4
  done
  return 1
}

if [ -n "$PRECEDENTE" ] && ! grep -qE '^DATABASE_URL=' .env; then
  mkdir -p backups
  $COMPOSE exec -T db sh -c 'pg_dump --format=custom --no-owner -U "$POSTGRES_USER" "$POSTGRES_DB"' \
    > "backups/avant-$NOUVELLE.dump" && echo "Sauvegarde avant déploiement : backups/avant-$NOUVELLE.dump"
fi

echo "Déploiement de $NOUVELLE (version actuelle : ${PRECEDENTE:-aucune})"
lancer "$NOUVELLE"
if en_bonne_sante "$NOUVELLE"; then
  echo "$NOUVELLE" > .version-courante
  echo "$(date -u +%FT%TZ) $NOUVELLE" >> .versions
  docker image prune -f >/dev/null
  echo "Version $NOUVELLE en service."
  exit 0
fi

echo "ÉCHEC : $NOUVELLE ne répond pas correctement." >&2
$COMPOSE logs --tail 80 backend migrate >&2 || true
if [ -n "$PRECEDENTE" ]; then
  echo "Retour arrière vers $PRECEDENTE" >&2
  lancer "$PRECEDENTE"
  en_bonne_sante "$PRECEDENTE" && echo "Version $PRECEDENTE rétablie." >&2
fi
exit 1
