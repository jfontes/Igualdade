"""Validações e formatações."""
import re
from datetime import date, datetime

MESES = ["Janeiro", "Fevereiro", "Março", "Abril", "Maio", "Junho", "Julho",
         "Agosto", "Setembro", "Outubro", "Novembro", "Dezembro"]
DIAS_SEMANA = ["segunda-feira", "terça-feira", "quarta-feira", "quinta-feira", "sexta-feira", "sábado", "domingo"]
DIAS_CURTOS = ["seg", "ter", "qua", "qui", "sex", "sáb", "dom"]


def so_digitos(valor: str | None) -> str:
    return re.sub(r"\D", "", valor or "")


def cpf_valido(cpf: str) -> bool:
    cpf = so_digitos(cpf)
    if len(cpf) != 11 or cpf == cpf[0] * 11:
        return False
    for n in (9, 10):
        soma = sum(int(cpf[i]) * (n + 1 - i) for i in range(n))
        if (soma * 10) % 11 % 10 != int(cpf[n]):
            return False
    return True


def fmt_cpf(cpf: str | None) -> str:
    c = so_digitos(cpf)
    return f"{c[:3]}.{c[3:6]}.{c[6:9]}-{c[9:]}" if len(c) == 11 else (cpf or "")


def ler_data(valor: str | None) -> date | None:
    """'aaaa-mm-dd' (campo de data do navegador) ou 'dd/mm/aaaa'; vazio → None. Lança ValueError."""
    valor = (valor or "").strip()
    if not valor:
        return None
    if "/" in valor:
        d, m, a = valor.split("/")
        return date(int(a), int(m), int(d))
    return date.fromisoformat(valor)


def _como_data(valor) -> date | None:
    if not valor:
        return None
    if isinstance(valor, datetime):
        return valor.date()
    if isinstance(valor, date):
        return valor
    return date.fromisoformat(str(valor)[:10])


def fmt_data(valor) -> str:
    d = _como_data(valor)
    return d.strftime("%d/%m/%Y") if d else ""


def fmt_data_semana(valor) -> str:
    d = _como_data(valor)
    return f"{d.strftime('%d/%m/%Y')} ({DIAS_SEMANA[d.weekday()]})" if d else ""


def fmt_data_hora(valor) -> str:
    if not valor:
        return ""
    dt = valor if isinstance(valor, datetime) else datetime.fromisoformat(str(valor))
    return dt.strftime("%d/%m/%Y %H:%M")


def dia_curto(valor) -> str:
    d = _como_data(valor)
    return DIAS_CURTOS[d.weekday()] if d else ""


def destino_interno(destino: str | None) -> str | None:
    """Aceita só endereços internos do próprio site (evita redirecionamento para sites externos)."""
    if destino and destino.startswith("/") and not destino.startswith("//"):
        return destino
    return None
