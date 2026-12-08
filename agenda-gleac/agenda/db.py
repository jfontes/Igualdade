"""Acesso ao banco SQLite (sem ORM).

Modo de journal padrão do SQLite (não WAL): o PythonAnywhere guarda os arquivos em sistema
de arquivos de rede, onde o WAL não é confiável.
"""
import os
import sqlite3
from pathlib import Path

import click
from flask import current_app, g

from .config import LOJAS_INICIAIS

TIMEOUT_ESCRITA = float(os.environ.get("SQLITE_TIMEOUT", "5"))


def conectar(caminho: str) -> sqlite3.Connection:
    conn = sqlite3.connect(caminho, timeout=TIMEOUT_ESCRITA)
    conn.execute(f"PRAGMA busy_timeout = {int(TIMEOUT_ESCRITA * 1000)}")
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def get_db() -> sqlite3.Connection:
    if "db" not in g:
        g.db = conectar(current_app.config["DATABASE"])
        g.db.row_factory = sqlite3.Row
    return g.db


def close_db(_exc=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def migrar(conn: sqlite3.Connection):
    conn.executescript((Path(__file__).parent / "schema.sql").read_text(encoding="utf-8"))
    if not conn.execute("SELECT 1 FROM loja LIMIT 1").fetchone():
        conn.executemany("INSERT INTO loja (numero, nome, vale) VALUES (?, ?, ?)", LOJAS_INICIAIS)
    conn.commit()


@click.command("init-db")
def init_db_command():
    """Cria as tabelas e as Lojas iniciais (não apaga dados existentes)."""
    migrar(get_db())
    click.echo(f"Banco pronto em {current_app.config['DATABASE']}")


def init_app(app):
    app.teardown_appcontext(close_db)
    conn = conectar(app.config["DATABASE"])
    try:
        migrar(conn)
    finally:
        conn.close()
    app.cli.add_command(init_db_command)
