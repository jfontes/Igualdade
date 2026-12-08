"""Área restrita: o calendário da Loja (ou da Grande Loja) numa só tela, salvo com um clique (R2, R8, R9)."""
import sqlite3
from datetime import date

from flask import Blueprint, abort, flash, jsonify, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from . import regras
from .config import ANTECEDENCIA_PLACET, TIPOS, TIPOS_LOJA
from .db import get_db
from .regras import ErroRegra
from .util import fmt_data, ler_data

bp = Blueprint("calendario", __name__)


def _alvo():
    """Loja cujo calendário está aberto: (loja_id ou None para a Grande Loja, chave usada na URL)."""
    pedido = request.values.get("loja")
    if current_user.da_grande_loja:
        if pedido == "gl":
            return None, "gl"
        if pedido and pedido.isdigit() and regras.loja(get_db(), int(pedido)):
            return int(pedido), pedido
        if current_user.lojas:
            primeira = sorted(current_user.lojas)[0]
            return primeira, str(primeira)
        return None, "gl"
    if not current_user.lojas:
        abort(403)
    if pedido and pedido.isdigit() and int(pedido) in current_user.lojas:
        return int(pedido), pedido
    primeira = sorted(current_user.lojas)[0]
    return primeira, str(primeira)


def _ano(db) -> int:
    abertos = regras.anos_abertos(db)
    pedido = request.values.get("ano", "")
    if pedido.isdigit() and int(pedido) in abertos:
        return int(pedido)
    for a in abertos:   # prefere o ano com rodada em andamento
        if regras.situacao(db, a).fase in (1, 2):
            return a
    return abertos[0] if abertos else regras.hoje().year


def _secoes(db, loja_id, ano: int, sit) -> list[dict]:
    hoje = regras.hoje()
    tipos = TIPOS_LOJA if loja_id is not None else ["GL"]
    secoes = []
    for tipo in tipos:
        if loja_id is None:
            regs = db.execute("SELECT * FROM registro WHERE loja_id IS NULL AND ano = ? ORDER BY data", (ano,))
        else:
            regs = db.execute("SELECT * FROM registro WHERE loja_id = ? AND ano = ? AND tipo = ? ORDER BY data",
                              (loja_id, ano, tipo))
        regs = [dict(r, passada=date.fromisoformat(r["data"]) < hoje) for r in regs]
        motivo = None
        if loja_id is not None and sit.fase in (1, 2):
            usada = [r for r in regs if r["rodada"] == sit.fase]
            if usada:
                motivo = ("Data da 1ª rodada já escolhida: você pode mudá-la acima. A 2ª data fica para a 2ª rodada."
                          if sit.fase == 1 else
                          "2ª data já escolhida. Novas datas ficam livres depois da 2ª rodada.")
        secoes.append({"tipo": tipo, "nome": TIPOS[tipo], "registros": regs, "pode_novo": motivo is None,
                       "motivo": motivo, "placet": tipo in ("INICIACAO", "ELEVACAO", "EXALTACAO")})
    return secoes


def _faltando(db, loja_id, ano: int) -> list[str]:
    tem = {r[0] for r in db.execute("SELECT DISTINCT tipo FROM registro WHERE loja_id = ? AND ano = ?",
                                    (loja_id, ano))}
    return [TIPOS[t] for t in TIPOS_LOJA if t not in tem]


def _ler(campo: str, erros: list, rotulo: str):
    try:
        return ler_data(request.form.get(campo))
    except ValueError:
        erros.append(f"{rotulo}: data inválida.")
        return None


@bp.route("/minha-agenda", methods=["GET", "POST"])
@login_required
def minha():
    db = get_db()
    loja_id, chave = _alvo()
    ano = _ano(db)
    sit = regras.situacao(db, ano)
    erros, faltando, valores = [], [], {}

    if request.method == "POST":
        valores = request.form
        if not sit.aberta:
            erros.append(sit.descricao)
        else:
            criados, alterados = [], []
            try:
                regras.iniciar(db)
                for secao in _secoes(db, loja_id, ano, sit):
                    rotulo = secao["nome"]
                    for r in secao["registros"]:
                        if r["passada"] or f"data_{r['id']}" not in request.form:
                            continue
                        antes = len(erros)
                        nova = _ler(f"data_{r['id']}", erros, rotulo)
                        if nova is None:
                            if len(erros) == antes:   # campo apagado (não é data inválida)
                                erros.append(f"{rotulo}: para tirar a data {fmt_data(r['data'])}, use o botão Excluir.")
                            continue
                        try:
                            reg = regras.alterar(db, current_user, r["id"], nova, request.form.get(f"titulo_{r['id']}"))
                            if reg:
                                alterados.append(reg)
                        except ErroRegra as e:
                            erros.append(f"{rotulo}: {e}")
                    nova = _ler(f"novo_{secao['tipo']}", erros, rotulo)
                    if nova:
                        try:
                            criados.append(regras.criar(db, current_user, loja_id, secao["tipo"], nova,
                                                        request.form.get(f"novo_titulo_{secao['tipo']}")))
                        except ErroRegra as e:
                            erros.append(f"{rotulo}: {e}")
                if not erros and loja_id is not None and sit.fase == 1 and (criados or alterados) \
                        and request.form.get("confirmado") != "1":
                    faltando = _faltando(db, loja_id, ano)
                if erros or faltando:
                    db.rollback()
                else:
                    db.commit()
            except sqlite3.IntegrityError:
                db.rollback()
                erros.append("Outra pessoa acabou de reservar uma dessas datas. Confira a agenda e tente de novo.")
            except Exception:
                db.rollback()
                raise
            if not erros and not faltando:
                if criados or alterados:
                    partes = []
                    if criados:
                        partes.append(f"{len(criados)} data(s) registrada(s)")
                    if alterados:
                        partes.append(f"{len(alterados)} alterada(s)")
                    flash("Calendário salvo: " + " e ".join(partes) + ". A data já está bloqueada na agenda.", "ok")
                    for reg in criados + alterados:
                        if reg["alerta_placet"]:
                            flash(f"⚠️ {TIPOS[reg['tipo']]} em {fmt_data(reg['data'])}: menos de 15 dias de "
                                  f"antecedência. Há risco na expedição dos placets.", "aviso")
                else:
                    flash("Nenhuma alteração para salvar.", "aviso")
                return redirect(url_for("calendario.minha", loja=chave, ano=ano))
        sit = regras.situacao(db, ano)

    opcoes_loja = []
    if current_user.da_grande_loja:
        opcoes_loja = [("gl", "Grande Loja (eventos da GLEAC)")] + \
                      [(str(l["id"]), regras.nome_loja(l)) for l in regras.lojas_ativas(db)]
    elif len(current_user.lojas) > 1:
        opcoes_loja = [(str(l["id"]), regras.nome_loja(l)) for l in regras.lojas_ativas(db)
                       if l["id"] in current_user.lojas]
    lj = regras.loja(db, loja_id)
    return render_template("calendario.html", loja=lj, nome_loja=regras.nome_loja(lj), chave=chave, ano=ano,
                           anos=regras.anos_abertos(db), sit=sit, secoes=_secoes(db, loja_id, ano, sit),
                           opcoes_loja=opcoes_loja, erros=erros, faltando=faltando, valores=valores,
                           hoje=regras.hoje(), assembleias=regras.assembleias(ano))


@bp.route("/registro/<int:reg_id>/excluir", methods=["POST"])
@login_required
def excluir(reg_id):
    db = get_db()
    try:
        regras.iniciar(db)
        reg = regras.excluir(db, current_user, reg_id)
        db.commit()
        flash(f"{TIPOS[reg['tipo']]} de {fmt_data(reg['data'])} excluída. A data ficou livre na agenda.", "ok")
    except ErroRegra as e:
        db.rollback()
        flash(str(e), "erro")
    return redirect(url_for("calendario.minha", loja=request.form.get("loja"), ano=request.form.get("ano")))


@bp.route("/disponibilidade")
@login_required
def disponibilidade():
    """Consulta rápida enquanto a data é escolhida: se está livre no Vale e se gera alerta de placet."""
    db = get_db()
    loja_id, _ = _alvo()
    try:
        dia = ler_data(request.args.get("data"))
    except ValueError:
        dia = None
    if dia is None:
        return jsonify(livre=False, mensagem="Data inválida.")
    ignorar = request.args.get("ignorar", "")
    try:
        regras.checar_data(db, dia, regras.vales_do_registro(db, loja_id),
                           int(ignorar) if ignorar.isdigit() else None)
    except ErroRegra as e:
        return jsonify(livre=False, mensagem=str(e))
    return jsonify(livre=True, mensagem="Data livre.",
                   placet=(dia - regras.hoje()).days < ANTECEDENCIA_PLACET)
