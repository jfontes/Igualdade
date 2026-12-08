"""Cadastro de acesso (R21): o Grão-Mestre e o Grande Secretário definem quem é o Venerável e o Secretário de
cada Loja e trocam os titulares na mudança de gestão. A senha inicial é o próprio CIM."""
import click
from flask import Blueprint, current_app, flash, redirect, render_template, request, url_for
from flask_login import current_user

from . import regras
from .auth import grande_loja_required, hash_senha
from .config import PERFIS, PERFIS_GL, PERFIS_LOJA
from .db import get_db
from .regras import agora
from .util import so_digitos

bp = Blueprint("usuarios", __name__, url_prefix="/usuarios")


def definir_titular(db, perfil: str, loja_id: int, nome: str, cim: str) -> str:
    """Coloca a pessoa (CIM) na função; cria o acesso se ela ainda não tiver. Retorna a mensagem para a tela."""
    nome = " ".join((nome or "").split()).upper()
    cim = so_digitos(cim)
    if not nome or len(cim) < 3:
        raise ValueError("Informe o nome e o CIM (somente números).")
    pessoa = db.execute("SELECT * FROM usuario WHERE cim = ?", (cim,)).fetchone()
    novo = pessoa is None
    if novo:
        uid = db.execute("INSERT INTO usuario (nome, cim, senha_hash, trocar_senha, criado_em) VALUES (?, ?, ?, 1, ?)",
                         (nome, cim, hash_senha(cim), agora().isoformat(sep=" "))).lastrowid
    else:
        uid = pessoa["id"]
        db.execute("UPDATE usuario SET nome = ? WHERE id = ?", (nome, uid))
    db.execute("DELETE FROM funcao WHERE perfil = ? AND loja_id = ?", (perfil, loja_id))
    db.execute("INSERT INTO funcao (usuario_id, perfil, loja_id) VALUES (?, ?, ?)", (uid, perfil, loja_id))
    # quem perdeu a última função perde o acesso; o cadastro fica para a auditoria
    return (f"{nome} agora é {PERFIS[perfil]}." +
            (" Primeiro acesso: CIM e senha igual ao CIM." if novo else ""))


@bp.route("/")
@grande_loja_required
def lista():
    db = get_db()
    titulares = {(r["perfil"], r["loja_id"]): r for r in db.execute(
        "SELECT f.perfil, f.loja_id, u.id AS usuario_id, u.nome, u.cim, u.trocar_senha "
        "FROM funcao f JOIN usuario u ON u.id = f.usuario_id")}
    grupos = [{"titulo": "Grande Loja", "loja_id": 0,
               "vagas": [(p, titulares.get((p, 0))) for p in PERFIS_GL]}]
    for l in regras.lojas_ativas(db):
        grupos.append({"titulo": regras.nome_loja(l), "loja_id": l["id"],
                       "vagas": [(p, titulares.get((p, l["id"]))) for p in PERFIS_LOJA]})
    return render_template("usuarios.html", grupos=grupos)


@bp.route("/definir", methods=["POST"])
@grande_loja_required
def definir():
    db = get_db()
    perfil = request.form.get("perfil")
    loja_id = int(request.form.get("loja_id") or 0)
    valido = (perfil in PERFIS_GL and loja_id == 0) or (perfil in PERFIS_LOJA and regras.loja(db, loja_id))
    if not valido:
        flash("Função inválida.", "erro")
    else:
        try:
            msg = definir_titular(db, perfil, loja_id, request.form.get("nome"), request.form.get("cim"))
            db.commit()
            flash(msg, "ok")
        except ValueError as e:
            db.rollback()
            flash(str(e), "erro")
    return redirect(url_for("usuarios.lista") + f"#g{loja_id}")


@bp.route("/remover", methods=["POST"])
@grande_loja_required
def remover():
    db = get_db()
    perfil = request.form.get("perfil")
    loja_id = int(request.form.get("loja_id") or 0)
    f = db.execute("SELECT usuario_id FROM funcao WHERE perfil = ? AND loja_id = ?", (perfil, loja_id)).fetchone()
    if f and f["usuario_id"] == current_user.id and perfil in PERFIS_GL:
        flash("Você não pode retirar a sua própria função da Grande Loja.", "erro")
    elif f:
        db.execute("DELETE FROM funcao WHERE perfil = ? AND loja_id = ?", (perfil, loja_id))
        db.commit()
        flash(f"Função de {PERFIS[perfil]} deixada vaga.", "ok")
    return redirect(url_for("usuarios.lista") + f"#g{loja_id}")


@bp.route("/senha", methods=["POST"])
@grande_loja_required
def senha():
    db = get_db()
    row = db.execute("SELECT * FROM usuario WHERE id = ?", (request.form.get("usuario_id"),)).fetchone()
    if row:
        db.execute("UPDATE usuario SET senha_hash = ?, trocar_senha = 1 WHERE id = ?",
                   (hash_senha(row["cim"]), row["id"]))
        db.commit()
        flash(f"Senha de {row['nome']} voltou a ser o CIM. Ele definirá uma nova no próximo acesso.", "ok")
    return redirect(url_for("usuarios.lista") + f"#g{request.form.get('loja_id', 0)}")


@click.command("criar-admin")
@click.option("--cim", required=True, help="CIM (somente números)")
@click.option("--nome", required=True)
@click.option("--perfil", type=click.Choice(["GS", "GM"]), default="GS", show_default=True)
def criar_admin_command(cim, nome, perfil):
    """Cadastra o Grande Secretário (ou o Grão-Mestre). A senha inicial é o CIM."""
    with current_app.app_context():
        db = get_db()
        click.echo(definir_titular(db, perfil, 0, nome, cim))
        db.commit()
