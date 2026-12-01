"""Caso de uso: condições de pagamento do imóvel (financiamento, FGTS, parcelamento, à vista).

Junta os textos que o sistema já tem (anúncio, página do imóvel na fonte, edital do próprio imóvel),
passa pela regra fixa do domínio e grava evidências + resumo. Sem rede e sem IA: roda a cada coleta,
a cada página lida e a cada edital lido. Idempotente: pode rodar quantas vezes quiser.
"""
from datetime import datetime
from typing import Iterable, Optional

from ..dominio import pagamento as P
from .parecer import paginas_de_tabela


def _agora(agora=None):
    return agora or datetime.now().isoformat(timespec="seconds")


def atualizar(repo, imovel_id: int, agora: Optional[str] = None, gravar: bool = True, confirmar: bool = True) -> dict:
    t = repo.textos_para_pagamento(imovel_id)
    evid = P.extrair(t["anuncio"], "anuncio", t["link"])
    if t["pagina"]:
        evid += P.extrair("\n".join(t["pagina"]["formas"]), "pagina_fonte", t["pagina"]["url"], lista_fechada=True)
    por_anexo = {}
    for pg in t["editais"]:
        por_anexo.setdefault(pg["anexo_id"], []).append(pg)
    for paginas in por_anexo.values():
        if paginas_de_tabela([p["texto"] for p in paginas]):
            continue      # edital coletivo: "somente à vista" da tabela pode ser de outro imóvel
        for pg in paginas:
            evid += P.extrair(pg["texto"], "edital", f"anexo:{pg['anexo_id']}:p{pg['pagina']}",
                              paragrafos=True, estrito=True)
    consolidado = P.consolidar(evid)
    resumo = {c: consolidado[c]["valor"] for c in P.CONDICOES}
    resumo["somente_a_vista"] = P.somente_a_vista(consolidado)
    if gravar:
        repo.gravar_condicoes(imovel_id, evid, resumo, _agora(agora), confirmar=confirmar)
    return {"resumo": resumo, "consolidado": consolidado, "restricoes": [e for e in evid if e["condicao"] == "restricao"]}


def atualizar_varios(repo, ids: Iterable[int], agora: Optional[str] = None) -> int:
    agora, n = _agora(agora), 0
    for i in ids:
        atualizar(repo, i, agora, confirmar=False)
        n += 1
    repo.confirmar()
    return n


def da_ficha(repo, imovel_id: int) -> dict:
    """Para a ficha: o consolidado por condição (com os trechos) e as restrições, a partir do que está gravado."""
    evid = repo.evidencias_pagamento(imovel_id)
    c = P.consolidar(evid)
    return {"condicoes": [{"condicao": k, "rotulo": P.CONDICOES[k], **v} for k, v in c.items()],
            "somente_a_vista": P.somente_a_vista(c),
            "restricoes": [e for e in evid if e["condicao"] == "restricao"],
            "origens": P.ROTULO_ORIGEM}
