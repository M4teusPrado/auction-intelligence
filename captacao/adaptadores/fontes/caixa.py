"""Fonte: lista pública de imóveis da Caixa, um CSV por estado.

O formato do arquivo pode mudar. Por isso o cabeçalho é localizado pelo nome das
colunas, e uma coluna obrigatória ausente gera erro claro em vez de dado errado.
"""
import csv
import io
import re
import urllib.request
from typing import Callable, List, Optional, Tuple

from ...aplicacao.portas import Coleta, ErroDeFonte
from ...dominio.modelo import ImovelCaptado
from ...dominio.normaliza import chave, numero_br

FONTE = "caixa"
URL = "https://venda-imoveis.caixa.gov.br/listaweb/Lista_imoveis_{uf}.csv"

# nome interno -> trechos que identificam a coluna no cabeçalho (já normalizado)
COLUNAS = {
    "id_fonte": ["n do imovel", "numero do imovel"],
    "uf": ["uf"],
    "cidade": ["cidade"],
    "bairro": ["bairro"],
    "endereco": ["endereco"],
    "preco": ["preco"],
    "valor_avaliacao": ["valor de avaliacao"],
    "desconto_pct": ["desconto"],
    "descricao": ["descricao"],
    "modalidade": ["modalidade de venda", "modalidade"],
    "link": ["link de acesso", "link"],
}
OBRIGATORIAS = ("id_fonte", "uf", "cidade", "endereco", "preco")


UFS = ["AC", "AL", "AM", "AP", "BA", "CE", "DF", "ES", "GO", "MA", "MG", "MS", "MT", "PA", "PB", "PE",
       "PI", "PR", "RJ", "RN", "RO", "RR", "RS", "SC", "SE", "SP", "TO"]


class FormatoInesperado(ErroDeFonte):
    pass


def baixar(uf: str, timeout: int = 60) -> bytes:
    req = urllib.request.Request(URL.format(uf=uf.upper()),
                                 headers={"User-Agent": "Mozilla/5.0 (captacao-imoveis)"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            dados = resp.read()
    except OSError as e:
        raise ErroDeFonte(f"não foi possível baixar a lista da Caixa ({e}). Baixe pelo navegador e use --arquivo.")
    if dados.lstrip()[:1] == b"<":
        raise FormatoInesperado(
            "A Caixa devolveu uma página em vez do CSV (provável bloqueio de acesso automático). "
            "Baixe o arquivo pelo navegador e use --arquivo.")
    return dados


def decodificar(dados: bytes) -> str:
    for enc in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            return dados.decode(enc)
        except UnicodeDecodeError:
            continue
    raise FormatoInesperado("Não foi possível ler a codificação do arquivo.")


def _mapear_cabecalho(celulas: List[str]) -> dict:
    norm = [chave(c) for c in celulas]
    mapa = {}
    for campo, trechos in COLUNAS.items():
        for i, c in enumerate(norm):
            if any(c == t or c.startswith(t) for t in trechos) and i not in mapa.values():
                mapa[campo] = i
                break
    return mapa


def tipo_e_areas(descricao: str) -> Tuple[str, float, float, float]:
    """Devolve (tipo, área privativa, área do terreno, área total) a partir da descrição."""
    tipo = chave(descricao.split(",")[0]) if descricao else ""
    def area(rotulo):
        m = re.search(r"([\d.,]+)\s*de\s*[áa]rea\s*" + rotulo, descricao or "", re.I)
        v = numero_br(m.group(1)) if m else None
        return v if v else None          # 0.00 na fonte significa "não informado"
    return tipo, area("privativa"), area("do terreno"), area("total")


def interpretar(texto: str) -> Tuple[List[ImovelCaptado], List[str]]:
    """Devolve (imóveis, avisos). Linhas com problema viram aviso, não imóvel."""
    try:
        linhas = list(csv.reader(io.StringIO(texto, newline=""), delimiter=";"))
    except csv.Error as e:     # arquivo corrompido ou que não é CSV
        raise FormatoInesperado(f"O arquivo não pôde ser lido como CSV ({e}).")
    data_fonte, mapa, inicio = "", None, 0
    for i, linha in enumerate(linhas[:15]):
        junto = " ".join(linha)
        m = re.search(r"(\d{2}/\d{2}/\d{4})", junto)
        if m and not data_fonte:
            data_fonte = m.group(1)
        candidato = _mapear_cabecalho(linha)
        if all(c in candidato for c in OBRIGATORIAS):
            mapa, inicio = candidato, i + 1
            break
    if mapa is None:
        raise FormatoInesperado(
            "Cabeçalho não encontrado. Colunas obrigatórias: " + ", ".join(OBRIGATORIAS))

    imoveis, avisos = [], []
    for n, linha in enumerate(linhas[inicio:], start=inicio + 1):
        if not any(c.strip() for c in linha):
            continue
        def col(campo):
            i = mapa.get(campo)
            return linha[i].strip() if i is not None and i < len(linha) else ""
        id_fonte = re.sub(r"\D", "", col("id_fonte"))
        if not id_fonte:
            avisos.append(f"linha {n}: sem número do imóvel, ignorada")
            continue
        preco = numero_br(col("preco"))
        if preco is None:
            avisos.append(f"linha {n}: imóvel {id_fonte} sem preço legível")
        tipo, a_priv, a_terr, a_total = tipo_e_areas(col("descricao"))
        imoveis.append(ImovelCaptado(
            fonte=FONTE, id_fonte=id_fonte, uf=col("uf").upper(), cidade=col("cidade"),
            bairro=col("bairro"), endereco=col("endereco"), preco=preco,
            valor_avaliacao=numero_br(col("valor_avaliacao")),
            desconto_pct=numero_br(col("desconto_pct")), modalidade=col("modalidade"),
            tipo=tipo, area_privativa=a_priv, area_terreno=a_terr,
            area_total=a_total,
            descricao=col("descricao"), link=col("link"), data_fonte=data_fonte))
    return imoveis, avisos


class FonteCaixa:
    """Adaptador da porta FonteDeImoveis para a lista pública da Caixa."""
    nome = FONTE
    rotulo = "Caixa"
    descricao = "Lista pública de imóveis da Caixa, um arquivo CSV por estado"

    def __init__(self, baixar_lista: Callable[[str], bytes] = baixar):
        self._baixar = baixar_lista          # trocável nos testes, para não acessar a rede

    def recortes(self) -> List[str]:
        return list(UFS)

    def coletar(self, recorte: str, arquivo: Optional[bytes] = None, nome_arquivo: str = "",
                limite: Optional[int] = None) -> Coleta:
        uf = recorte.upper()
        if arquivo is None:
            dados, origem = self._baixar(uf), URL.format(uf=uf)
        else:
            dados, origem = arquivo, nome_arquivo or "arquivo enviado"
        imoveis, avisos = interpretar(decodificar(dados))
        return Coleta(imoveis=imoveis[:limite] if limite else imoveis, recorte=uf, origem=origem, avisos=avisos)

    def documentos_conhecidos(self, imovel: dict) -> List[dict]:
        """Documentos que a Caixa publica em endereço previsível pelo número do imóvel.
        A matrícula fica em /editais/matricula/<UF>/<número>.pdf (conferido em 15/11/2026: o
        arquivo é entregue a um pedido simples; o site não tem robots.txt). Costuma ser escaneada."""
        numero, uf = re.sub(r"\D", "", imovel.get("id_fonte") or ""), (imovel.get("uf") or "").upper()
        if not numero or uf not in UFS:
            return []
        return [{"tipo": "matricula", "rotulo": "Matrícula (Caixa)",
                 "url": f"https://venda-imoveis.caixa.gov.br/editais/matricula/{uf}/{numero}.pdf"}]

    def url_pagina(self, imovel: dict) -> Optional[str]:
        return url_detalhe(imovel)

    def interpretar_pagina(self, dados: bytes) -> dict:
        return interpretar_detalhe(dados.decode("utf-8", errors="replace"))

    def descrever_modalidade(self, modalidade: str) -> Optional[str]:
        """Hipótese a partir da modalidade da lista. Precisa ser confirmada no edital."""
        m = (modalidade or "").lower()
        if "sfi" in m:
            return ("Leilão SFI: em geral é o leilão extrajudicial da Lei 9.514 (alienação fiduciária). "
                    "Hipótese; confirme no edital.")
        if "licita" in m:
            return "Licitação aberta da Caixa: venda por propostas, não é leilão judicial. Confirme no edital."
        if "venda direta" in m or "venda online" in m:
            return "Venda direta da Caixa: compra sem disputa de leilão. Confirme as condições na página do imóvel."
        return None


# ---- Página do imóvel (detalhe-imovel.asp) ----
# Lida um imóvel por vez, só para imóveis que a pessoa escolheu ("Para analisar"); liberado pelo
# Mateus em 30/11/2026. É a única fonte das formas de pagamento (financiamento, FGTS) e da situação
# atual: a lista CSV não traz financiamento e tira da lista o imóvel que está "em disputa".
URL_DETALHE = "https://venda-imoveis.caixa.gov.br/sistema/detalhe-imovel.asp?hdnimovel={numero}"


def url_detalhe(imovel: dict) -> Optional[str]:
    numero = re.sub(r"\D", "", imovel.get("id_fonte") or "")
    return URL_DETALHE.format(numero=numero) if numero else None


def _texto_html(trecho: str) -> str:
    import html as _html
    trecho = re.sub(r"(?is)<script.*?</script>|<style.*?</style>", " ", trecho)
    trecho = re.sub(r"(?i)<br\s*/?>|</p>|</li>|</div>|</h\d>", "\n", trecho)
    trecho = _html.unescape(re.sub(r"<[^>]+>", " ", trecho)).replace("\xa0", " ")
    return "\n".join(re.sub(r"\s+", " ", l).strip() for l in trecho.splitlines() if l.strip())


def interpretar_detalhe(pagina: str) -> dict:
    """Formas de pagamento, regras de despesas e situação da página do imóvel. Só o que está escrito:
    financiamento/fgts: True/False pelo que a lista de formas aceitas diz; None sem essa lista."""
    texto = _texto_html(pagina)
    m = re.search(r"(?is)<p[^>]*>(?:(?!</p>).)*FORMAS DE PAGAMENTO.*?</p>", pagina)
    if m:                       # só o parágrafo das formas de pagamento e despesas
        texto = _texto_html(m.group(0))
    elif "Valor de avalia" not in texto:
        raise FormatoInesperado("A página do imóvel na Caixa veio sem os dados esperados "
                                "(imóvel retirado do site ou página mudou).")
    linhas = texto.splitlines()
    def bloco(titulo, fim):
        dentro, saida = False, []
        for l in linhas:
            if titulo in l.upper():
                dentro = True
                continue
            if dentro and any(f in l.upper() for f in fim):
                break
            if dentro:
                saida.append(l)
        return saida
    formas = bloco("FORMAS DE PAGAMENTO", ("REGRAS PARA PAGAMENTO", "CORRETORES"))
    despesas = bloco("REGRAS PARA PAGAMENTO DAS DESPESAS", ("CORRETORES", "REGRAS DA VENDA", "FAZER UMA PROPOSTA",
                                                           "BAIXAR EDITAL", "LANCE", "GALERIA"))

    def permite(palavra):
        for f in formas:
            fl = chave(f)
            if palavra in fl:
                return not re.search(r"\bnao (permite|aceita)\b", fl)
        return False if formas else None     # a página lista as formas ACEITAS: ausente = não aceita
    financiamento = permite("financiamento")
    situacao = ""
    m = re.search(r"(?is)<span[^>]*id=['\"]disputa['\"][^>]*>(.*?)</span>", pagina)
    if m:
        situacao = _texto_html(m.group(1))
    return {"situacao_site": situacao, "financiamento": financiamento, "fgts": permite("fgts"),
            "formas": formas, "despesas": despesas}
