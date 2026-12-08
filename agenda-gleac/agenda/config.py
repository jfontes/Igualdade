"""Dados institucionais e parâmetros das regras (docs/REGRAS.md)."""
from datetime import date

GRANDE_LOJA = {
    "nome": "Grande Loja Maçônica do Estado do Acre",
    "sigla": "GLEAC",
    "sistema": "Agenda das Lojas",
}

FUSO = "America/Rio_Branco"

# Vales (R3, R4)
VALES = {"ACRE": "Vale do Acre", "JURUA": "Vale do Juruá"}

# Lojas cadastradas na primeira execução: (número, nome, vale)
LOJAS_INICIAIS = [
    (1, "Bandeirantes do Acre", "ACRE"),
    (2, "Igualdade Acreana", "ACRE"),
    (3, "Fraternidade e Trabalho", "ACRE"),
    (5, "Tereza Cristina", "ACRE"),
    (7, "Sete de Setembro", "ACRE"),
    (8, "Manoel Marinho Monte", "ACRE"),
    (9, "União e Trabalho", "ACRE"),
    (11, "Adonay Barbosa dos Santos", "ACRE"),
    (13, "Templários do Deserto", "ACRE"),
    (17, "Fraterno Amor", "ACRE"),
    (18, "Rei Salomão", "ACRE"),
    (19, "Obreiros da Paz", "ACRE"),
    (20, "Imperador Galvez", "ACRE"),
    (22, "Acre Cavaleiros de Aço", "ACRE"),
    (4, "A∴B∴L∴S∴ Libertadora Acreana", "JURUA"),
    (6, "A∴B∴L∴S∴ Cel. José Plácido de Castro", "JURUA"),
    (10, "A∴B∴L∴S∴ Juruá Força e Trabalho", "JURUA"),
]

# Tipos de registro (seção 2 das regras)
TIPOS = {
    "INICIACAO": "Iniciação",
    "ELEVACAO": "Elevação",
    "EXALTACAO": "Exaltação",
    "EGRO": "Evento de Grande Relevância para a Ordem",
    "GL": "Evento da Grande Loja",
}
TIPOS_CURTOS = {"INICIACAO": "Iniciação", "ELEVACAO": "Elevação", "EXALTACAO": "Exaltação",
                "EGRO": "Evento de Grande Relevância", "GL": "Grande Loja"}
TIPOS_LOJA = ["INICIACAO", "ELEVACAO", "EXALTACAO", "EGRO"]
TIPOS_PLACET = {"INICIACAO", "ELEVACAO", "EXALTACAO"}   # R7: alerta de antecedência
ANTECEDENCIA_PLACET = 15                                 # dias (R7)

# Perfis (R14)
PERFIS = {"VM": "Venerável Mestre", "SEC": "Secretário", "GM": "Grão-Mestre", "GS": "Grande Secretário"}
PERFIS_LOJA = ["VM", "SEC"]
PERFIS_GL = ["GM", "GS"]

# R18: a 1ª rodada do ano de implantação abre no lançamento do sistema (qualquer data antes dele).
ANO_IMPLANTACAO = 2027
ABERTURA_IMPLANTACAO = date(2026, 12, 1)
