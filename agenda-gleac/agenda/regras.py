"""Regras da agenda (docs/REGRAS.md): datas bloqueadas, rodadas, validação e gravação com auditoria.

Toda gravação passa por criar(), alterar() ou excluir(), que validam as regras e escrevem a auditoria.
Quem chama abre a transação com iniciar() e faz commit (ou rollback, se houver erro).
"""
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from flask import current_app

from .config import (ABERTURA_IMPLANTACAO, ANO_IMPLANTACAO, ANTECEDENCIA_PLACET, FUSO, PERFIS, TIPOS,
                     TIPOS_CURTOS, TIPOS_PLACET, VALES)
from .util import fmt_data


class ErroRegra(Exception):
    """Registro recusado por uma regra; a mensagem vai para a tela."""


# ---------------------------------------------------------------- tempo (horário do Acre)

def agora() -> datetime:
    """Data e hora de Rio Branco, sem fuso (o servidor do PythonAnywhere está em UTC).
    Nos testes, app.config["AGORA"] fixa o momento."""
    fixo = current_app.config.get("AGORA")
    if fixo:
        return fixo
    return datetime.now(ZoneInfo(FUSO)).replace(tzinfo=None, microsecond=0)


def hoje() -> date:
    return agora().date()


# ---------------------------------------------------------------- Soberanas Assembleias (R11)

def segundo_sabado(ano: int, mes: int) -> date:
    primeiro = date(ano, mes, 1)
    return primeiro + timedelta(days=(5 - primeiro.weekday()) % 7 + 7)


ASSEMBLEIAS = [(3, "Equinócio de Outono"), (6, "Solstício de Inverno"),
               (9, "Equinócio de Primavera"), (12, "Solstício de Verão")]


def assembleias(ano: int) -> dict[date, str]:
    return {segundo_sabado(ano, mes): f"Soberana Assembleia · {nome}" for mes, nome in ASSEMBLEIAS}


# ---------------------------------------------------------------- rodadas (R8, R18)

def abertura_rodada1(ano: int) -> date:
    """A 1ª rodada abre na Soberana Assembleia de dezembro do ano anterior (no ano de implantação, no lançamento)."""
    return ABERTURA_IMPLANTACAO if ano == ANO_IMPLANTACAO else segundo_sabado(ano - 1, 12)


def limite_rodada1(ano: int) -> date:
    return segundo_sabado(ano, 3)


def fim_rodada2(ano: int) -> date:
    return segundo_sabado(ano, 6)


FASES = {0: "ainda não aberto", 1: "1ª rodada", 2: "2ª rodada", 3: "registro livre"}


@dataclass
class Situacao:
    ano: int
    fase: int                       # 0 fechado, 1 e 2 rodadas, 3 livre
    abertura: date
    fim1: date                      # data prevista de encerramento da 1ª rodada
    encerrou1_em: datetime | None   # quando todas as Lojas salvaram (encerramento antecipado)
    fim2: date
    participaram: int
    total: int

    @property
    def nome_fase(self) -> str:
        return FASES[self.fase]

    @property
    def aberta(self) -> bool:
        return self.fase > 0

    @property
    def descricao(self) -> str:
        if self.fase == 0:
            return f"O registro das datas de {self.ano} abre em {fmt_data(self.abertura)}, com a 1ª rodada."
        if self.fase == 1:
            return (f"1ª rodada aberta até {fmt_data(self.fim1 - timedelta(days=1))}: cada Loja registra uma data "
                    f"de cada tipo. Encerra antes se todas as Lojas salvarem seu calendário.")
        if self.fase == 2:
            return (f"2ª rodada aberta até {fmt_data(self.fim2 - timedelta(days=1))}: cada Loja pode registrar "
                    f"uma segunda data de cada tipo.")
        return "Registro livre: sem limite de datas por tipo, respeitadas as demais regras."


def lojas_ativas(db) -> list:
    return db.execute("SELECT * FROM loja WHERE ativa = 1 ORDER BY numero").fetchall()


def participacao(db, ano: int) -> dict[int, str]:
    return {r["loja_id"]: r["salvou_em"] for r in
            db.execute("SELECT loja_id, salvou_em FROM participacao WHERE ano = ?", (ano,))}


def situacao(db, ano: int, momento: datetime | None = None) -> Situacao:
    m = momento or agora()
    dia = m.date()
    ativas = {r["id"] for r in lojas_ativas(db)}
    part = {k: v for k, v in participacao(db, ano).items() if k in ativas}
    encerrou = None
    if ativas and len(part) == len(ativas):
        encerrou = datetime.fromisoformat(max(part.values()))
    ab, lim, fim2 = abertura_rodada1(ano), limite_rodada1(ano), fim_rodada2(ano)
    if dia < ab:
        fase = 0
    elif dia < lim and not (encerrou and m >= encerrou):
        fase = 1
    elif dia < fim2:
        fase = 2
    else:
        fase = 3
    return Situacao(ano, fase, ab, lim, encerrou if encerrou and encerrou.date() < lim else None, fim2,
                    len(part), len(ativas))


def anos_abertos(db) -> list[int]:
    """Anos em que já se pode registrar: o atual e, a partir de dezembro, o seguinte."""
    a = hoje().year
    return [ano for ano in (a, a + 1) if situacao(db, ano).aberta]


# ---------------------------------------------------------------- consultas

def nome_loja(loja) -> str:
    return f"{loja['nome']} nº {loja['numero']:02d}" if loja else "Grande Loja"


def loja(db, loja_id):
    return db.execute("SELECT * FROM loja WHERE id = ?", (loja_id,)).fetchone() if loja_id else None


def vales_do_registro(db, loja_id) -> list[str]:
    """R10: evento da Grande Loja ocupa os dois Vales."""
    if loja_id is None:
        return list(VALES)
    return [loja(db, loja_id)["vale"]]


def ocupante(db, dia: date, vale: str, ignorar_id: int | None = None):
    return db.execute(
        "SELECT r.*, l.nome AS loja_nome, l.numero AS loja_numero FROM ocupacao o "
        "JOIN registro r ON r.id = o.registro_id LEFT JOIN loja l ON l.id = r.loja_id "
        "WHERE o.data = ? AND o.vale = ? AND o.registro_id != ?",
        (dia.isoformat(), vale, ignorar_id or 0)).fetchone()


def descrever(reg) -> str:
    """'Iniciação da Loja Igualdade Acreana nº 02' ou 'evento da Grande Loja (Posse)'."""
    if reg["loja_id"] is None:
        return f"evento da Grande Loja ({reg['titulo']})" if reg["titulo"] else "evento da Grande Loja"
    quem = f"Loja {reg['loja_nome']} nº {reg['loja_numero']:02d}"
    return f"{TIPOS_CURTOS[reg['tipo']]} da {quem}"


def alerta_placet(tipo: str, dia: date) -> bool:
    """R7: sessão magna com menos de 15 dias de antecedência (alerta, não bloqueia)."""
    return tipo in TIPOS_PLACET and (dia - hoje()).days < ANTECEDENCIA_PLACET


# ---------------------------------------------------------------- permissões (R2, R14)

def pode_gerir(usuario, loja_id) -> bool:
    """Venerável e Secretário: só a própria Loja. Grão-Mestre e Grande Secretário: qualquer Loja e a Grande Loja."""
    if usuario.da_grande_loja:
        return True
    return loja_id is not None and loja_id in usuario.lojas


def funcao_usada(usuario, loja_id) -> tuple[str, bool]:
    """(descrição da função com que a pessoa agiu, se agiu em nome de outra Loja) para a auditoria."""
    if loja_id is not None and loja_id in usuario.lojas:
        perfil = usuario.lojas[loja_id]
        return f"{PERFIS[perfil]} da Loja", False
    perfil = "GM" if "GM" in usuario.perfis_gl else "GS"
    return PERFIS[perfil], loja_id is not None


# ---------------------------------------------------------------- gravação

def iniciar(db):
    """Transação exclusiva de escrita: duas Lojas salvando juntas são atendidas uma de cada vez."""
    if db.in_transaction:
        db.commit()
    db.execute("BEGIN IMMEDIATE")


def checar_data(db, dia: date, vales: list[str], ignorar_id: int | None = None):
    if dia < hoje():
        raise ErroRegra(f"{fmt_data(dia)} já passou.")
    nome = assembleias(dia.year).get(dia)
    if nome:
        raise ErroRegra(f"{fmt_data(dia)} é dia de {nome}: data bloqueada para todas as Lojas.")
    for vale in vales:
        outro = ocupante(db, dia, vale, ignorar_id)
        if outro:
            raise ErroRegra(f"{fmt_data(dia)} já está reservada no {VALES[vale]}: {descrever(outro)}.")


def _auditar(db, usuario, acao: str, reg: dict, anterior: dict | None = None):
    funcao, em_nome = funcao_usada(usuario, reg["loja_id"])
    lj = loja(db, reg["loja_id"])
    db.execute(
        "INSERT INTO auditoria (quando, acao, registro_id, usuario_id, usuario_nome, usuario_funcao, em_nome_de, "
        "loja_id, loja_nome, tipo, rodada, data, data_anterior, titulo, titulo_anterior, alerta_placet) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (agora().isoformat(sep=" "), acao, reg["id"], usuario.id, usuario.nome,
         funcao if not lj or em_nome else f"{funcao} {nome_loja(lj)}", int(em_nome),
         reg["loja_id"], nome_loja(lj), reg["tipo"], reg["rodada"], reg["data"],
         anterior["data"] if anterior else None, reg["titulo"],
         anterior["titulo"] if anterior else None, reg["alerta_placet"]))


def _ocupar(db, reg_id: int, dia: date, vales: list[str]):
    db.execute("DELETE FROM ocupacao WHERE registro_id = ?", (reg_id,))
    db.executemany("INSERT INTO ocupacao (data, vale, registro_id) VALUES (?, ?, ?)",
                   [(dia.isoformat(), v, reg_id) for v in vales])


def criar(db, usuario, loja_id, tipo: str, dia: date, titulo: str | None = None) -> dict:
    if not pode_gerir(usuario, loja_id):
        raise ErroRegra("Você não tem permissão para registrar datas desta Loja.")
    if (loja_id is None) != (tipo == "GL"):
        raise ErroRegra("Tipo de registro inválido.")
    if tipo == "GL" and not titulo:
        raise ErroRegra("Informe o nome do evento da Grande Loja.")
    sit = situacao(db, dia.year)
    if not sit.aberta:
        raise ErroRegra(sit.descricao)
    rodada = None
    if loja_id is not None:   # R10: eventos da Grande Loja não entram nas rodadas
        rodada = sit.fase
        if rodada in (1, 2):
            ja = db.execute("SELECT data FROM registro WHERE loja_id = ? AND ano = ? AND tipo = ? AND rodada = ?",
                            (loja_id, dia.year, tipo, rodada)).fetchone()
            if ja:
                depois = "a 2ª rodada" if rodada == 1 else "o registro livre"
                raise ErroRegra(f"Na {rodada}ª rodada a Loja registra uma data de {TIPOS[tipo]}, e ela já está "
                                f"em {fmt_data(ja['data'])}. Altere essa data ou aguarde {depois}.")
    vales = vales_do_registro(db, loja_id)
    checar_data(db, dia, vales)
    reg = {"data": dia.isoformat(), "ano": dia.year, "tipo": tipo, "loja_id": loja_id,
           "titulo": (titulo or "").strip() or None, "rodada": rodada,
           "alerta_placet": int(alerta_placet(tipo, dia))}
    cur = db.execute(
        "INSERT INTO registro (data, ano, tipo, loja_id, titulo, rodada, alerta_placet, criado_em, criado_por) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (reg["data"], reg["ano"], tipo, loja_id, reg["titulo"], rodada, reg["alerta_placet"],
         agora().isoformat(sep=" "), usuario.id))
    reg["id"] = cur.lastrowid
    _ocupar(db, reg["id"], dia, vales)
    if rodada == 1:   # R8: salvar ao menos uma data conta como participação na 1ª rodada
        db.execute("INSERT OR IGNORE INTO participacao (loja_id, ano, salvou_em) VALUES (?, ?, ?)",
                   (loja_id, dia.year, agora().isoformat(sep=" ")))
    _auditar(db, usuario, "REGISTROU", reg)
    return reg


def _registro(db, reg_id: int) -> dict:
    row = db.execute("SELECT * FROM registro WHERE id = ?", (reg_id,)).fetchone()
    if row is None:
        raise ErroRegra("Registro não encontrado.")
    return dict(row)


def _checar_editavel(usuario, reg: dict):
    if not pode_gerir(usuario, reg["loja_id"]):
        raise ErroRegra("Você não tem permissão para alterar datas desta Loja.")
    if date.fromisoformat(reg["data"]) < hoje():
        raise ErroRegra(f"O evento de {fmt_data(reg['data'])} já passou e fica no histórico.")


def alterar(db, usuario, reg_id: int, dia: date, titulo: str | None = None) -> dict | None:
    """R9: a Loja altera livremente; a nova data respeita R3 a R6. Retorna None se nada mudou."""
    reg = _registro(db, reg_id)
    _checar_editavel(usuario, reg)
    titulo = (titulo or "").strip() or None
    if reg["tipo"] == "GL" and not titulo:
        raise ErroRegra("Informe o nome do evento da Grande Loja.")
    if dia.isoformat() == reg["data"] and titulo == reg["titulo"]:
        return None
    if dia.year != reg["ano"]:
        raise ErroRegra(f"A data de {TIPOS[reg['tipo']]} não pode mudar de ano. Exclua e registre no outro ano.")
    anterior = dict(reg)
    if dia.isoformat() != reg["data"]:
        vales = vales_do_registro(db, reg["loja_id"])
        checar_data(db, dia, vales, ignorar_id=reg_id)
        reg["alerta_placet"] = int(alerta_placet(reg["tipo"], dia))
        _ocupar(db, reg_id, dia, vales)
    reg["data"], reg["titulo"] = dia.isoformat(), titulo
    db.execute("UPDATE registro SET data = ?, titulo = ?, alerta_placet = ?, alterado_em = ? WHERE id = ?",
               (reg["data"], titulo, reg["alerta_placet"], agora().isoformat(sep=" "), reg_id))
    _auditar(db, usuario, "ALTEROU", reg, anterior)
    return reg


def excluir(db, usuario, reg_id: int) -> dict:
    reg = _registro(db, reg_id)
    _checar_editavel(usuario, reg)
    _auditar(db, usuario, "EXCLUIU", reg)
    db.execute("DELETE FROM registro WHERE id = ?", (reg_id,))
    return reg
