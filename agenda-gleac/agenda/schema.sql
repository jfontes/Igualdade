-- Agenda das Lojas da GLEAC. As regras estão em docs/REGRAS.md.

CREATE TABLE IF NOT EXISTS loja (
  id      INTEGER PRIMARY KEY,
  numero  INTEGER NOT NULL UNIQUE,
  nome    TEXT NOT NULL,
  vale    TEXT NOT NULL CHECK (vale IN ('ACRE', 'JURUA')),
  ativa   INTEGER NOT NULL DEFAULT 1
);

-- Pessoa que entra no sistema (CIM + senha, como na área restrita da GLEAC). As funções ficam em "funcao".
CREATE TABLE IF NOT EXISTS usuario (
  id            INTEGER PRIMARY KEY,
  nome          TEXT NOT NULL,
  cim           TEXT NOT NULL UNIQUE,
  senha_hash    TEXT NOT NULL,
  trocar_senha  INTEGER NOT NULL DEFAULT 1,
  criado_em     TEXT NOT NULL
);

-- Função de cada pessoa (R14). loja_id = 0 nas funções da Grande Loja (Grão-Mestre e Grande Secretário).
-- Cada função tem um único titular: a Loja tem um Venerável e um Secretário.
CREATE TABLE IF NOT EXISTS funcao (
  id          INTEGER PRIMARY KEY,
  usuario_id  INTEGER NOT NULL REFERENCES usuario(id) ON DELETE CASCADE,
  perfil      TEXT NOT NULL CHECK (perfil IN ('VM', 'SEC', 'GM', 'GS')),
  loja_id     INTEGER NOT NULL DEFAULT 0,
  UNIQUE (perfil, loja_id)
);

-- Data registrada na agenda. loja_id NULL = evento da Grande Loja.
CREATE TABLE IF NOT EXISTS registro (
  id             INTEGER PRIMARY KEY,
  data           TEXT NOT NULL,
  ano            INTEGER NOT NULL,
  tipo           TEXT NOT NULL CHECK (tipo IN ('INICIACAO', 'ELEVACAO', 'EXALTACAO', 'EGRO', 'GL')),
  loja_id        INTEGER REFERENCES loja(id),
  titulo         TEXT,
  rodada         INTEGER,            -- 1, 2 ou 3 (registro livre); NULL nos eventos da Grande Loja
  alerta_placet  INTEGER NOT NULL DEFAULT 0,
  criado_em      TEXT NOT NULL,
  criado_por     INTEGER REFERENCES usuario(id) ON DELETE SET NULL,
  alterado_em    TEXT
);
CREATE INDEX IF NOT EXISTS ix_registro_ano ON registro (ano, data);
CREATE INDEX IF NOT EXISTS ix_registro_loja ON registro (loja_id, ano, tipo);

-- Dia ocupado em cada Vale (R3, R4, R10). A chave primária garante, no próprio banco,
-- que nunca haverá dois eventos no mesmo dia e Vale, mesmo com duas Lojas salvando ao mesmo tempo.
CREATE TABLE IF NOT EXISTS ocupacao (
  data         TEXT NOT NULL,
  vale         TEXT NOT NULL,
  registro_id  INTEGER NOT NULL REFERENCES registro(id) ON DELETE CASCADE,
  PRIMARY KEY (data, vale)
);

-- Lojas que já salvaram seu calendário na 1ª rodada de cada ano (encerramento antecipado, R8).
CREATE TABLE IF NOT EXISTS participacao (
  loja_id    INTEGER NOT NULL REFERENCES loja(id),
  ano        INTEGER NOT NULL,
  salvou_em  TEXT NOT NULL,
  PRIMARY KEY (loja_id, ano)
);

-- Auditoria pública (R15, R16). Guarda os textos da época: continua legível mesmo depois
-- de o registro ser excluído ou de a pessoa deixar a função.
CREATE TABLE IF NOT EXISTS auditoria (
  id               INTEGER PRIMARY KEY,
  quando           TEXT NOT NULL,
  acao             TEXT NOT NULL CHECK (acao IN ('REGISTROU', 'ALTEROU', 'EXCLUIU')),
  registro_id      INTEGER,
  usuario_id       INTEGER,
  usuario_nome     TEXT NOT NULL,
  usuario_funcao   TEXT NOT NULL,
  em_nome_de       INTEGER NOT NULL DEFAULT 0,
  loja_id          INTEGER,
  loja_nome        TEXT NOT NULL,
  tipo             TEXT NOT NULL,
  rodada           INTEGER,
  data             TEXT NOT NULL,
  data_anterior    TEXT,
  titulo           TEXT,
  titulo_anterior  TEXT,
  alerta_placet    INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS ix_auditoria_quando ON auditoria (quando DESC);
