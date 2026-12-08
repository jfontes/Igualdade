"""Login por CIM + senha (como na área restrita da GLEAC), troca de senha obrigatória e permissões."""
from functools import wraps

from flask import Blueprint, abort, flash, redirect, render_template, request, session, url_for
from flask_login import LoginManager, UserMixin, current_user, login_required, login_user, logout_user
from werkzeug.security import check_password_hash, generate_password_hash

from .config import PERFIS_GL
from .db import get_db
from .util import destino_interno, so_digitos

bp = Blueprint("auth", __name__)
login_manager = LoginManager()
login_manager.login_view = "auth.login"
login_manager.login_message = "Entre com seu CIM e senha para continuar."
login_manager.login_message_category = "aviso"

SENHA_MIN = 6


class Usuario(UserMixin):
    def __init__(self, row, funcoes):
        self.id = row["id"]
        self.nome = row["nome"]
        self.cim = row["cim"]
        self.trocar_senha = bool(row["trocar_senha"])
        self.perfis_gl = {f["perfil"] for f in funcoes if f["perfil"] in PERFIS_GL}
        self.lojas = {f["loja_id"]: f["perfil"] for f in funcoes if f["perfil"] not in PERFIS_GL}  # {loja_id: VM/SEC}
        self.da_grande_loja = bool(self.perfis_gl)

    @property
    def primeiro_nome(self):
        return self.nome.split()[0].title() if self.nome else ""


def _carregar(row):
    funcoes = get_db().execute("SELECT perfil, loja_id FROM funcao WHERE usuario_id = ?", (row["id"],)).fetchall()
    return Usuario(row, funcoes) if funcoes else None   # sem função = sem acesso


@login_manager.user_loader
def carregar_usuario(user_id):
    row = get_db().execute("SELECT * FROM usuario WHERE id = ?", (user_id,)).fetchone()
    return _carregar(row) if row else None


def hash_senha(senha: str) -> str:
    return generate_password_hash(senha)


def grande_loja_required(view):
    @wraps(view)
    @login_required
    def wrapper(*args, **kwargs):
        if not current_user.da_grande_loja:
            abort(403)
        return view(*args, **kwargs)
    return wrapper


@bp.route("/entrar", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("calendario.minha"))
    if request.method == "POST":
        cim = so_digitos(request.form.get("cim"))
        senha = request.form.get("senha", "")
        row = get_db().execute("SELECT * FROM usuario WHERE cim = ?", (cim,)).fetchone()
        usuario = _carregar(row) if row and check_password_hash(row["senha_hash"], senha) else None
        if row is None or not check_password_hash(row["senha_hash"], senha):
            flash("CIM ou senha incorretos.", "erro")
        elif usuario is None:
            flash("Seu acesso foi encerrado. Procure a Grande Secretaria.", "erro")
        else:
            session.permanent = True
            login_user(usuario, remember=True)
            return redirect(destino_interno(request.args.get("next")) or url_for("calendario.minha"))
    return render_template("login.html")


@bp.route("/sair", methods=["POST"])
def logout():
    logout_user()
    flash("Você saiu da área restrita.", "ok")
    return redirect(url_for("publico.agenda"))


@bp.route("/trocar-senha", methods=["GET", "POST"])
@login_required
def trocar_senha():
    if request.method == "POST":
        atual, nova, confirma = (request.form.get(c, "") for c in ("atual", "nova", "confirma"))
        db = get_db()
        row = db.execute("SELECT senha_hash, cim FROM usuario WHERE id = ?", (current_user.id,)).fetchone()
        if not check_password_hash(row["senha_hash"], atual):
            flash("Senha atual incorreta.", "erro")
        elif len(nova) < SENHA_MIN:
            flash(f"A nova senha deve ter pelo menos {SENHA_MIN} caracteres.", "erro")
        elif nova != confirma:
            flash("A confirmação não confere com a nova senha.", "erro")
        elif nova in (atual, row["cim"]):
            flash("Escolha uma senha diferente da atual e do seu CIM.", "erro")
        else:
            db.execute("UPDATE usuario SET senha_hash = ?, trocar_senha = 0 WHERE id = ?",
                       (hash_senha(nova), current_user.id))
            db.commit()
            flash("Senha alterada.", "ok")
            return redirect(url_for("calendario.minha"))
    return render_template("trocar_senha.html")


def init_app(app):
    login_manager.init_app(app)

    @app.before_request
    def exigir_troca_de_senha():
        livres = ("auth.trocar_senha", "auth.logout", "static", "service_worker", "manifest")
        if (current_user.is_authenticated and current_user.trocar_senha and request.endpoint not in livres
                and not (request.endpoint or "").startswith("publico.")):
            flash("Primeiro acesso: defina uma senha pessoal.", "aviso")
            return redirect(url_for("auth.trocar_senha"))
