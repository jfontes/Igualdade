# Agenda das Lojas — GLEAC

Aplicação web em **Flask + SQLite** para a **Grande Loja Maçônica do Estado do Acre**. Nela as Lojas registram as datas das sessões magnas (Iniciação, Elevação e Exaltação) e dos Eventos de Grande Relevância para a Ordem, sem choque de datas. Funciona no navegador e no celular, onde pode ser instalada na tela inicial (PWA). Segue o mesmo padrão dos sistemas Igualdade e Bodes.

Todas as regras estão em **[docs/REGRAS.md](docs/REGRAS.md)**. O número de cada regra (R1, R2…) aparece nos comentários do código.

## Como funciona

- **Agenda pública** (`/`): qualquer pessoa vê, sem login, o calendário do ano por mês, com filtro por Vale. A página também mostra em que rodada o ano está e quais Lojas já salvaram seu calendário.
- **Auditoria pública** (`/auditoria`): mostra quem registrou, alterou e excluiu cada data, e quando. Indica também quando o Grão-Mestre ou o Grande Secretário agiu em nome de uma Loja.
- **Área restrita** (`/entrar`, com CIM e senha): o Venerável Mestre e o Secretário veem o calendário da própria Loja numa única tela.
  - Escolhem as datas e salvam com um clique.
  - Ao escolher a data, o sistema avisa na hora se ela está livre no Vale e se há risco na expedição dos placets (menos de 15 dias).
  - Na 1ª rodada, se faltar algum tipo de evento, o sistema avisa antes de salvar.
- **Grão-Mestre e Grande Secretário**:
  - abrem o calendário de qualquer Loja, para registrar quando a Loja manda prancha, e o da Grande Loja;
  - definem, em **Usuários**, o Venerável e o Secretário de cada Loja.

A regra de um evento por dia em cada Vale é garantida pelo próprio banco (tabela `ocupacao`). Assim, mesmo que duas Lojas salvem a mesma data no mesmo segundo, só a primeira fica com o dia.

## Estrutura

```
agenda/
  __init__.py    aplicação (create_app)
  config.py      Grande Loja, Vales, as 17 Lojas, tipos de evento, perfis e parâmetros (15 dias, implantação)
  schema.sql     tabelas: loja, usuario, funcao, registro, ocupacao, participacao, auditoria
  db.py          conexão SQLite e criação automática do banco
  regras.py      Soberanas Assembleias, rodadas, validação, gravação e auditoria
  auth.py        login (CIM + senha), troca de senha obrigatória
  publico.py     agenda e auditoria públicas
  calendario.py  calendário da Loja / Grande Loja (área restrita) e consulta de data livre
  usuarios.py    Venerável e Secretário de cada Loja, Grão-Mestre e Grande Secretário; comando criar-admin
  templates/     páginas HTML
  static/        CSS, JS, brasão, ícones, manifest e service worker
tests/           testes das regras e das telas
docs/REGRAS.md   regras (base do ato normativo)
deploy/          instalação, atualização e backup no PythonAnywhere
```

## Rodar no computador

```bash
pip install -r requirements.txt
flask --app agenda criar-admin --cim 12345 --nome "NOME DO GRANDE SECRETÁRIO"
flask --app agenda run --debug      # http://127.0.0.1:5000
python -m unittest discover -s tests
```

O banco é criado na primeira execução, já com as 17 Lojas. Entre com o CIM; a senha inicial é o próprio CIM. Em **Usuários**, cadastre o Venerável e o Secretário de cada Loja (nome e CIM).

## Publicar no PythonAnywhere

No console *Bash*, com o projeto já clonado:

```bash
bash <pasta do projeto>/deploy/instalar.sh     # ambiente, dependências, banco, Grande Secretário e config da aba Web
bash <pasta do projeto>/deploy/atualizar.sh    # nas próximas versões (faz backup antes)
```

## Brasão

Os arquivos `agenda/static/brasao.png` (512×512) e `brasao-192.png` são **provisórios**. Substitua-os pelo brasão oficial da GLEAC, em PNG com fundo transparente, mantendo os mesmos nomes. Faça o mesmo com `icon-192.png` e `icon-512.png`, os ícones do aplicativo no celular (de preferência com fundo azul-marinho). Depois, troque `agenda-gleac-v1` por `v2` em `agenda/static/sw.js` para os celulares baixarem as imagens novas.
