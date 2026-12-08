"""Testes das regras da agenda (docs/REGRAS.md) e das telas."""
import os
import sqlite3
import tempfile
import unittest
from datetime import date, datetime

from agenda import create_app, regras
from agenda.db import conectar, get_db
from agenda.usuarios import definir_titular

GS, VM2, VM1, SEC4 = "1000", "2002", "1001", "4004"   # CIMs de teste


class Base(unittest.TestCase):
    AGORA = datetime(2026, 12, 11, 10, 0)

    def setUp(self):
        self.pasta = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.app = create_app({"DATABASE": os.path.join(self.pasta.name, "t.db"), "TESTING": True,
                               "WTF_CSRF_ENABLED": False, "AGORA": self.AGORA})
        with self.app.app_context():
            db = get_db()
            self.lojas = {r["numero"]: r["id"] for r in db.execute("SELECT id, numero FROM loja")}
            definir_titular(db, "GS", 0, "Grande Secretário Teste", GS)
            definir_titular(db, "VM", self.lojas[2], "Venerável Igualdade", VM2)
            definir_titular(db, "VM", self.lojas[1], "Venerável Bandeirantes", VM1)
            definir_titular(db, "SEC", self.lojas[4], "Secretário Libertadora", SEC4)
            db.execute("UPDATE usuario SET trocar_senha = 0")
            db.commit()
        self.c = self.app.test_client()

    def tearDown(self):
        self.pasta.cleanup()

    def momento(self, dt):
        self.app.config["AGORA"] = dt

    def entrar(self, cim):
        self.c.post("/sair")
        return self.c.post("/entrar", data={"cim": cim, "senha": cim}, follow_redirects=True)

    def salvar(self, loja=None, ano=2027, confirmado="1", **campos):
        dados = {"ano": ano, "confirmado": confirmado, **campos}
        if loja is not None:
            dados["loja"] = loja
        return self.c.post("/minha-agenda", data=dados, follow_redirects=True)

    def registros(self, **filtro):
        conn = conectar(self.app.config["DATABASE"])
        conn.row_factory = sqlite3.Row
        where = " AND ".join(f"{k} = ?" for k in filtro) or "1"
        linhas = conn.execute(f"SELECT data, tipo, loja_id, rodada, alerta_placet FROM registro WHERE {where} "
                              f"ORDER BY data", list(filtro.values())).fetchall()
        conn.close()
        return linhas


class Datas(Base):
    def test_soberanas_assembleias(self):
        self.assertEqual(sorted(regras.assembleias(2027)),
                         [date(2027, 3, 13), date(2027, 6, 12), date(2027, 9, 11), date(2027, 12, 11)])
        self.assertEqual(sorted(regras.assembleias(2028))[0], date(2028, 3, 11))

    def test_fases_das_rodadas(self):
        with self.app.app_context():
            db = get_db()
            casos = [(datetime(2026, 12, 11), 2027, 1), (datetime(2027, 3, 12, 23), 2027, 1),
                     (datetime(2027, 3, 13), 2027, 2), (datetime(2027, 6, 12), 2027, 3),
                     (datetime(2026, 12, 11), 2028, 0), (datetime(2027, 12, 11), 2028, 1)]
            for momento, ano, fase in casos:
                self.assertEqual(regras.situacao(db, ano, momento).fase, fase, (momento, ano))


class Registro(Base):
    def test_paginas_publicas_sem_login(self):
        for url in ("/", "/auditoria", "/?ano=2027&vale=JURUA"):
            self.assertEqual(self.c.get(url).status_code, 200, url)
        self.assertEqual(self.c.get("/minha-agenda").status_code, 302)

    def test_registro_bloqueia_o_dia_no_mesmo_vale(self):
        self.entrar(VM2)
        r = self.salvar(novo_INICIACAO="2027-04-10")
        self.assertIn("Calendário salvo", r.get_data(as_text=True))
        self.entrar(VM1)   # mesma data, mesmo Vale (Acre): recusada
        r = self.salvar(novo_ELEVACAO="2027-04-10").get_data(as_text=True)
        self.assertIn("já está reservada no Vale do Acre", r)
        self.assertIn("Igualdade Acreana nº 02", r)
        self.entrar(SEC4)  # Vale do Juruá: permitida no mesmo dia (R4)
        self.assertIn("Calendário salvo", self.salvar(novo_EXALTACAO="2027-04-10").get_data(as_text=True))
        self.assertEqual(len(self.registros(data="2027-04-10")), 2)
        pub = self.c.get("/?ano=2027").get_data(as_text=True)
        self.assertIn("Igualdade Acreana nº 02", pub)
        self.assertIn("Libertadora Acreana", pub)

    def test_evento_da_grande_loja_bloqueia_os_dois_vales(self):
        self.entrar(GS)
        r = self.salvar(loja="gl", novo_GL="2027-05-01", novo_titulo_GL="Sessão conjunta")
        self.assertIn("Calendário salvo", r.get_data(as_text=True))
        for cim in (VM2, SEC4):
            self.entrar(cim)
            self.assertIn("já está reservada", self.salvar(novo_INICIACAO="2027-05-01").get_data(as_text=True))

    def test_soberana_assembleia_bloqueada(self):
        self.entrar(VM2)
        self.assertIn("Soberana Assembleia", self.salvar(novo_INICIACAO="2027-03-13").get_data(as_text=True))
        self.assertEqual(self.registros(), [])

    def test_primeira_rodada_uma_data_por_tipo_e_movimentacao_livre(self):
        self.entrar(VM2)
        self.salvar(novo_INICIACAO="2027-04-10")
        r = self.salvar(novo_INICIACAO="2027-04-17")   # o campo nem aparece, mas o servidor também recusa
        self.assertIn("Na 1ª rodada a Loja registra uma data de Iniciação", r.get_data(as_text=True))
        # ainda na 1ª rodada, inclui os tipos que faltavam e move a data já salva
        reg_id = self.registros_ids()[0]
        r = self.salvar(**{f"data_{reg_id}": "2027-04-24", "novo_ELEVACAO": "2027-05-08"})
        self.assertIn("1 data(s) registrada(s) e 1 alterada(s)", r.get_data(as_text=True))
        self.assertEqual([x["data"] for x in self.registros()], ["2027-04-24", "2027-05-08"])
        self.assertTrue(all(x["rodada"] == 1 for x in self.registros()))

    def registros_ids(self):
        conn = conectar(self.app.config["DATABASE"])
        ids = [r[0] for r in conn.execute("SELECT id FROM registro ORDER BY id")]
        conn.close()
        return ids

    def test_alerta_de_tipos_faltando_na_primeira_rodada(self):
        self.entrar(VM2)
        r = self.salvar(confirmado="", novo_INICIACAO="2027-04-10").get_data(as_text=True)
        self.assertIn("sem: Elevação, Exaltação, Evento de Grande Relevância para a Ordem", r)
        self.assertEqual(self.registros(), [])
        self.salvar(confirmado="1", novo_INICIACAO="2027-04-10")
        self.assertEqual(len(self.registros()), 1)

    def test_alerta_de_placet_nao_bloqueia(self):
        self.entrar(VM2)
        r = self.salvar(ano=2026, novo_INICIACAO="2026-12-19").get_data(as_text=True)
        self.assertIn("risco na expedição dos placets", r)
        self.assertEqual(self.registros()[0]["alerta_placet"], 1)
        r = self.salvar(ano=2026, novo_EGRO="2026-12-20")    # evento festivo: sem alerta
        self.assertEqual(self.registros(tipo="EGRO")[0]["alerta_placet"], 0)

    def test_permissoes(self):
        self.entrar(VM1)
        self.salvar(novo_INICIACAO="2027-04-10")
        reg_id = self.registros_ids()[0]
        self.entrar(VM2)
        self.assertEqual(self.c.get("/usuarios/").status_code, 403)
        r = self.c.post(f"/registro/{reg_id}/excluir", data={}, follow_redirects=True).get_data(as_text=True)
        self.assertIn("não tem permissão", r)
        self.assertEqual(len(self.registros()), 1)
        # a Loja 2 não abre o calendário da Loja 1 (abre o seu)
        self.assertIn("Igualdade Acreana", self.c.get(f"/minha-agenda?loja={self.lojas[1]}").get_data(as_text=True))

    def test_auditoria_publica_com_em_nome_de(self):
        self.entrar(GS)
        self.salvar(loja=str(self.lojas[2]), novo_INICIACAO="2027-04-10")
        reg_id = self.registros_ids()[0]
        self.salvar(loja=str(self.lojas[2]), **{f"data_{reg_id}": "2027-04-17"})
        self.c.post(f"/registro/{reg_id}/excluir", data={"loja": self.lojas[2], "ano": 2027})
        self.c.post("/sair")
        aud = self.c.get("/auditoria").get_data(as_text=True)
        for texto in ("Registrou", "Alterou", "Excluiu", "GRANDE SECRETÁRIO TESTE", "em nome da Loja",
                      "10/04/2027", "17/04/2027"):
            self.assertIn(texto, aud)

    def test_encerramento_antecipado_e_segunda_rodada(self):
        self.entrar(VM2)
        self.salvar(novo_INICIACAO="2027-04-10")
        conn = conectar(self.app.config["DATABASE"])
        conn.executemany("INSERT OR IGNORE INTO participacao (loja_id, ano, salvou_em) VALUES (?, 2027, ?)",
                         [(i, "2026-12-11 10:00:00") for i in self.lojas.values()])
        conn.commit()
        conn.close()
        with self.app.app_context():
            self.assertEqual(regras.situacao(get_db(), 2027).fase, 2)
        r = self.salvar(novo_INICIACAO="2027-04-17")   # 2ª rodada: segunda Iniciação
        self.assertIn("Calendário salvo", r.get_data(as_text=True))
        r = self.salvar(novo_INICIACAO="2027-04-24")   # terceira: só no registro livre
        self.assertIn("Na 2ª rodada", r.get_data(as_text=True))
        self.momento(datetime(2027, 6, 12, 9))         # registro livre
        self.assertIn("Calendário salvo", self.salvar(novo_INICIACAO="2027-07-03").get_data(as_text=True))
        self.assertEqual([x["rodada"] for x in self.registros()], [1, 2, 3])

    def test_disponibilidade(self):
        self.entrar(VM2)
        self.salvar(novo_INICIACAO="2027-04-10")
        self.entrar(VM1)
        j = self.c.get("/disponibilidade?data=2027-04-10").get_json()
        self.assertFalse(j["livre"])
        j = self.c.get("/disponibilidade?data=2026-12-15").get_json()
        self.assertTrue(j["livre"] and j["placet"])

    def test_primeiro_acesso_exige_troca_de_senha(self):
        with self.app.app_context():
            db = get_db()
            definir_titular(db, "SEC", self.lojas[2], "Secretário Novo", "5555")
            db.commit()
        r = self.entrar("5555")
        self.assertIn("Definir nova senha", r.get_data(as_text=True))

    def test_grande_secretario_troca_titular(self):
        self.entrar(GS)
        r = self.c.post("/usuarios/definir", data={"perfil": "VM", "loja_id": self.lojas[2], "nome": "novo vm",
                                                   "cim": "7777"}, follow_redirects=True)
        self.assertIn("NOVO VM agora é Venerável Mestre", r.get_data(as_text=True))
        r = self.entrar(VM2)
        self.assertIn("acesso foi encerrado", r.get_data(as_text=True))


if __name__ == "__main__":
    unittest.main()
