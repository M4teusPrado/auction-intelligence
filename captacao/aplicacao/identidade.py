"""Caso de uso: agrupar anúncios do mesmo imóvel em portais diferentes (regra em dominio/identidade.py).
Roda depois de cada coleta, sem rede. Recalcula tudo: os grupos são derivados, não registro de pessoa."""
from datetime import datetime
from typing import Optional

from ..dominio import identidade


def atualizar(repo, agora: Optional[str] = None) -> dict:
    grupos = identidade.agrupar(repo.registros_identidade())
    repo.gravar_grupos(grupos, agora or datetime.now().isoformat(timespec="seconds"))
    return repo.contar_unicos()
