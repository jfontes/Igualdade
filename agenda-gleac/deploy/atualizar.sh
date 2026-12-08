#!/usr/bin/env bash
# Atualiza com a versão mais recente do GitHub e recarrega o site.
#   bash <pasta do projeto>/deploy/atualizar.sh
set -euo pipefail

APP="$(cd "$(dirname "$0")/.." && pwd)"
VENV="$HOME/.venvs/agenda-gleac"
cd "$APP"
# shellcheck disable=SC1091
source "$VENV/bin/activate"

echo "==> Backup antes de atualizar"
bash "$APP/deploy/backup.sh"

echo "==> Baixando a versão nova"
git pull --ff-only

echo "==> Dependências"
pip install -r requirements.txt -q

echo "==> Banco (tabelas novas; não apaga dados)"
flask --app agenda init-db

# Tocar no arquivo WSGI faz o PythonAnywhere reiniciar o aplicativo.
# Com mais de um site na conta, informe o arquivo:  WSGI=/var/www/xxx_wsgi.py bash deploy/atualizar.sh
WSGI="${WSGI:-$(grep -l "$APP\"" /var/www/*_wsgi.py 2>/dev/null | head -n 1 || true)}"
if [ -n "$WSGI" ] && [ -f "$WSGI" ]; then
  touch "$WSGI"
  echo "==> Site recarregado ($WSGI)"
else
  echo "==> Não achei o arquivo WSGI: clique em 'Reload' na aba Web."
fi
