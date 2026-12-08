#!/usr/bin/env bash
# Cópia de segurança do banco (consistente, mesmo com o site no ar), em ~/backups/agenda-gleac.
# Apaga cópias com mais de 60 dias.
set -euo pipefail

APP="$(cd "$(dirname "$0")/.." && pwd)"
DESTINO="$HOME/backups/agenda-gleac"
DIAS="${DIAS:-60}"
mkdir -p "$DESTINO"
chmod 700 "$HOME/backups" "$DESTINO"
CARIMBO="$(date -u +%Y-%m-%d_%H%M)"
BANCO="${DATABASE:-$APP/instance/agenda.db}"

if [ -f "$BANCO" ]; then
  python3 - "$BANCO" "$DESTINO/agenda-$CARIMBO.db" <<'PY'
import sqlite3, sys
origem = sqlite3.connect(sys.argv[1], timeout=30)
copia = sqlite3.connect(sys.argv[2])
with copia:
    origem.backup(copia)      # cópia consistente pela API do SQLite (não usar cp com o site gravando)
copia.close(); origem.close()
PY
  gzip -f "$DESTINO/agenda-$CARIMBO.db"
  echo "Banco: $DESTINO/agenda-$CARIMBO.db.gz"
fi
find "$DESTINO" -type f -mtime +"$DIAS" -delete
