"""Agenda das Lojas — Grande Loja Maçônica do Estado do Acre (GLEAC)."""
import os
import secrets
from datetime import timedelta
from pathlib import Path

from flask import Flask, render_template, send_from_directory
from flask_wtf.csrf import CSRFProtect

from . import db, util
from .config import GRANDE_LOJA, PERFIS, TIPOS, TIPOS_CURTOS, VALES

csrf = CSRFProtect()


def _secret_key(instance: Path) -> str:
    """Usa SECRET_KEY do ambiente ou gera uma e guarda em instance/secret_key."""
    if os.environ.get("SECRET_KEY"):
        return os.environ["SECRET_KEY"]
    arquivo = instance / "secret_key"
    if not arquivo.exists():
        arquivo.write_text(secrets.token_hex(32), encoding="utf-8")
    return arquivo.read_text(encoding="utf-8").strip()


def create_app(config: dict | None = None) -> Flask:
    app = Flask(__name__, instance_relative_config=True)
    instance = Path(app.instance_path)
    instance.mkdir(parents=True, exist_ok=True)

    app.config.update(
        SECRET_KEY=_secret_key(instance),
        DATABASE=os.environ.get("DATABASE", str(instance / "agenda.db")),
        PERMANENT_SESSION_LIFETIME=timedelta(days=30),
        REMEMBER_COOKIE_DURATION=timedelta(days=30),
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        # Em produção (HTTPS) defina COOKIE_SEGURO=1 no arquivo WSGI
        SESSION_COOKIE_SECURE=os.environ.get("COOKIE_SEGURO") == "1",
        REMEMBER_COOKIE_SECURE=os.environ.get("COOKIE_SEGURO") == "1",
    )
    if config:
        app.config.update(config)

    db.init_app(app)
    csrf.init_app(app)

    from . import auth, calendario, publico, usuarios
    auth.init_app(app)
    app.register_blueprint(auth.bp)
    app.register_blueprint(publico.bp)
    app.register_blueprint(calendario.bp)
    app.register_blueprint(usuarios.bp)
    app.cli.add_command(usuarios.criar_admin_command)

    app.jinja_env.filters["data"] = util.fmt_data
    app.jinja_env.filters["data_semana"] = util.fmt_data_semana
    app.jinja_env.filters["data_hora"] = util.fmt_data_hora
    app.jinja_env.filters["dia_curto"] = util.dia_curto

    @app.context_processor
    def globais():
        return {"GL": GRANDE_LOJA, "TIPOS": TIPOS, "TIPOS_CURTOS": TIPOS_CURTOS, "VALES": VALES,
                "PERFIS": PERFIS, "MESES": util.MESES}

    # O service worker precisa ser servido na raiz para controlar o site todo (PWA)
    @app.route("/sw.js")
    def service_worker():
        resp = send_from_directory(app.static_folder, "sw.js", mimetype="application/javascript")
        resp.headers["Cache-Control"] = "no-cache"
        return resp

    @app.route("/manifest.webmanifest")
    def manifest():
        return send_from_directory(app.static_folder, "manifest.webmanifest",
                                   mimetype="application/manifest+json")

    @app.errorhandler(403)
    def proibido(_e):
        return render_template("erro.html", codigo=403, texto="Você não tem permissão para esta página."), 403

    @app.errorhandler(404)
    def nao_encontrado(_e):
        return render_template("erro.html", codigo=404, texto="Página não encontrada."), 404

    @app.after_request
    def cabecalhos_seguranca(resp):
        resp.headers.setdefault("X-Content-Type-Options", "nosniff")
        resp.headers.setdefault("X-Frame-Options", "DENY")
        resp.headers.setdefault("Referrer-Policy", "same-origin")
        return resp

    return app
