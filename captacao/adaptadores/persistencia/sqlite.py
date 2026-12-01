"""Adaptador de persistência em SQLite: imóveis, histórico de mudanças, coletas e análise.

Único lugar do sistema com SQL. Implementa as portas de repositório (aplicacao/portas.py).
"""
import json
import re
import sqlite3
from datetime import datetime
from typing import Iterable, List, Optional

from ...dominio.modelo import ImovelCaptado
from ...dominio.normaliza import chave, chave_endereco

ESQUEMA = """
CREATE TABLE IF NOT EXISTS imoveis (
  id INTEGER PRIMARY KEY,
  fonte TEXT NOT NULL, id_fonte TEXT NOT NULL, recorte TEXT,
  uf TEXT, cidade TEXT, bairro TEXT, endereco TEXT,
  preco REAL, valor_avaliacao REAL, desconto_pct REAL, modalidade TEXT,
  tipo TEXT, area_privativa REAL, area_terreno REAL, area_total REAL, descricao TEXT, link TEXT, data_fonte TEXT,
  categoria TEXT, alertas TEXT,
  chave_endereco TEXT,
  situacao TEXT NOT NULL DEFAULT 'ativo',      -- ativo | saiu_da_lista
  estagio TEXT NOT NULL DEFAULT 'identificado', -- identificado | analisar | depois | descartado
  primeira_vez TEXT NOT NULL, ultima_vez TEXT NOT NULL,
  UNIQUE (fonte, id_fonte)
);
CREATE INDEX IF NOT EXISTS ix_imoveis_chave ON imoveis (chave_endereco);
CREATE TABLE IF NOT EXISTS historico (
  id INTEGER PRIMARY KEY, imovel_id INTEGER NOT NULL REFERENCES imoveis(id),
  coleta_id INTEGER NOT NULL, quando TEXT NOT NULL,
  evento TEXT NOT NULL,                         -- novo | alterado | saiu_da_lista | voltou
  campo TEXT, valor_antigo TEXT, valor_novo TEXT
);
CREATE TABLE IF NOT EXISTS triagens (            -- toda mudança de estágio; nunca apagar
  id INTEGER PRIMARY KEY, imovel_id INTEGER NOT NULL REFERENCES imoveis(id),
  de TEXT NOT NULL, para TEXT NOT NULL, nota TEXT, quando TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_triagens_imovel ON triagens (imovel_id);
CREATE TABLE IF NOT EXISTS investigacao (        -- checklist; cada mudança é uma linha nova
  id INTEGER PRIMARY KEY, imovel_id INTEGER NOT NULL REFERENCES imoveis(id),
  item TEXT NOT NULL, status TEXT NOT NULL, nota TEXT, quando TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_investigacao_imovel ON investigacao (imovel_id, item);
CREATE TABLE IF NOT EXISTS anexos (              -- arquivos enviados à mão (matrícula, edital...)
  id INTEGER PRIMARY KEY, imovel_id INTEGER NOT NULL REFERENCES imoveis(id),
  tipo TEXT NOT NULL, nome_original TEXT NOT NULL, arquivo TEXT NOT NULL,
  tamanho INTEGER NOT NULL, sha256 TEXT NOT NULL, quando TEXT NOT NULL, leitura TEXT
);
CREATE INDEX IF NOT EXISTS ix_anexos_imovel ON anexos (imovel_id);
CREATE TABLE IF NOT EXISTS anexo_paginas (       -- texto extraído de cada página dos PDFs
  anexo_id INTEGER NOT NULL REFERENCES anexos(id), pagina INTEGER NOT NULL, texto TEXT NOT NULL,
  PRIMARY KEY (anexo_id, pagina)
);
CREATE TABLE IF NOT EXISTS simulacoes (          -- simulações salvas; a mais recente vale
  id INTEGER PRIMARY KEY, imovel_id INTEGER NOT NULL REFERENCES imoveis(id),
  premissas TEXT NOT NULL, resultado TEXT NOT NULL, quando TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_simulacoes_imovel ON simulacoes (imovel_id);
CREATE TABLE IF NOT EXISTS leiloes (             -- dados de leilão do anúncio, como vieram da fonte
  imovel_id INTEGER PRIMARY KEY REFERENCES imoveis(id),
  tipo_venda TEXT, leilao TEXT, lote TEXT, comitente TEXT, leiloeiro TEXT, ocupacao TEXT,
  matricula TEXT, cartorio TEXT, processo TEXT, vara TEXT, comissao_pct REAL, incremento REAL
);
CREATE TABLE IF NOT EXISTS pracas (
  imovel_id INTEGER NOT NULL REFERENCES imoveis(id), numero INTEGER NOT NULL,
  data TEXT, valor REAL, PRIMARY KEY (imovel_id, numero)
);
CREATE INDEX IF NOT EXISTS ix_pracas_data ON pracas (data);
CREATE TABLE IF NOT EXISTS documentos_fonte (    -- links de edital/matrícula publicados pela fonte
  imovel_id INTEGER NOT NULL REFERENCES imoveis(id), tipo TEXT NOT NULL, url TEXT NOT NULL, rotulo TEXT,
  PRIMARY KEY (imovel_id, url)
);
CREATE TABLE IF NOT EXISTS pareceres (           -- pareceres preliminares gerados por IA; nada é apagado
  id INTEGER PRIMARY KEY, imovel_id INTEGER NOT NULL REFERENCES imoveis(id), modelo TEXT NOT NULL,
  parecer TEXT NOT NULL, uso TEXT, documentos TEXT, quando TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_pareceres_imovel ON pareceres (imovel_id);
CREATE TABLE IF NOT EXISTS regras_edital (       -- regras gerais de um edital, lidas uma vez (pelo conteúdo do PDF)
  id INTEGER PRIMARY KEY, sha256 TEXT NOT NULL, modelo TEXT NOT NULL, regras TEXT NOT NULL, uso TEXT, quando TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_regras_edital_sha ON regras_edital (sha256);
CREATE TABLE IF NOT EXISTS editais_caixa (       -- editais da Caixa já consultados (para não baixar de novo)
  codigo TEXT PRIMARY KEY, existe INTEGER NOT NULL, url TEXT, imoveis INTEGER, quando TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS tarefas (             -- o que falta apurar: perguntas do parecer e tarefas da pessoa
  id INTEGER PRIMARY KEY, imovel_id INTEGER NOT NULL REFERENCES imoveis(id), chave TEXT NOT NULL, texto TEXT NOT NULL,
  origem TEXT NOT NULL, feita INTEGER NOT NULL DEFAULT 0, quando TEXT NOT NULL, UNIQUE (imovel_id, chave)
);
CREATE TABLE IF NOT EXISTS paginas_caixa (        -- página do imóvel na Caixa, lida sob demanda (texto das formas de pagamento)
  imovel_id INTEGER PRIMARY KEY REFERENCES imoveis(id), url TEXT NOT NULL, quando TEXT NOT NULL,
  situacao_site TEXT, formas TEXT, despesas TEXT, erro TEXT
);
CREATE TABLE IF NOT EXISTS condicoes_pagamento (  -- evidências de condição de pagamento (derivadas: refeitas a cada leitura)
  id INTEGER PRIMARY KEY, imovel_id INTEGER NOT NULL REFERENCES imoveis(id),
  condicao TEXT NOT NULL, valor TEXT NOT NULL, trecho TEXT NOT NULL,
  origem TEXT NOT NULL, referencia TEXT, geral INTEGER NOT NULL DEFAULT 0, quando TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_condicoes_imovel ON condicoes_pagamento (imovel_id);
CREATE TABLE IF NOT EXISTS grupos_imovel (        -- mesmo imóvel anunciado em portais diferentes (derivado: refeito a cada coleta)
  imovel_id INTEGER PRIMARY KEY REFERENCES imoveis(id), grupo INTEGER NOT NULL, motivo TEXT NOT NULL, quando TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_grupos_grupo ON grupos_imovel (grupo);
CREATE TABLE IF NOT EXISTS pagamento_imovel (     -- resumo consolidado por imóvel, para filtro e selos
  imovel_id INTEGER PRIMARY KEY REFERENCES imoveis(id),
  financiamento TEXT NOT NULL, fgts TEXT NOT NULL, parcelamento TEXT NOT NULL, a_vista TEXT NOT NULL,
  somente_a_vista INTEGER NOT NULL DEFAULT 0, quando TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS coletas (
  id INTEGER PRIMARY KEY, fonte TEXT, recorte TEXT, origem TEXT, quando TEXT,
  total INTEGER, novos INTEGER, alterados INTEGER, saidos INTEGER, avisos INTEGER
);
CREATE TABLE IF NOT EXISTS execucoes_coleta (   -- auditoria do job (1 linha = 1 chamada do script/tela,
  id INTEGER PRIMARY KEY,                       -- não 1 por recorte como em "coletas")
  fonte TEXT NOT NULL, escopo TEXT NOT NULL, origem TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'rodando',       -- rodando | ok | erro
  iniciada_em TEXT NOT NULL, concluida_em TEXT,
  total INTEGER, novos INTEGER, alterados INTEGER, saidos INTEGER, avisos INTEGER,
  erro TEXT
);
"""
CAMPOS = ("uf", "cidade", "bairro", "endereco", "preco", "valor_avaliacao", "desconto_pct",
          "modalidade", "tipo", "area_privativa", "area_terreno", "area_total", "descricao", "link", "data_fonte",
          "categoria", "alertas")


# Colunas acrescentadas depois da primeira versão: (tabela, coluna, tipo SQL).
# Base antiga ganha a coluna vazia; o valor é preenchido na próxima coleta ou por
# ferramentas/reprocessar_descricao.py.
COLUNAS_NOVAS = [
    ("imoveis", "area_total", "REAL"),
    ("imoveis", "categoria", "TEXT"),
    ("imoveis", "alertas", "TEXT"),
    ("anexos", "leitura", "TEXT"),        # lido | sem_texto | erro | desligada | imagem
    ("imoveis", "recorte", "TEXT"),       # parte da fonte em que o imóvel apareceu (ex.: UF)
]


# Tabelas criadas depois da primeira versão (o CREATE está em ESQUEMA).
TABELAS_NOVAS = ("triagens", "investigacao", "anexos", "simulacoes", "anexo_paginas", "leiloes", "pracas",
                 "documentos_fonte", "pareceres", "regras_edital", "editais_caixa", "tarefas", "execucoes_coleta",
                 "paginas_caixa", "condicoes_pagamento", "pagamento_imovel",
                 "grupos_imovel")


def conectar(caminho: str) -> sqlite3.Connection:
    con = sqlite3.connect(caminho, timeout=10)
    con.row_factory = sqlite3.Row
    _copiar_se_for_migrar(con, caminho)
    con.executescript(ESQUEMA)
    for t, c, tipo in _colunas_faltando(con):
        con.execute(f"ALTER TABLE {t} ADD COLUMN {c} {tipo}")
    # dados antigos: antes da coluna recorte só havia a Caixa, coletada por UF
    con.execute("UPDATE imoveis SET recorte=uf WHERE recorte IS NULL AND fonte='caixa'")
    con.commit()
    return con


def _colunas_faltando(con):
    return [(t, c, tipo) for t, c, tipo in COLUNAS_NOVAS
            if c not in {r["name"] for r in con.execute(f"PRAGMA table_info({t})")}]


def _copiar_se_for_migrar(con, caminho: str) -> None:
    """Base existente que vai ganhar tabela ou coluna nova: copia antes de mexer."""
    tabelas = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    if caminho == ":memory:" or "imoveis" not in tabelas:   # base nova: nada a preservar
        return
    if not (set(TABELAS_NOVAS) - tabelas or _colunas_faltando(con)):
        return
    destino = f"{caminho}.antes_migracao_{datetime.now():%Y%m%d_%H%M%S}"
    with sqlite3.connect(destino) as copia:
        con.backup(copia)
    copia.close()


_CAMPOS_LEILAO = ("tipo_venda", "leilao", "lote", "comitente", "leiloeiro", "ocupacao", "matricula", "cartorio",
                  "processo", "vara", "comissao_pct", "incremento")


def _gravar_leilao(con, imovel_id: int, lei) -> None:
    """Substitui os dados de leilão do anúncio pelos da coleta (são da fonte, não de pessoas)."""
    if lei is None:
        return
    con.execute(f"INSERT OR REPLACE INTO leiloes (imovel_id, {', '.join(_CAMPOS_LEILAO)}) "
                f"VALUES ({', '.join('?' * (len(_CAMPOS_LEILAO) + 1))})",
                [imovel_id] + [getattr(lei, c) for c in _CAMPOS_LEILAO])
    con.execute("DELETE FROM pracas WHERE imovel_id=?", (imovel_id,))
    con.executemany("INSERT OR REPLACE INTO pracas (imovel_id, numero, data, valor) VALUES (?,?,?,?)",
                    [(imovel_id, p.numero, p.data, p.valor) for p in lei.pracas])
    con.execute("DELETE FROM documentos_fonte WHERE imovel_id=?", (imovel_id,))
    con.executemany("INSERT OR IGNORE INTO documentos_fonte (imovel_id, tipo, url, rotulo) VALUES (?,?,?,?)",
                    [(imovel_id, doc.tipo, doc.url, doc.rotulo) for doc in lei.documentos])


def _gravar_coleta(con, fonte: str, recorte: str, origem: str,
                   imoveis: Iterable[ImovelCaptado], n_avisos: int = 0, agora: Optional[str] = None,
                   marcar_saidos: bool = True) -> dict:
    """Compara a coleta com a base. `recorte` (ex.: 'SP') limita quem pode ser marcado
    como 'saiu_da_lista': só imóveis da mesma fonte e do mesmo recorte."""
    agora = agora or datetime.now().isoformat(timespec="seconds")
    imoveis = list(imoveis)
    cur = con.execute("INSERT INTO coletas (fonte, recorte, origem, quando, total, avisos) "
                      "VALUES (?,?,?,?,?,?)", (fonte, recorte, origem, agora, len(imoveis), n_avisos))
    coleta = cur.lastrowid
    novos = alterados = 0
    vistos = set()

    def hist(imovel_id, evento, campo=None, antigo=None, novo=None):
        con.execute("INSERT INTO historico (imovel_id, coleta_id, quando, evento, campo, "
                    "valor_antigo, valor_novo) VALUES (?,?,?,?,?,?,?)",
                    (imovel_id, coleta, agora, evento, campo,
                     None if antigo is None else str(antigo), None if novo is None else str(novo)))

    for im in imoveis:
        if im.id_fonte in vistos:        # repetido dentro do mesmo arquivo
            continue
        vistos.add(im.id_fonte)
        d = im.como_dict()
        ch = chave_endereco(im.uf, im.cidade, im.endereco)
        atual = con.execute("SELECT * FROM imoveis WHERE fonte=? AND id_fonte=?",
                            (im.fonte, im.id_fonte)).fetchone()
        if atual is None:
            cols = ("fonte", "id_fonte", "recorte") + CAMPOS + ("chave_endereco", "primeira_vez", "ultima_vez")
            vals = [im.fonte, im.id_fonte, recorte] + [d[c] for c in CAMPOS] + [ch, agora, agora]
            cur = con.execute(f"INSERT INTO imoveis ({','.join(cols)}) "
                              f"VALUES ({','.join('?' * len(cols))})", vals)
            hist(cur.lastrowid, "novo")
            _gravar_leilao(con, cur.lastrowid, im.leilao)
            novos += 1
            continue
        mudou = False
        for campo in ImovelCaptado.CAMPOS_MONITORADOS:
            if atual[campo] != d[campo]:
                hist(atual["id"], "alterado", campo, atual[campo], d[campo])
                mudou = True
        if atual["situacao"] == "saiu_da_lista":
            hist(atual["id"], "voltou")
            mudou = True
        alterados += mudou
        sets = ",".join(f"{c}=?" for c in CAMPOS)
        con.execute(f"UPDATE imoveis SET {sets}, recorte=?, chave_endereco=?, situacao='ativo', ultima_vez=? "
                    "WHERE id=?", [d[c] for c in CAMPOS] + [recorte, ch, agora, atual["id"]])
        _gravar_leilao(con, atual["id"], im.leilao)

    saidos = 0
    if imoveis and marcar_saidos:   # coleta vazia não derruba a base inteira: provável falha da fonte
        for r in con.execute("SELECT id, id_fonte FROM imoveis WHERE fonte=? AND recorte=? "
                             "AND situacao='ativo'", (fonte, recorte)).fetchall():
            if r["id_fonte"] not in vistos:
                con.execute("UPDATE imoveis SET situacao='saiu_da_lista' WHERE id=?", (r["id"],))
                hist(r["id"], "saiu_da_lista")
                saidos += 1
    con.execute("UPDATE coletas SET novos=?, alterados=?, saidos=? WHERE id=?",
                (novos, alterados, saidos, coleta))
    con.commit()
    return {"coleta": coleta, "total": len(vistos), "novos": novos,
            "alterados": alterados, "saidos": saidos, "avisos": n_avisos}


def _possiveis_duplicados(con) -> List[list]:
    """Grupos de imóveis ativos com o mesmo endereço normalizado. Sugestão, não certeza."""
    grupos = []
    for g in con.execute("SELECT chave_endereco FROM imoveis WHERE situacao='ativo' "
                         "AND chave_endereco NOT LIKE '%|' GROUP BY chave_endereco "
                         "HAVING COUNT(*)>1").fetchall():
        grupos.append([dict(r) for r in con.execute(
            "SELECT id, fonte, id_fonte, cidade, endereco, preco FROM imoveis "
            "WHERE chave_endereco=? AND situacao='ativo'", (g[0],))])
    return grupos


class RepositorioSQLite:
    """Implementa as portas de repositório sobre um arquivo SQLite. Use com `with`."""

    def __init__(self, caminho: str, migrar: bool = True):
        """migrar=False abre sem conferir o esquema (para requisições, depois de migrado na partida)."""
        self.caminho = caminho
        if migrar:
            self.con = conectar(caminho)
        else:
            self.con = sqlite3.connect(caminho, timeout=10)
            self.con.row_factory = sqlite3.Row

    def close(self) -> None:
        self.con.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    def gravar_coleta(self, fonte: str, recorte: str, origem: str, imoveis: Iterable[ImovelCaptado],
                      n_avisos: int = 0, agora: Optional[str] = None, marcar_saidos: bool = True) -> dict:
        """Compara a coleta com a base. Só imóveis da mesma fonte e do mesmo recorte
        podem ser marcados como 'saiu_da_lista', e só se a coleta foi completa."""
        return _gravar_coleta(self.con, fonte, recorte, origem, imoveis, n_avisos, agora, marcar_saidos)

    def gravar_avulso(self, imovel: ImovelCaptado, origem: str, agora: Optional[str] = None) -> int:
        """Grava um imóvel importado por link, sem marcar os outros como 'saiu da lista'."""
        _gravar_coleta(self.con, imovel.fonte, imovel.uf, origem, [imovel], 0, agora, marcar_saidos=False)
        return self.con.execute("SELECT id FROM imoveis WHERE fonte=? AND id_fonte=?",
                                (imovel.fonte, imovel.id_fonte)).fetchone()[0]

    # ------------------------------------------------------------- auditoria do job de coleta
    def iniciar_execucao_coleta(self, fonte: str, escopo: str, origem: str, agora: Optional[str] = None) -> int:
        agora = agora or datetime.now().isoformat(timespec="seconds")
        cur = self.con.execute(
            "INSERT INTO execucoes_coleta (fonte, escopo, origem, status, iniciada_em) VALUES (?,?,?,'rodando',?)",
            (fonte, escopo, origem, agora))
        self.con.commit()
        return cur.lastrowid

    def concluir_execucao_coleta(self, id_: int, *, total: int, novos: int, alterados: int, saidos: int,
                                 avisos: int, erro: Optional[str] = None, agora: Optional[str] = None) -> None:
        agora = agora or datetime.now().isoformat(timespec="seconds")
        self.con.execute(
            "UPDATE execucoes_coleta SET status='ok', concluida_em=?, total=?, novos=?, alterados=?, "
            "saidos=?, avisos=?, erro=? WHERE id=?",
            (agora, total, novos, alterados, saidos, avisos, erro, id_))
        self.con.commit()

    def falhar_execucao_coleta(self, id_: int, erro: str, agora: Optional[str] = None) -> None:
        agora = agora or datetime.now().isoformat(timespec="seconds")
        self.con.execute(
            "UPDATE execucoes_coleta SET status='erro', concluida_em=?, erro=? WHERE id=?",
            (agora, erro, id_))
        self.con.commit()

    def historico_execucoes(self, limite: int = 100) -> List[dict]:
        return [dict(r) for r in self.con.execute(
            "SELECT * FROM execucoes_coleta ORDER BY id DESC LIMIT ?", (limite,))]

    def status_execucoes(self) -> dict:
        """Última execução de cada fonte, pros cards de status (nunca rodou = fonte ausente)."""
        linhas = self.con.execute(
            "SELECT * FROM execucoes_coleta WHERE id IN "
            "(SELECT MAX(id) FROM execucoes_coleta GROUP BY fonte)").fetchall()
        return {r["fonte"]: dict(r) for r in linhas}

    def possiveis_duplicados(self) -> List[list]:
        return _possiveis_duplicados(self.con)

    # ------------------------------------------------------------------ consulta
    # Colunas devolvidas para a tela; a nota é a da triagem mais recente.
    _COLUNAS_IMOVEL = """
      id, fonte, id_fonte, recorte, uf, cidade, bairro, endereco, preco, valor_avaliacao, desconto_pct,
      modalidade, tipo, categoria, area_privativa, area_terreno, area_total, link, data_fonte,
      alertas, situacao, estagio, primeira_vez, ultima_vez,
      (SELECT nota FROM triagens t WHERE t.imovel_id = imoveis.id ORDER BY t.id DESC LIMIT 1) AS nota,
      (SELECT tipo_venda FROM leiloes l WHERE l.imovel_id = imoveis.id) AS tipo_venda,
      (SELECT ocupacao FROM leiloes l WHERE l.imovel_id = imoveis.id) AS ocupacao,
      (SELECT comitente FROM leiloes l WHERE l.imovel_id = imoveis.id) AS comitente,
      (SELECT MIN(data) FROM pracas p WHERE p.imovel_id = imoveis.id AND p.data >= strftime('%Y-%m-%dT%H:%M', 'now', 'localtime')) AS proxima_praca,
      (SELECT valor FROM pracas p WHERE p.imovel_id = imoveis.id AND p.data >= strftime('%Y-%m-%dT%H:%M', 'now', 'localtime') ORDER BY p.data LIMIT 1)
        AS proxima_praca_valor,
      (EXISTS(SELECT 1 FROM pracas p WHERE p.imovel_id = imoveis.id)
       AND NOT EXISTS(SELECT 1 FROM pracas p WHERE p.imovel_id = imoveis.id
                      AND p.data >= strftime('%Y-%m-%dT%H:%M', 'now', 'localtime')))
        AS leilao_encerrado,
      (SELECT financiamento FROM pagamento_imovel pg WHERE pg.imovel_id = imoveis.id) AS pg_financiamento,
      (SELECT fgts FROM pagamento_imovel pg WHERE pg.imovel_id = imoveis.id) AS pg_fgts,
      (SELECT parcelamento FROM pagamento_imovel pg WHERE pg.imovel_id = imoveis.id) AS pg_parcelamento,
      (SELECT somente_a_vista FROM pagamento_imovel pg WHERE pg.imovel_id = imoveis.id) AS pg_somente_a_vista,
      (SELECT motivo FROM grupos_imovel g WHERE g.imovel_id = imoveis.id) AS repetido_motivo,
      (SELECT group_concat(o.fonte || '|' || o.id || '|' || COALESCE(o.link, ''), char(10))
         FROM grupos_imovel g1 JOIN grupos_imovel g2 ON g2.grupo = g1.grupo AND g2.imovel_id <> g1.imovel_id
         JOIN imoveis o ON o.id = g2.imovel_id WHERE g1.imovel_id = imoveis.id) AS outros_anuncios
    """
    _ORDENS = {   # nulos sempre no fim; id desempata para a paginação ser estável
        "desconto": "desconto_pct IS NULL, desconto_pct DESC, id",
        "preco": "preco IS NULL, preco ASC, id",
        "area_terreno": "area_terreno IS NULL, area_terreno DESC, id",
        "recente": "primeira_vez DESC, id DESC",
        "leilao": "proxima_praca IS NULL, proxima_praca ASC, id",
        "entrada": "(SELECT MAX(t.id) FROM triagens t WHERE t.imovel_id = imoveis.id) DESC, id DESC",  # pilha
    }

    @staticmethod
    def _imovel(r) -> dict:
        d = dict(r)
        d["alertas"] = [a for a in (d.get("alertas") or "").split(",") if a]
        d["leilao_encerrado"] = bool(d.get("leilao_encerrado"))
        d["outros_anuncios"] = [dict(zip(("fonte", "id", "link"), (p.split("|", 2) + ["", ""])[:3]))
                                for p in (d.get("outros_anuncios") or "").split("\n") if p]
        for o in d["outros_anuncios"]:
            o["id"] = int(o["id"]) if str(o["id"]).isdigit() else None
        return d

    def listar_imoveis(self, f) -> tuple:
        """(total, página de imóveis) para um FiltroImoveis. Só imóveis ativos, exceto na busca por
        número/endereço: aí também os que saíram da lista da fonte (a tela mostra o aviso)."""
        self.con.create_function("chave", 1, chave, deterministic=True)
        where, args = ([] if f.busca else ["situacao = 'ativo'"]), []
        def em(coluna, valores):
            where.append(f"{coluna} IN ({','.join('?' * len(valores))})"); args.extend(valores)
        if f.estagio:
            where.append("estagio = ?"); args.append(f.estagio)
        if f.fontes:
            em("fonte", f.fontes)
        if f.uf:
            where.append("uf = ?"); args.append(f.uf)
        if f.modalidades:
            em("modalidade", f.modalidades)
        if f.categorias:
            em("categoria", f.categorias)
        if f.cidades:
            where.append("(" + " OR ".join("chave(cidade) LIKE ?" for _ in f.cidades) + ")")
            args.extend(f"%{chave(c)}%" for c in f.cidades)
        if f.tipo:
            where.append("chave(COALESCE(tipo, '')) LIKE ?"); args.append(f"%{chave(f.tipo)}%")
        for valor, expr in ((f.preco_min, "preco >= ?"), (f.preco_max, "preco <= ?"),
                            (f.desconto_min, "desconto_pct >= ?"), (f.area_terreno_min, "area_terreno >= ?")):
            if valor is not None:
                where.append(expr); args.append(valor)
        if f.sem_alertas:
            where.append("COALESCE(alertas, '') = ''")
        for marcado, coluna in ((f.financiamento, "financiamento"), (f.fgts, "fgts"), (f.parcelamento, "parcelamento")):
            if marcado:     # só o que a fonte diz expressamente; conflito e não informado ficam de fora
                where.append(f"EXISTS(SELECT 1 FROM pagamento_imovel pg WHERE pg.imovel_id = imoveis.id "
                             f"AND pg.{coluna} = 'permitido')")
        if not f.mostrar_repetidos and not f.busca:   # mesmo imóvel em outro portal: aparece uma vez (o de menor id)
            where.append("NOT EXISTS(SELECT 1 FROM grupos_imovel g WHERE g.imovel_id = imoveis.id AND g.grupo <> imoveis.id)")
        if not f.mostrar_leiloes_encerrados:
            where.append("""NOT (EXISTS(SELECT 1 FROM pracas p WHERE p.imovel_id = imoveis.id)
                             AND NOT EXISTS(SELECT 1 FROM pracas p WHERE p.imovel_id = imoveis.id
                                            AND p.data >= strftime('%Y-%m-%dT%H:%M', 'now', 'localtime')))""")
        if f.busca:
            partes, args_busca = [], []
            termo_chave = chave(f.busca)
            if termo_chave:
                partes.append("(chave(endereco) LIKE ? OR chave(COALESCE(bairro, '')) LIKE ?)")
                args_busca.extend([f"%{termo_chave}%"] * 2)
            digitos = re.sub(r"\D", "", f.busca)
            if digitos:
                partes.append("""(id_fonte LIKE ? OR EXISTS(
                    SELECT 1 FROM leiloes l WHERE l.imovel_id = imoveis.id
                    AND (REPLACE(REPLACE(COALESCE(l.matricula, ''), '.', ''), '-', '') LIKE ?
                         OR REPLACE(REPLACE(COALESCE(l.processo, ''), '.', ''), '-', '') LIKE ?)))""")
                args_busca.extend([f"%{digitos}%"] * 3)
            if partes:
                where.append("(" + " OR ".join(partes) + ")"); args.extend(args_busca)
        cond = " AND ".join(where) or "1"
        total = self.con.execute(f"SELECT COUNT(*) FROM imoveis WHERE {cond}", args).fetchone()[0]
        linhas = self.con.execute(
            f"SELECT {self._COLUNAS_IMOVEL} FROM imoveis WHERE {cond} ORDER BY {self._ORDENS[f.ordem]} "
            "LIMIT ? OFFSET ?", args + [f.limite, f.deslocamento]).fetchall()
        return total, [self._imovel(r) for r in linhas]

    def buscar_imovel(self, imovel_id: int) -> Optional[dict]:
        r = self.con.execute(f"SELECT {self._COLUNAS_IMOVEL} FROM imoveis WHERE id=?", (imovel_id,)).fetchone()
        if not r:
            return None
        im = self._imovel(r)
        im["descricao"] = self.con.execute("SELECT descricao FROM imoveis WHERE id=?", (imovel_id,)).fetchone()[0] or ""
        lei = self.con.execute("SELECT * FROM leiloes WHERE imovel_id=?", (imovel_id,)).fetchone()
        im["leilao"] = None if not lei else {
            **{k: lei[k] for k in lei.keys() if k != "imovel_id"},
            "pracas": [dict(p) for p in self.con.execute(
                "SELECT numero, data, valor FROM pracas WHERE imovel_id=? ORDER BY numero", (imovel_id,))],
            "documentos": [dict(d) for d in self.con.execute(
                "SELECT tipo, url, rotulo FROM documentos_fonte WHERE imovel_id=? ORDER BY tipo", (imovel_id,))]}
        if lei is None:          # sem dados de leilão (ex.: Caixa): documentos achados por índice de edital
            im["documentos"] = [dict(d) for d in self.con.execute(
                "SELECT tipo, url, rotulo FROM documentos_fonte WHERE imovel_id=? ORDER BY tipo", (imovel_id,))]
        return im

    def regras_edital(self, sha256: str) -> Optional[dict]:
        r = self.con.execute("SELECT modelo, regras, uso, quando FROM regras_edital WHERE sha256=? ORDER BY id DESC LIMIT 1",
                             (sha256,)).fetchone()
        return None if r is None else {"modelo": r["modelo"], "regras": json.loads(r["regras"]),
                                       "uso": json.loads(r["uso"] or "{}"), "quando": r["quando"]}

    def salvar_regras_edital(self, sha256: str, modelo: str, regras: dict, uso: dict, quando: str) -> None:
        self.con.execute("INSERT INTO regras_edital (sha256, modelo, regras, uso, quando) VALUES (?,?,?,?,?)",
                         (sha256, modelo, json.dumps(regras, ensure_ascii=False), json.dumps(uso), quando))
        self.con.commit()

    def tarefas(self, imovel_id: int) -> List[dict]:
        return [dict(r) for r in self.con.execute(
            "SELECT chave, texto, origem, feita, quando FROM tarefas WHERE imovel_id=? ORDER BY id", (imovel_id,))]

    def gravar_tarefa(self, imovel_id: int, chave: str, texto: str, origem: str, feita: bool, quando: str) -> None:
        self.con.execute("INSERT INTO tarefas (imovel_id, chave, texto, origem, feita, quando) VALUES (?,?,?,?,?,?) "
                         "ON CONFLICT (imovel_id, chave) DO UPDATE SET feita=excluded.feita, quando=excluded.quando",
                         (imovel_id, chave, texto, origem, int(feita), quando))
        self.con.commit()

    def pagina_caixa(self, imovel_id: int) -> Optional[dict]:
        r = self.con.execute("SELECT * FROM paginas_caixa WHERE imovel_id=?", (imovel_id,)).fetchone()
        if not r:
            return None
        d = dict(r)
        for k in ("formas", "despesas"):
            d[k] = json.loads(d[k] or "[]")
        d.pop("financiamento", None); d.pop("fgts", None)   # colunas antigas (30/11): agora em condicoes_pagamento
        return d

    def gravar_pagina_caixa(self, imovel_id: int, url: str, quando: str, dados: Optional[dict] = None,
                            erro: Optional[str] = None) -> None:
        """Guarda a última leitura. Erro não apaga a leitura boa anterior."""
        if erro:
            self.con.execute("INSERT INTO paginas_caixa (imovel_id, url, quando, erro) VALUES (?,?,?,?) "
                             "ON CONFLICT (imovel_id) DO UPDATE SET erro=excluded.erro, quando=excluded.quando "
                             "WHERE paginas_caixa.formas IS NULL",
                             (imovel_id, url, quando, erro))
        else:
            self.con.execute(
                "INSERT OR REPLACE INTO paginas_caixa (imovel_id, url, quando, situacao_site, formas, despesas, erro) "
                "VALUES (?,?,?,?,?,?,NULL)",
                (imovel_id, url, quando, dados.get("situacao_site") or "",
                 json.dumps(dados.get("formas") or [], ensure_ascii=False),
                 json.dumps(dados.get("despesas") or [], ensure_ascii=False)))
        self.con.commit()

    # ------------------------------------------------------------ condições de pagamento
    def confirmar(self) -> None:
        self.con.commit()

    def gravar_condicoes(self, imovel_id: int, evidencias: List[dict], resumo: dict, quando: str,
                         confirmar: bool = True) -> None:
        """Troca as evidências do imóvel pelas recém-extraídas (são derivadas dos textos, não registro de pessoa)."""
        self.con.execute("DELETE FROM condicoes_pagamento WHERE imovel_id=?", (imovel_id,))
        self.con.executemany(
            "INSERT INTO condicoes_pagamento (imovel_id, condicao, valor, trecho, origem, referencia, geral, quando) "
            "VALUES (?,?,?,?,?,?,?,?)",
            [(imovel_id, e["condicao"], e["valor"], e["trecho"], e["origem"], e.get("referencia"),
              int(bool(e.get("geral"))), quando) for e in evidencias])
        self.con.execute(
            "INSERT OR REPLACE INTO pagamento_imovel (imovel_id, financiamento, fgts, parcelamento, a_vista, "
            "somente_a_vista, quando) VALUES (?,?,?,?,?,?,?)",
            (imovel_id, resumo["financiamento"], resumo["fgts"], resumo["parcelamento"], resumo["a_vista"],
             int(resumo["somente_a_vista"]), quando))
        if confirmar:
            self.con.commit()

    def evidencias_pagamento(self, imovel_id: int) -> List[dict]:
        return [{**dict(r), "geral": bool(r["geral"])} for r in self.con.execute(
            "SELECT condicao, valor, trecho, origem, referencia, geral FROM condicoes_pagamento WHERE imovel_id=? "
            "ORDER BY id", (imovel_id,))]

    def textos_para_pagamento(self, imovel_id: int) -> dict:
        """Textos de onde sai a condição de pagamento: anúncio, página da fonte e editais do próprio imóvel
        (edital da Caixa fica de fora: é coletivo e manda olhar a página de cada imóvel)."""
        im = self.con.execute("SELECT fonte, descricao, link FROM imoveis WHERE id=?", (imovel_id,)).fetchone()
        pag = self.con.execute("SELECT url, formas FROM paginas_caixa WHERE imovel_id=? AND formas IS NOT NULL",
                               (imovel_id,)).fetchone()
        editais = [] if im is None or im["fonte"] == "caixa" else [
            {"anexo_id": r["anexo_id"], "pagina": r["pagina"], "texto": r["texto"]} for r in self.con.execute(
                "SELECT p.anexo_id, p.pagina, p.texto FROM anexo_paginas p JOIN anexos a ON a.id = p.anexo_id "
                "WHERE a.imovel_id=? AND a.tipo='edital' AND a.nome_original NOT LIKE '%(Caixa)%' "
                "ORDER BY p.anexo_id, p.pagina", (imovel_id,))]
        return {"fonte": im["fonte"] if im else None, "anuncio": (im["descricao"] or "") if im else "",
                "link": im["link"] if im else None,
                "pagina": {"url": pag["url"], "formas": json.loads(pag["formas"] or "[]")} if pag else None,
                "editais": editais}

    def registros_identidade(self) -> List[dict]:
        return [dict(r) for r in self.con.execute(
            "SELECT i.id, i.fonte, i.cidade, i.area_privativa, i.area_total, i.area_terreno, i.chave_endereco, "
            "COALESCE(l.matricula, '') AS matricula, COALESCE(l.cartorio, '') AS cartorio "
            "FROM imoveis i LEFT JOIN leiloes l ON l.imovel_id = i.id WHERE i.situacao = 'ativo'")]

    def gravar_grupos(self, grupos: dict, quando: str) -> None:
        self.con.execute("DELETE FROM grupos_imovel")
        self.con.executemany("INSERT INTO grupos_imovel (imovel_id, grupo, motivo, quando) VALUES (?,?,?,?)",
                             [(i, g, m, quando) for i, (g, m) in grupos.items()])
        self.con.commit()

    def contar_unicos(self) -> dict:
        ativos = self.con.execute("SELECT COUNT(*) FROM imoveis WHERE situacao='ativo'").fetchone()[0]
        repetidos = self.con.execute(
            "SELECT COUNT(*) FROM grupos_imovel g JOIN imoveis i ON i.id = g.imovel_id "
            "WHERE i.situacao='ativo' AND g.grupo <> g.imovel_id").fetchone()[0]
        por_motivo = dict(self.con.execute("SELECT motivo, COUNT(DISTINCT grupo) FROM grupos_imovel GROUP BY motivo"))
        return {"anuncios": ativos, "unicos": ativos - repetidos, "grupos_por_motivo": por_motivo}

    def ids_da_fonte(self, fonte: str) -> List[int]:
        return [r[0] for r in self.con.execute("SELECT id FROM imoveis WHERE fonte=?", (fonte,))]

    def contar_pagamento(self) -> dict:
        """{condicao: {valor: n}} entre imóveis ativos (para a tela mostrar a cobertura honestamente)."""
        saida = {}
        for c in ("financiamento", "fgts", "parcelamento"):
            saida[c] = dict(self.con.execute(
                f"SELECT COALESCE(pg.{c}, 'nao_informado'), COUNT(*) FROM imoveis i "
                f"LEFT JOIN pagamento_imovel pg ON pg.imovel_id = i.id WHERE i.situacao='ativo' GROUP BY 1"))
        return saida

    def edital_caixa(self, codigo: str) -> Optional[dict]:
        r = self.con.execute("SELECT * FROM editais_caixa WHERE codigo=?", (codigo,)).fetchone()
        return dict(r) if r else None

    def registrar_edital_caixa(self, codigo: str, existe: bool, url: str, imoveis: int, quando: str) -> None:
        self.con.execute("INSERT OR REPLACE INTO editais_caixa (codigo, existe, url, imoveis, quando) VALUES (?,?,?,?,?)",
                         (codigo, int(existe), url, imoveis, quando))
        self.con.commit()

    def editais_caixa_conhecidos(self) -> List[dict]:
        return [dict(r) for r in self.con.execute("SELECT * FROM editais_caixa ORDER BY codigo")]

    def ligar_editais_de_leiloeiros(self) -> int:
        """Imóvel da Caixa vendido por um leiloeiro que coletamos: o lote do leiloeiro traz o link da
        matrícula da Caixa (/editais/matricula/<UF>/<número do imóvel>.pdf) e o edital do leilão.
        O edital do lote passa a valer para o imóvel da Caixa de mesmo número. Devolve quantos ligou."""
        pares = self.con.execute(
            """SELECT DISTINCT c.id AS caixa_id, e.url, e.rotulo
               FROM documentos_fonte m
               JOIN imoveis l ON l.id = m.imovel_id AND l.fonte <> 'caixa'
               JOIN documentos_fonte e ON e.imovel_id = l.id AND e.tipo = 'edital'
               JOIN imoveis c ON c.fonte = 'caixa'
                AND c.id_fonte = substr(m.url, length(rtrim(m.url, '0123456789.pdf')) + 1, 13)
               WHERE m.url LIKE 'https://venda-imoveis.caixa.gov.br/editais/matricula/%'
                 AND NOT EXISTS (SELECT 1 FROM documentos_fonte x WHERE x.imovel_id = c.id AND x.url = e.url)""").fetchall()
        self.con.executemany("INSERT OR IGNORE INTO documentos_fonte (imovel_id, tipo, url, rotulo) VALUES (?, 'edital', ?, ?)",
                             [(p["caixa_id"], p["url"], f"Edital do leiloeiro ({p['rotulo'] or 'edital'})") for p in pares])
        self.con.commit()
        return len(pares)

    def vincular_documento(self, fonte: str, ids_fonte: List[str], tipo: str, url: str, rotulo: str) -> List[dict]:
        """Liga um documento publicado (ex.: edital da Caixa que lista vários imóveis) aos imóveis da
        fonte com esses identificadores. Devolve os imóveis encontrados (id, id_fonte, estagio)."""
        achados = []
        for i in range(0, len(ids_fonte), 500):
            parte = ids_fonte[i:i + 500]
            achados += [dict(r) for r in self.con.execute(
                f"SELECT id, id_fonte, estagio FROM imoveis WHERE fonte=? AND id_fonte IN ({','.join('?' * len(parte))})",
                [fonte, *parte])]
        self.con.executemany("INSERT OR IGNORE INTO documentos_fonte (imovel_id, tipo, url, rotulo) VALUES (?,?,?,?)",
                             [(a["id"], tipo, url, rotulo) for a in achados])
        self.con.commit()
        return achados

    def contar_por_estagio(self) -> dict:
        return dict(self.con.execute("SELECT estagio, COUNT(*) FROM imoveis WHERE situacao='ativo' GROUP BY estagio"))

    def ultima_coleta(self) -> Optional[dict]:
        ult = self.con.execute("SELECT * FROM coletas ORDER BY id DESC LIMIT 1").fetchone()
        if not ult:
            return None
        quedas = self.con.execute(
            "SELECT COUNT(*) FROM historico WHERE coleta_id=? AND evento='alterado' "
            "AND campo='preco' AND CAST(valor_novo AS REAL) < CAST(valor_antigo AS REAL)", (ult["id"],)).fetchone()[0]
        data_fonte = self.con.execute(
            "SELECT data_fonte FROM imoveis WHERE fonte=? AND recorte=? ORDER BY ultima_vez DESC LIMIT 1",
            (ult["fonte"], ult["recorte"])).fetchone()
        return {**dict(ult), "quedas_preco": quedas, "data_fonte": data_fonte[0] if data_fonte else None}

    def eventos_da_coleta(self, coleta_id: int, limite: int) -> List[dict]:
        """Mudanças de uma coleta, exceto imóveis novos."""
        return [dict(r) for r in self.con.execute(
            "SELECT h.evento, h.campo, h.valor_antigo, h.valor_novo, i.id_fonte, i.cidade FROM historico h "
            "JOIN imoveis i ON i.id=h.imovel_id WHERE h.coleta_id=? AND h.evento<>'novo' ORDER BY h.id LIMIT ?",
            (coleta_id, limite))]

    def opcoes(self) -> dict:
        def contar(coluna, ordem):
            return [{"valor": v, "n": n} for v, n in self.con.execute(
                f"SELECT {coluna}, COUNT(*) FROM imoveis WHERE situacao='ativo' AND {coluna} IS NOT NULL "
                f"AND {coluna} <> '' GROUP BY {coluna} ORDER BY {ordem}")]
        return {"fontes": contar("fonte", "2 DESC, 1"), "modalidades": contar("modalidade", "2 DESC, 1"),
                "categorias": contar("categoria", "2 DESC, 1"), "cidades": contar("cidade", "1"),
                "pagamento": self.contar_pagamento(), "unicos": self.contar_unicos()}

    def historico(self, imovel_id: int) -> List[dict]:
        return [dict(r) for r in self.con.execute(
            "SELECT quando, evento, campo, valor_antigo, valor_novo FROM historico WHERE imovel_id=? ORDER BY id",
            (imovel_id,))]

    def exportar(self) -> tuple:
        """(nomes das colunas, linhas) de todos os imóveis."""
        cur = self.con.execute("SELECT * FROM imoveis ORDER BY uf, cidade")
        return [c[0] for c in cur.description], cur

    # ------------------------------------------------------------------ triagem
    def triagens(self, imovel_id: int) -> List[dict]:
        return [dict(r) for r in self.con.execute(
            "SELECT id, de, para, nota, quando FROM triagens WHERE imovel_id=? ORDER BY id", (imovel_id,))]

    def ultima_triagem(self, imovel_id: int) -> Optional[dict]:
        r = self.con.execute("SELECT id, de, para, nota, quando FROM triagens WHERE imovel_id=? "
                             "ORDER BY id DESC LIMIT 1", (imovel_id,)).fetchone()
        return dict(r) if r else None

    def registrar_triagem(self, imovel_id: int, de: str, para: str, nota: Optional[str], quando: str) -> int:
        """Grava a mudança de estágio (nunca apaga) e atualiza o estágio do imóvel."""
        cur = self.con.execute("INSERT INTO triagens (imovel_id, de, para, nota, quando) VALUES (?,?,?,?,?)",
                               (imovel_id, de, para, nota, quando))
        self.con.execute("UPDATE imoveis SET estagio=? WHERE id=?", (para, imovel_id))
        self.con.commit()
        return cur.lastrowid

    # ------------------------------------------------------------------ investigação
    def investigacao_atual(self, imovel_id: int) -> dict:
        """Situação mais recente de cada item: {item: {status, nota, quando}}."""
        return {r["item"]: dict(r) for r in self.con.execute(
            "SELECT item, status, nota, quando FROM investigacao WHERE id IN "
            "(SELECT MAX(id) FROM investigacao WHERE imovel_id=? GROUP BY item)", (imovel_id,))}

    def registrar_investigacao(self, imovel_id: int, item: str, status: str, nota: Optional[str], quando: str) -> None:
        self.con.execute("INSERT INTO investigacao (imovel_id, item, status, nota, quando) VALUES (?,?,?,?,?)",
                         (imovel_id, item, status, nota, quando))
        self.con.commit()

    # ------------------------------------------------------------------ anexos
    def anexos(self, imovel_id: int) -> List[dict]:
        return [dict(r) for r in self.con.execute(
            "SELECT id, tipo, nome_original, tamanho, quando, leitura, sha256 FROM anexos WHERE imovel_id=? ORDER BY id DESC",
            (imovel_id,))]

    def anexo_por_conteudo(self, imovel_id: int, sha256: str) -> Optional[int]:
        r = self.con.execute("SELECT id FROM anexos WHERE imovel_id=? AND sha256=?", (imovel_id, sha256)).fetchone()
        return r[0] if r else None

    def inserir_anexo(self, imovel_id: int, tipo: str, nome: str, arquivo: str, tamanho: int,
                      sha256: str, quando: str) -> int:
        cur = self.con.execute("INSERT INTO anexos (imovel_id, tipo, nome_original, arquivo, tamanho, sha256, quando) "
                               "VALUES (?,?,?,?,?,?,?)", (imovel_id, tipo, nome, arquivo, tamanho, sha256, quando))
        self.con.commit()
        return cur.lastrowid

    def anexo(self, anexo_id: int) -> Optional[dict]:
        r = self.con.execute("SELECT id, imovel_id, arquivo, nome_original, tipo FROM anexos WHERE id=?",
                             (anexo_id,)).fetchone()
        return dict(r) if r else None

    def anexos_sem_leitura(self, imovel_id: int) -> List[dict]:
        return [dict(r) for r in self.con.execute(
            "SELECT id, arquivo FROM anexos WHERE imovel_id=? AND (leitura IS NULL OR leitura='desligada')",
            (imovel_id,))]

    def gravar_leitura(self, anexo_id: int, situacao: str, paginas: Optional[List[str]] = None) -> None:
        """Situação da leitura; com `paginas`, substitui o texto guardado do anexo."""
        if paginas is not None:
            self.con.execute("DELETE FROM anexo_paginas WHERE anexo_id=?", (anexo_id,))
            self.con.executemany("INSERT INTO anexo_paginas (anexo_id, pagina, texto) VALUES (?,?,?)",
                                 [(anexo_id, i, t) for i, t in enumerate(paginas, start=1)])
        self.con.execute("UPDATE anexos SET leitura=? WHERE id=?", (situacao, anexo_id))
        self.con.commit()

    def textos_lidos(self, imovel_id: int) -> List[dict]:
        """Anexos lidos com o texto de cada página: [{id, nome_original, paginas: [...]}]."""
        saida = []
        for a in self.con.execute("SELECT id, nome_original, leitura, tipo, sha256 FROM anexos WHERE imovel_id=? "
                                  "AND leitura IN ('lido', 'transcrito_ia') ORDER BY id", (imovel_id,)).fetchall():
            paginas = [r[0] for r in self.con.execute(
                "SELECT texto FROM anexo_paginas WHERE anexo_id=? ORDER BY pagina", (a["id"],))]
            saida.append({"id": a["id"], "nome_original": a["nome_original"], "paginas": paginas,
                          "transcrito_ia": a["leitura"] == "transcrito_ia", "tipo": a["tipo"], "sha256": a["sha256"]})
        return saida

    # ------------------------------------------------------------------ simulações
    def ultima_simulacao(self, imovel_id: int) -> Optional[dict]:
        r = self.con.execute("SELECT premissas, quando FROM simulacoes WHERE imovel_id=? ORDER BY id DESC LIMIT 1",
                             (imovel_id,)).fetchone()
        return {"premissas": json.loads(r["premissas"]), "quando": r["quando"]} if r else None

    def salvar_simulacao(self, imovel_id: int, premissas: dict, resultado: dict, quando: str) -> None:
        self.con.execute("INSERT INTO simulacoes (imovel_id, premissas, resultado, quando) VALUES (?,?,?,?)",
                         (imovel_id, json.dumps(premissas), json.dumps(resultado, ensure_ascii=False), quando))
        self.con.commit()

    # ------------------------------------------------------------------ pareceres (IA)
    def salvar_parecer(self, imovel_id: int, modelo: str, parecer: dict, uso: dict, documentos: list, quando: str) -> None:
        self.con.execute("INSERT INTO pareceres (imovel_id, modelo, parecer, uso, documentos, quando) VALUES (?,?,?,?,?,?)",
                         (imovel_id, modelo, json.dumps(parecer, ensure_ascii=False), json.dumps(uso),
                          json.dumps(documentos, ensure_ascii=False), quando))
        self.con.commit()

    def ultimo_parecer(self, imovel_id: int) -> Optional[dict]:
        r = self.con.execute("SELECT modelo, parecer, uso, documentos, quando FROM pareceres WHERE imovel_id=? "
                             "ORDER BY id DESC LIMIT 1", (imovel_id,)).fetchone()
        if not r:
            return None
        return {"modelo": r["modelo"], "parecer": json.loads(r["parecer"]), "uso": json.loads(r["uso"] or "{}"),
                "documentos": json.loads(r["documentos"] or "[]"), "quando": r["quando"]}
