# Modelo do arquivo WSGI do PythonAnywhere para a Agenda das Lojas (GLEAC).
# Na aba "Web", clique no link do "WSGI configuration file", apague todo o conteúdo e cole este arquivo,
# trocando CAMINHO_DO_PROJETO pela pasta do projeto (o deploy/instalar.sh imprime já preenchido).
import os
import sys

CAMINHO = "CAMINHO_DO_PROJETO"
if CAMINHO not in sys.path:
    sys.path.insert(0, CAMINHO)

# Cookies só por HTTPS (deixe "Force HTTPS" ligado na aba Web).
os.environ["COOKIE_SEGURO"] = "1"

from wsgi import application  # noqa: E402,F401
