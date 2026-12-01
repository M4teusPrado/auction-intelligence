"""Fonte: Portal Zuk (portalzuk.com.br), leilões de bancos (Santander, Itaú, Bradesco, Daycoval...),
empresas e judiciais.

Coleta de um estado (recorte = UF), só com pedidos GET pelo ClienteWeb (robots.txt, ritmo, cópia local):
1. a página de listagem do estado traz, para o mapa, a lista de todos os lotes do portal
   (`var properties = [...]`, com leilão, lote e coordenadas);
2. os lotes dentro da caixa de coordenadas do estado são lidos pelo link curto /imovel/<leilão>-<lote>,
   que o site redireciona para a página do lote; o endereço canônico confirma a UF (fora dela: ignorado).
O "Carregar mais" da listagem é um POST com token de sessão e não é usado.

A página do lote traz as condições de pagamento do vendedor ("À vista ou Crédito Imobiliário", "Sinal de
20% e saldo em 420 parcelas"); elas entram na descrição para o domínio (dominio/pagamento.py) ler.
O bloco promocional de financiamento do banco ("Vai financiar? Leia antes...") fica de fora: não é
condição do imóvel.
"""
import html as htmlmod
import json
import re
from datetime import datetime
from typing import Callable, List, Optional, Tuple
from urllib.parse import urlsplit

from ...aplicacao.portas import Coleta, ErroDeFonte
from ...dominio.modelo import DadosLeilao, DocumentoFonte, ImovelCaptado, Praca
from ...dominio.normaliza import chave, numero_br, sem_acento
from .caixa import UFS

FONTE = "zuk"
BASE = "https://www.portalzuk.com.br"
RE_LOTE = re.compile(r"^/imovel/(?:([a-z]{2})/[^/]+/[^/]+/[^/]+/)?(\d+-\d+)/?$")
# caixa de coordenadas (lat_min, lat_max, lon_min, lon_max): pega um pouco dos vizinhos, que a UF da
# página do lote descarta
CAIXAS = {"SP": (-25.4, -19.7, -53.2, -44.1)}
DOCUMENTOS = {"edital de venda": "edital", "edital": "edital", "edital do leilao": "edital",
              "matricula do imovel": "matricula", "matricula": "matricula", "laudo de avaliacao": "laudo"}
TIPOS = {"apartamento": "apartamento", "casa": "casa", "terreno": "terreno", "sobrado": "casa",
         "vaga de garagem": "vaga de garagem", "galpao": "galpao", "predio": "predio", "loja": "loja",
         "sala": "sala", "sala comercial": "sala", "imovel rural": "imovel rural", "area rural": "imovel rural",
         "fazenda": "imovel rural", "sitio": "imovel rural", "chacara": "imovel rural", "gleba": "gleba"}


# ------------------------------------------------------------------ leitura
def _texto(frag: str) -> str:
    frag = re.sub(r"(?is)<script.*?</script>|<style.*?</style>|<svg.*?</svg>", " ", frag or "")
    frag = re.sub(r"(?i)<br\s*/?>|</p>|</li>", " | ", frag)
    t = re.sub(r"\s+", " ", htmlmod.unescape(re.sub(r"<[^>]+>", " ", frag))).strip(" |")
    return re.sub(r"(\s*\|\s*)+", " | ", t)


def _dinheiro(texto: str) -> Optional[float]:
    m = re.search(r"R\$\s*([\d.]+,\d{2})", texto or "")
    return numero_br(m.group(1)) if m else None


def _secao(pagina: str, titulo: str) -> str:
    """HTML do bloco <div class="property-info"> cujo título começa com `titulo`."""
    m = re.search(r'<h3 class="property-info-title">\s*' + titulo, pagina, re.I)
    if not m:
        return ""
    fim = pagina.find('<h3 class="property-info-title">', m.end())
    return pagina[m.end():fim if fim > 0 else m.end() + 20000]


def _por_id(pagina: str, ident: str) -> str:
    m = re.search(r'id="' + ident + r'"[^>]*>(.*?)</p>', pagina, re.S)
    return _texto(m.group(1)) if m else ""


def _pracas(pagina: str) -> List[Praca]:
    i = pagina.find('<ul class="card-action-items">')
    if i < 0:
        return []
    bloco = pagina[i:pagina.find("</ul>", i)]
    pracas = []
    for li in re.findall(r'<li class="card-action-item">(.*?)</li>', bloco, re.S):
        data = re.search(r"(\d{2})/(\d{2})/(\d{2,4})\s*às\s*(\d{1,2})h(\d{2})", _texto(li))
        valor = _dinheiro(_texto(li))
        if not (data and valor):
            continue
        d, mth, a, h, mi = data.groups()
        a = a if len(a) == 4 else "20" + a
        rot = re.search(r"(\d)º\s*Leil", _texto(li))
        pracas.append(Praca(numero=int(rot.group(1)) if rot else len(pracas) + 1,
                            data=f"{a}-{mth}-{d}T{int(h):02d}:{mi}", valor=valor))
    return pracas


def _areas(pagina: str) -> dict:
    areas = {}
    for rot, val in re.findall(r'property-featured-item-label">(.*?)</span>\s*<span\s+class="property-featured-item-value">(.*?)</span>',
                               pagina, re.S):
        r, v = chave(_texto(rot)), numero_br(re.sub(r"m²|m2", "", _texto(val)))
        if v:
            areas[r.replace("metragem ", "")] = v
    return areas


def interpretar_lote(pagina: str, url: str = "", hoje: Optional[str] = None) -> ImovelCaptado:
    """Lê a página de um lote. Campo obrigatório ausente: ErroDeFonte."""
    canon = (re.search(r'<link rel="canonical" href="([^"]+)"', pagina) or [None, url])[1] or ""
    m = RE_LOTE.match(urlsplit(canon).path)
    titulo = _texto((re.search(r'<h1 class="title">(.*?)</h1>', pagina, re.S) or [None, ""])[1])
    if not (m and m.group(1) and titulo):
        raise ErroDeFonte("página do Zuk sem endereço canônico do lote ou título (formato mudou?)")
    uf, codigo = m.group(1).upper(), m.group(2)
    if uf not in UFS:
        raise ErroDeFonte(f"UF não reconhecida no endereço do lote: {canon}")
    migalhas = [_texto(x) for x in re.findall(r'<a class="breadcrumb-item"[^>]*href="[^"]*"[^>]*>(.*?)</a>', pagina, re.S)]
    cidade = sem_acento(migalhas[1]).upper() if len(migalhas) > 1 else ""
    bairro = migalhas[2] if len(migalhas) > 2 else ""
    endereco = _texto((re.search(r'<p class="property-address">(.*?)</p>', pagina, re.S) or [None, ""])[1]).split(" | ")[0]
    endereco = re.sub(r"\s*-\s*[^-]*-\s*[^/]*/\s*[A-Z]{2}\s*$", "", endereco).strip(" -")
    if not cidade:
        raise ErroDeFonte("página do Zuk sem cidade (formato mudou?)")

    pracas = _pracas(pagina)
    agora = (hoje and datetime.strptime(hoje, "%d/%m/%Y").strftime("%Y-%m-%dT00:00")) or datetime.now().strftime("%Y-%m-%dT%H:%M")
    futuras = [p for p in pracas if p.data and p.data >= agora]
    atual = futuras[0] if futuras else (pracas[-1] if pracas else None)
    preco = atual.valor if atual else None
    desconto = None
    pct = re.findall(r'card-property-price-percent">.*?(\d+(?:,\d+)?)\s*<', pagina[pagina.find('<ul class="card-action-items">'):][:6000], re.S)
    if pct:
        desconto = numero_br(pct[-1])

    descricao_txt = _texto(_secao(pagina, "Descrição do imóvel").split('<ul class="property-description-items">')[0])
    observacoes = _texto(_secao(pagina, "Observações").split('<div class="glossary">')[0])
    formas = [_texto(x) for x in re.findall(r'<p class="property-payments-item-text">(.*?)</p>', pagina, re.S)]
    matricula_txt = _por_id(pagina, "itens_matricula")
    processo = _por_id(pagina, "itens_processo")
    partes = [titulo + ".", descricao_txt]
    if matricula_txt:
        partes.append(f"Matrícula do imóvel: {matricula_txt}")
    if observacoes:
        partes.append(f"Observações: {observacoes}")
    if formas:
        partes.append("Formas de pagamento oferecidas pelo vendedor: | " + " | ".join(formas))
    descricao = " | ".join(p for p in partes if p)[:6000]

    mat = re.match(r"\s*([\d.]+)\s*do\s*(.+?)(?:\s*-\s*N[º°] Contribuinte.*)?$", matricula_txt)
    comitente = htmlmod.unescape((re.search(r'<figure class="box-action-bank">.*?alt="([^"]*)"', pagina, re.S) or [None, ""])[1])
    status = _texto((re.search(r'<span class="property-status-title">(.*?)</span>', pagina, re.S) or [None, ""])[1]).lower()
    ocupacao = "desocupado" if "desocupado" in status else "ocupado" if "ocupado" in status else ""
    judicial = bool(processo) or bool(re.search(r"tribunal|judicial|vara", comitente, re.I))
    comissao = re.search(r"Valor da comiss[ãa]o\s*R\$\s*(\d+(?:,\d+)?)\s*%", _texto(pagina), re.I)
    incremento = re.search(r"\+\s*R\$\s*([\d.]+,\d{2})\s*\|?\s*Incremento", _texto(pagina))
    docs = []
    for href, rot in re.findall(r'class="property-documents-item[^"]*"[^>]*href="(https://[^"]+)"[^>]*>.*?'
                                r'property-documents-item-label">(.*?)</span>', _secao(pagina, "Documentos"), re.S):
        t = DOCUMENTOS.get(chave(_texto(rot)))
        if t:
            docs.append(DocumentoFonte(tipo=t, url=htmlmod.unescape(href), rotulo=_texto(rot)))
    lei = DadosLeilao(
        tipo_venda="Judicial" if judicial else "Extrajudicial", leilao=codigo.split("-")[0], lote=codigo.split("-")[1],
        comitente=comitente, leiloeiro="Portal Zuk", ocupacao=ocupacao,
        matricula=mat.group(1) if mat else "", cartorio=mat.group(2).strip() if mat else "",
        processo=processo, comissao_pct=numero_br(comissao.group(1)) if comissao else None,
        incremento=numero_br(incremento.group(1)) if incremento else None, pracas=pracas, documentos=docs)
    tipo_tit = chave(re.split(r"\s+(?:à|a)\s+venda|\s+em\s+leil", titulo, maxsplit=1, flags=re.I)[0])
    if tipo_tit not in TIPOS and tipo_tit.endswith("s") and tipo_tit[:-1] in TIPOS:   # "Terrenos à venda"
        tipo_tit = tipo_tit[:-1]
    a = _areas(pagina)
    return ImovelCaptado(
        fonte=FONTE, id_fonte=codigo, uf=uf, cidade=cidade, bairro=bairro, endereco=endereco,
        preco=preco, valor_avaliacao=None, desconto_pct=desconto, modalidade=lei.tipo_venda,
        tipo=TIPOS.get(tipo_tit, tipo_tit or "outros"),
        area_privativa=a.get("privativa") or a.get("util") or a.get("construida"),
        area_terreno=a.get("terreno"), area_total=a.get("total"),
        descricao=descricao, link=canon, data_fonte=hoje or datetime.now().strftime("%d/%m/%Y"), leilao=lei)


def lotes_da_listagem(pagina: str) -> List[dict]:
    """Os lotes do mapa da listagem: [{codigo, la, lo, ...}]."""
    i = pagina.find("var properties =")
    if i < 0:
        raise ErroDeFonte("a listagem do Zuk não trouxe a lista de lotes do mapa (formato mudou?)")
    try:
        lotes, _ = json.JSONDecoder().raw_decode(pagina[i + len("var properties ="):].lstrip())
    except ValueError as e:
        raise ErroDeFonte(f"lista de lotes do Zuk ilegível ({e})")
    saida = []
    for l in lotes:
        try:
            saida.append({**l, "codigo": f"{int(l['il'])}-{int(l['ilo'])}", "la": float(l["la"]), "lo": float(l["lo"])})
        except (KeyError, TypeError, ValueError):
            continue
    return saida


def dentro(lote: dict, uf: str) -> bool:
    c = CAIXAS.get(uf)
    return bool(c) and c[0] <= lote["la"] <= c[1] and c[2] <= lote["lo"] <= c[3]


# ------------------------------------------------------------------ adaptador
class FonteZuk:
    """Adaptador da porta FonteDeImoveis (e importação por link) para o Portal Zuk."""
    nome = FONTE
    rotulo = "Portal Zuk"
    descricao = "Leilões de bancos (Santander, Itaú, Bradesco...), empresas e judiciais do Portal Zuk"

    def __init__(self, cliente, relatar: Callable[[str], None] = None):
        self.cliente = cliente
        self._relatar = relatar or (lambda msg: None)

    def recortes(self) -> List[str]:
        return sorted(CAIXAS)

    def aceita_url(self, url: str) -> bool:
        p = urlsplit(url or "")
        return p.scheme == "https" and p.netloc in ("www.portalzuk.com.br", "portalzuk.com.br") and bool(RE_LOTE.match(p.path))

    def importar_url(self, url: str) -> ImovelCaptado:
        if not self.aceita_url(url):
            raise ErroDeFonte("link não é de um lote de imóvel do Portal Zuk")
        codigo = RE_LOTE.match(urlsplit(url).path).group(2)
        curto = f"{BASE}/imovel/{codigo}"
        return interpretar_lote(self.cliente.baixar(curto).decode("utf-8", "replace"), curto)

    def coletar(self, recorte: str, arquivo: Optional[bytes] = None, nome_arquivo: str = "",
                limite: Optional[int] = None) -> Coleta:
        uf = recorte.upper()
        if arquivo is not None:
            im = interpretar_lote(arquivo.decode("utf-8", "replace"), nome_arquivo)
            if im.uf != uf:
                raise ErroDeFonte(f"o lote é de {im.uf}, não de {uf}")
            return Coleta(imoveis=[im], recorte=uf, origem=nome_arquivo or "arquivo enviado")
        origem = f"{BASE}/leilao-de-imoveis/u/todos-imoveis/{uf.lower()}"
        candidatos = [l for l in lotes_da_listagem(self.cliente.baixar(origem).decode("utf-8", "replace")) if dentro(l, uf)]
        self._relatar(f"  Zuk {uf}: {len(candidatos)} lotes na região do mapa")
        completa = not limite
        if limite:
            candidatos = candidatos[:limite]
        imoveis, avisos, fora = [], [], 0
        for i, l in enumerate(candidatos, start=1):
            url = f"{BASE}/imovel/{l['codigo']}"
            try:
                im = interpretar_lote(self.cliente.baixar(url).decode("utf-8", "replace"), url)
                if im.uf == uf:
                    imoveis.append(im)
                else:
                    fora += 1
            except ErroDeFonte as e:
                avisos.append(f"{url}: {e}")
                completa = False          # lote não lido não pode ser marcado como saído
            if i % 25 == 0:
                self._relatar(f"  {i}/{len(candidatos)} lotes lidos")
        if candidatos and not imoveis:
            raise ErroDeFonte("nenhum lote do Zuk pôde ser lido (o formato do site mudou?)")
        self._relatar(f"  Zuk {uf}: {len(imoveis)} imóveis no estado, {fora} de estados vizinhos ignorados")
        return Coleta(imoveis=imoveis, recorte=uf, origem=origem, avisos=avisos, completa=completa)

    def descrever_modalidade(self, modalidade: str) -> Optional[str]:
        m = (modalidade or "").lower()
        if m == "judicial":
            return "Leilão judicial pelo Portal Zuk: confira no edital a vara, as praças e as dívidas do imóvel."
        if m == "extrajudicial":
            return ("Leilão extrajudicial pelo Portal Zuk: em geral imóvel retomado por banco ou vendido por empresa. "
                    "Hipótese; confirme no edital.")
        return None
