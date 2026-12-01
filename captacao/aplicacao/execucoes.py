"""Caso de uso: executar o job de coleta de uma fonte (um ou todos os recortes) com auditoria.

Uma "execução" é o que o job diário chama 1 vez (Caixa SP, MegaLeilões SP, Soleon todos) — não
confundir com a tabela `coletas`, que grava 1 linha por recorte (o Soleon "todos" vira 35 delas).
"""
from typing import Optional

from .coletar import coletar
from .portas import ErroDeFonte, FonteDeImoveis, RepositorioDeImoveis


def executar(fonte: FonteDeImoveis, repo: RepositorioDeImoveis, escopo: str, origem: str,
            agora: Optional[str] = None, relatar=None) -> dict:
    """escopo: um recorte da fonte (ex. 'SP') ou 'todos' (todos os recortes, um por vez — erro num
    não aborta os outros, igual ao comportamento que o CLI já tinha). Só falha de verdade (ErroDeFonte,
    reaparece pra quem chamou) se nenhum recorte dela deu certo.

    `relatar(recorte, resultado_ou_None, erro=None)`, se dado, é chamado a cada recorte (progresso
    em tempo real, ex. terminal do cron com o Soleon rodando 35 sites)."""
    exec_id = repo.iniciar_execucao_coleta(fonte.nome, escopo, origem, agora)
    alvos = fonte.recortes() if escopo == "todos" else [escopo]
    total = novos = alterados = saidos = avisos = 0
    erros = []
    for r_ in alvos:
        try:
            r = coletar(fonte, repo, r_, agora=agora)
            total += r["total"]; novos += r["novos"]; alterados += r["alterados"]
            saidos += r["saidos"]; avisos += r["avisos"]
            if relatar:
                relatar(r_, r)
        except ErroDeFonte as e:
            erros.append(f"{r_}: {e}")
            if relatar:
                relatar(r_, None, erro=e)
    if erros and not total:
        mensagem = "; ".join(erros)
        repo.falhar_execucao_coleta(exec_id, mensagem, agora)
        raise ErroDeFonte(mensagem)
    repo.concluir_execucao_coleta(exec_id, total=total, novos=novos, alterados=alterados, saidos=saidos,
                                  avisos=avisos, erro="; ".join(erros) or None, agora=agora)
    return {"execucao": exec_id, "total": total, "novos": novos, "alterados": alterados,
            "saidos": saidos, "avisos": avisos, "erros_parciais": erros}
