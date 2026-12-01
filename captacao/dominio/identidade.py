"""Mesmo imóvel em portais diferentes: regra fixa, explicável.

A identidade de um imóvel no Brasil é a matrícula no cartório de registro (CRI). Cada portal escreve o
cartório de um jeito ("6º CRI DE SÃO PAULO", "SÃO PAULO/SP", "1° CRI DE PONTAL"), e cidades grandes têm
vários cartórios com numerações próprias (São Paulo tem 18): a mesma matrícula pode existir em dois
cartórios da mesma cidade. Por isso:

- certo:    mesma matrícula + mesmo município + mesmo número de CRI (os dois informados);
- provável: mesma matrícula + mesmo município, CRI ausente em um dos lados, e área parecida (até 5%)
            ou o mesmo endereço normalizado;
- endereço: sem matrícula, mesmo endereço normalizado com número (sugestão fraca, como já era).
Anúncios da mesma fonte nunca são agrupados entre si (cada fonte já tem o seu identificador).
"""
import re
from typing import Dict, List, Optional, Tuple

from .normaliza import chave

AREA_TOL = 0.05


def matricula_num(texto: str) -> str:
    """'120.044' -> '120044'; '00784' -> '784'. Vazio quando não há número."""
    d = re.sub(r"\D", "", texto or "")
    return d.lstrip("0")


def numero_cri(cartorio: str) -> Optional[int]:
    c = chave(cartorio)
    m = (re.search(r"\b(\d{1,2})\s*o?\s*(?:cri|ri|oficial|oficio|cartorio|registro)", c)
         or re.search(r"(?:oficial|oficio|cartorio|registro)[a-z ]{0,30}?\b(\d{1,2})\b", c))
    return int(m.group(1)) if m else None


def _area(r: dict) -> Optional[float]:
    return r.get("area_privativa") or r.get("area_total") or r.get("area_terreno")


def _perto(a: Optional[float], b: Optional[float]) -> bool:
    return bool(a and b) and abs(a - b) / max(a, b) <= AREA_TOL


def mesmo_imovel(a: dict, b: dict) -> Optional[str]:
    """Motivo ('matricula', 'matricula_provavel', 'endereco') ou None. a/b: fonte, cidade, matricula,
    cartorio, áreas, chave_endereco."""
    if a["fonte"] == b["fonte"] or chave(a.get("cidade")) != chave(b.get("cidade")):
        return None
    ma, mb = matricula_num(a.get("matricula")), matricula_num(b.get("matricula"))
    if ma and mb:
        if ma != mb:
            return None
        ca, cb = numero_cri(a.get("cartorio")), numero_cri(b.get("cartorio"))
        if ca is not None and cb is not None:
            return "matricula" if ca == cb else None
        mesmo_end = a.get("chave_endereco") and a.get("chave_endereco") == b.get("chave_endereco")
        return "matricula_provavel" if (_perto(_area(a), _area(b)) or mesmo_end) else None
    ea, eb = a.get("chave_endereco") or "", b.get("chave_endereco") or ""
    if ea and ea == eb and re.search(r"\d", ea.split("|")[-1]):
        return "endereco"
    return None


def agrupar(registros: List[dict]) -> Dict[int, Tuple[int, str]]:
    """{id: (grupo, motivo mais forte do grupo)} só para quem tem par. grupo = menor id do grupo.
    Compara dentro da mesma cidade (barato e é a única forma de ser o mesmo imóvel)."""
    pai = {r["id"]: r["id"] for r in registros}
    motivo: Dict[int, str] = {}
    def raiz(x):
        while pai[x] != x:
            pai[x] = pai[pai[x]]; x = pai[x]
        return x
    por_cidade: Dict[str, List[dict]] = {}
    for r in registros:
        por_cidade.setdefault(chave(r.get("cidade")), []).append(r)
    forca = {"matricula": 3, "matricula_provavel": 2, "endereco": 1}
    for lista in por_cidade.values():
        for i, a in enumerate(lista):
            for b in lista[i + 1:]:
                m = mesmo_imovel(a, b)
                if not m:
                    continue
                ra, rb = raiz(a["id"]), raiz(b["id"])
                novo = min(ra, rb)
                pai[ra] = pai[rb] = novo
                atual = max([motivo.get(ra, ""), motivo.get(rb, ""), m], key=lambda k: forca.get(k, 0))
                motivo[novo] = atual
    grupos: Dict[int, List[int]] = {}
    for r in registros:
        grupos.setdefault(raiz(r["id"]), []).append(r["id"])
    saida = {}
    for g, ids in grupos.items():
        if len(ids) > 1:
            for i in ids:
                saida[i] = (min(ids), motivo.get(g, "endereco"))
    return saida
