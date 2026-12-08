"""Páginas públicas, sem login (R13, R16): agenda de todas as Lojas e auditoria."""
import calendar
from datetime import date

from flask import Blueprint, abort, render_template, request

from . import regras
from .config import VALES
from .db import get_db

bp = Blueprint("publico", __name__)

POR_PAGINA = 50


def _int(valor, padrao=None):
    try:
        return int(valor)
    except (TypeError, ValueError):
        return padrao


def eventos_do_ano(db, ano: int) -> list[dict]:
    """Registros e Soberanas Assembleias do ano, em ordem de data."""
    itens = []
    for r in db.execute("SELECT r.*, l.nome AS loja_nome, l.numero AS loja_numero, l.vale FROM registro r "
                        "LEFT JOIN loja l ON l.id = r.loja_id WHERE r.ano = ? ORDER BY r.data", (ano,)):
        gl = r["loja_id"] is None
        itens.append({
            "id": r["id"], "data": date.fromisoformat(r["data"]), "tipo": r["tipo"],
            "titulo": r["titulo"], "alerta": bool(r["alerta_placet"]), "rodada": r["rodada"],
            "loja": "Grande Loja" if gl else f"{r['loja_nome']} nº {r['loja_numero']:02d}",
            "vale": "AMBOS" if gl else r["vale"], "classe": "gl" if gl else r["vale"].lower(),
        })
    for dia, nome in regras.assembleias(ano).items():
        itens.append({"id": None, "data": dia, "tipo": "ASSEMBLEIA", "titulo": nome, "alerta": False,
                      "rodada": None, "loja": "Grande Loja", "vale": "AMBOS", "classe": "assembleia"})
    itens.sort(key=lambda i: (i["data"], i["vale"]))
    return itens


def meses_do_ano(ano: int, itens: list[dict]) -> list[dict]:
    por_dia: dict[date, list[dict]] = {}
    for i in itens:
        por_dia.setdefault(i["data"], []).append(i)
    cal = calendar.Calendar(firstweekday=6)   # semana começando no domingo
    meses = []
    for mes in range(1, 13):
        semanas = [[{"data": d, "fora": d.month != mes, "itens": por_dia.get(d, []) if d.month == mes else []}
                    for d in semana] for semana in cal.monthdatescalendar(ano, mes)]
        meses.append({"numero": mes, "semanas": semanas,
                      "itens": [i for i in itens if i["data"].month == mes]})
    return meses


@bp.route("/")
def agenda():
    db = get_db()
    hoje = regras.hoje()
    anos_com_registro = {r[0] for r in db.execute("SELECT DISTINCT ano FROM registro")}
    anos = sorted(anos_com_registro | {hoje.year} | set(regras.anos_abertos(db)))
    ano = _int(request.args.get("ano"), hoje.year)
    if ano not in anos:
        ano = hoje.year
    vale = request.args.get("vale") if request.args.get("vale") in VALES else None

    itens = eventos_do_ano(db, ano)
    if vale:
        itens = [i for i in itens if i["vale"] in (vale, "AMBOS")]

    situacoes = []
    for a in regras.anos_abertos(db):
        sit = regras.situacao(db, a)
        if sit.fase in (1, 2) or a == ano:
            part = regras.participacao(db, a)
            lojas = [{"nome": regras.nome_loja(l), "vale": l["vale"], "salvou": part.get(l["id"])}
                     for l in regras.lojas_ativas(db)]
            situacoes.append({"sit": sit, "lojas": lojas})

    return render_template("publico/agenda.html", ano=ano, anos=anos, vale=vale, hoje=hoje,
                           meses=meses_do_ano(ano, itens), total=len([i for i in itens if i["id"]]),
                           situacoes=situacoes)


@bp.route("/auditoria")
def auditoria():
    db = get_db()
    pagina = max(_int(request.args.get("pagina"), 1), 1)
    loja_id = _int(request.args.get("loja"))
    filtro, params = "", []
    if request.args.get("loja") == "gl":
        filtro = "WHERE loja_id IS NULL"
    elif loja_id:
        filtro, params = "WHERE loja_id = ?", [loja_id]
    total = db.execute(f"SELECT COUNT(*) FROM auditoria {filtro}", params).fetchone()[0]
    paginas = max((total + POR_PAGINA - 1) // POR_PAGINA, 1)
    if pagina > paginas:
        abort(404)
    linhas = db.execute(f"SELECT * FROM auditoria {filtro} ORDER BY id DESC LIMIT ? OFFSET ?",
                        params + [POR_PAGINA, (pagina - 1) * POR_PAGINA]).fetchall()
    lojas = [(l["id"], regras.nome_loja(l)) for l in regras.lojas_ativas(db)]
    return render_template("publico/auditoria.html", linhas=linhas, pagina=pagina, paginas=paginas, total=total,
                           lojas=lojas, filtro=request.args.get("loja", ""))
