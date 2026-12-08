#!/usr/bin/env bash
# Primeira instalação da Agenda das Lojas (GLEAC) no PythonAnywhere (console Bash).
#   bash <pasta do projeto>/deploy/instalar.sh
set -euo pipefail

APP="$(cd "$(dirname "$0")/.." && pwd)"
VENV="$HOME/.venvs/agenda-gleac"
cd "$APP"

PY=""
for v in python3.13 python3.12 python3.11 python3.10; do
  if command -v "$v" >/dev/null 2>&1; then PY="$v"; break; fi
done
if [ -z "$PY" ]; then echo "Nenhum Python 3.10+ encontrado. Mude o 'system image' da conta (aba Account)."; exit 1; fi
VERSAO="${PY#python}"
echo "==> Usando $PY"

[ -d "$VENV" ] || "$PY" -m venv "$VENV"
# shellcheck disable=SC1091
source "$VENV/bin/activate"
echo "==> Instalando as dependências"
pip install --upgrade pip -q
pip install -r requirements.txt -q

echo "==> Criando o banco (instance/agenda.db) com as 17 Lojas"
flask --app agenda init-db
mkdir -p "$HOME/backups/agenda-gleac"
chmod 700 "$APP/instance" "$HOME/backups"

echo
echo "==> Grande Secretário (a senha inicial é o próprio CIM; ele troca no primeiro acesso)"
read -r -p "CIM do Grande Secretário (Enter para pular): " CIM
if [ -n "$CIM" ]; then
  read -r -p "Nome do Grande Secretário: " NOME
  flask --app agenda criar-admin --cim "$CIM" --nome "$NOME" --perfil GS
fi

USUARIO="$(whoami)"
cat <<FIM

======================================================================
Instalação concluída. Agora, na aba "Web" do PythonAnywhere:

 1. "Add a new web app" -> seu domínio -> "Manual configuration" -> Python $VERSAO
 2. Code:  Source code e Working directory .. $APP
 3. Virtualenv ........... $VENV
 4. Static files:  URL /static/   ->   Directory $APP/agenda/static
 5. Security:  Force HTTPS = Enabled
 6. Clique no "WSGI configuration file", apague tudo e cole:
----------------------------------------------------------------------
FIM
sed "s#CAMINHO_DO_PROJETO#$APP#" "$APP/deploy/pythonanywhere_wsgi.py"
cat <<FIM
----------------------------------------------------------------------
 7. Clique em "Reload".
 8. Aba "Tasks": backup diário às 05:00 UTC (00:00 em Rio Branco):
      bash $APP/deploy/backup.sh
======================================================================
FIM
