"""Condições de pagamento do imóvel: financiamento, FGTS, parcelamento e à vista.

Regra fixa, sem IA: só vale o que está escrito. Cada conclusão guarda o trecho original que a prova.
O mesmo extrator serve para qualquer fonte (anúncio, página do imóvel, edital do lote); a
consolidação escolhe a fonte mais específica e marca conflito quando fontes do mesmo nível se
contradizem. Frase condicional ("somente para os lotes que permitirem") não vira "permitido":
fica "não informado" e o trecho entra como restrição.
"""
import re
from typing import Dict, List, Optional

from .normaliza import sem_acento

CONDICOES = {"financiamento": "Financiamento bancário", "fgts": "FGTS",
             "parcelamento": "Parcelamento", "a_vista": "À vista"}
PERMITIDO, NAO_PERMITIDO, NAO_INFORMADO, CONFLITO = "permitido", "nao_permitido", "nao_informado", "conflito"
VALORES = (PERMITIDO, NAO_PERMITIDO, NAO_INFORMADO, CONFLITO)

# quanto mais específica a origem, mais vale: a página do próprio imóvel descreve aquele imóvel
ORIGENS = {"pagina_fonte": 3, "anuncio": 2, "edital": 1}
ROTULO_ORIGEM = {"pagina_fonte": "página do imóvel na fonte", "anuncio": "anúncio", "edital": "edital"}

TRECHO_MAX = 320

_PAGAMENTO = re.compile(r"pagamento|a vista|a prazo|parcela|lance|arremat|sinal|entrada|fgts|recursos proprios"
                        r"|financiamento|credito imobiliario|forma|condic")
# o texto fala do financiamento antigo do devedor (matrícula, execução), não de como comprar
_HISTORICO = re.compile(r"garantia|fiduciari|contrato de financiamento|cedula|hipotec|credor|devedor|mutu"
                        r"|executad|exequente|cedeu o credito|r\.\s?\d|av\.\s?\d")
_CONDICIONAL = re.compile(r"lotes? que (o )?permit|imove(l|is) que (o )?permit|quando (o imovel )?(permitid|aceit)"
                          r"|caso o imovel (aceite|permita)|conforme (as )?condic\w* (de pagamento )?de cada"
                          r"|condicionad|de cada imovel|de cada lote|possibilidade de o imovel"
                          r"|quando (essa|esta|tal) modalidade|estiver (expressamente )?previst")
# o trecho só menciona a forma de pagamento como exceção ou hipótese: não afirma nada
_MENCAO = re.compile(r"\bexceto\b|\bsalvo\b|\bem caso de\b|\bno caso de\b|\bse houver\b|\bcaso haja\b|\bhipotese de\b"
                     r"|\bquando houver\b|inadimplemento")
# condição geral do leilão ou do vendedor (vale para vários imóveis), não a do lote
_GERAL = re.compile(r"\bimoveis\b|\blotes\b|a partir de r\$|para arrematac|taxa vigente|\bem ate \d+ meses\b"
                    r"|condic\w* (gerais|do leilao)|comitente|vendedor oferec")
# hipótese de regra geral ("caso seja admitido", "para os imóveis que podem"): não diz nada deste imóvel
_HIPOTESE = re.compile(r"\bcaso\b|\bpoder(a|ao|em|iam)?\b|\bpodem\b|desejarem|\bquando\b|para os imoveis que|previsao de"
                       r"|declaro|lavagem|\bnas vendas com\b|\bos interessados\b|\bpara os contratos\b|ou nao de")
_RESTRICAO = re.compile(r"entrada minima|desde que|sinal de \d|sujeit[oa] a (analise|aprovacao)|valid[oa] apenas|somente para"
                        r"|acima de r\$|minimo de \d+ ?%|ate \d+ (parcelas|meses|prestacoes)|em \d+ (parcelas|prestacoes)")
_NEG = r"(nao (e |sera )?(permitid[oa]|aceit[oa]|admitid[oa])|nao (permite|aceita|admite)|vedad[oa]|sem possibilidade de|proibid[oa])"

_EXCLUSIVO = re.compile(r"\b(somente|exclusivamente|apenas|unicamente)\b[^|;]{0,20}\ba vista\b"
                        r"|\ba vista\b[^|;]{0,6}\b(somente|exclusivamente|apenas)\b"
                        r"|\b(somente|exclusivamente|apenas)\b[^|;]{0,12}recursos proprios")
_A_VISTA = re.compile(r"\ba vista\b|recursos proprios")
_FIN_NEG = re.compile(_NEG + r"[^.|;]{0,40}\b(financiamento|credito imobiliario|financiad)"
                      r"|\b(financiamento|credito imobiliario)\b[^.|;]{0,25}\b(nao (e )?(permitid|aceit|admitid)|vedad)")
_FIN_POS = re.compile(r"\b(permite|aceita|admite|admitem|aceitam|permitem|admite-se|possibilidade de)\b[^.|;]{0,40}\bfinanciamento"
                      r"|\b(vista|pagamento|ou|aceita|permite|com)\b[^.|;]{0,30}\bcredito imobiliario\b|\bsaldo\b[^.|;]{0,60}\bfinanciad|\bsbpe\b"
                      r"|\bfinanciamento (bancario|imobiliario|habitacional)\b|\bcom financiamento\b|\bvia financiamento\b"
                      r"|\b(ou|e) financiamento\b|\b(ou|e) financiad[oa]\b|\bfinanciamento em ate \d+|\baceita financiamento\b")
_FGTS_NEG = re.compile(_NEG + r"[^.|;]{0,40}\bfgts\b|\bfgts\b[^.|;]{0,25}\b(nao (e )?(permitid|aceit|admitid)|vedad)"
                       r"|(?<!ou )\bsem fgts\b")
_FGTS_POS = re.compile(r"\b(permite|aceita|admite|admitem|aceitam|permitem|admite-se|possibilidade de|com|utilizacao de"
                       r"|utilizacao dos recursos do|uso de|uso do|recursos do)\b[^.|;]{0,30}\bfgts\b")
_PARC_NEG = re.compile(_NEG + r"[^.|;]{0,30}\bparcel|\bsem parcelamento\b")
_PARC_POS = re.compile(r"\bparcelad[oa]s?\b|\bparcelamento\b|\b(em|ate) \d+ (parcelas|prestacoes)\b|\ba prazo\b"
                       r"|\bart(igo)?\.? ?895\b|\bsaldo\b[^.|;]{0,40}\b\d+ (parcelas|meses)\b")
# edital: texto contratual cheio de menções processuais; só vale permissão expressa
_PERMISSAO = r"((sera|e|sao) (tambem )?(permitid[oa]s?|admitid[oa]s?|aceit[oa]s?)|\baceita\b|\badmite-se\b)"
_FIN_ESTRITO = re.compile(_PERMISSAO + r"[^.|;]{0,60}\b(financiamento|credito imobiliario)"
                          r"|condic\w* de pagamento\s*:[^|;]{0,60}\bfinanc")
_FGTS_ESTRITO = re.compile(_PERMISSAO + r"[^.|;]{0,40}\bfgts\b|condic\w* de pagamento\s*:[^|;]{0,60}\bfgts\b")
_PARC_ESTRITO = re.compile(_PERMISSAO + r"[^.|;]{0,40}\bparcel|condic\w* de pagamento\s*:[^|;]{0,60}(a prazo|parcelad)")
_PARC_FALSO = re.compile(r"parcelamento (do|de) solo|iptu|debito|tribut|condomin|6\.?766|incra|fracao minima|modulo")


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", sem_acento(s).lower()).strip()


def _segmentos(texto: str) -> List[str]:
    """Frases curtas: o anúncio usa '|' como quebra de linha; o resto, ponto final e ';'."""
    partes = re.split(r"\s*(?:\||\n|;|(?<=[\w\)])\.\s+(?=[A-ZÀ-Ú]))\s*", texto or "")
    return [p.strip(" -–•\t") for p in partes if p and p.strip(" -–•\t")]


def _evid(condicao, valor, trecho, origem, referencia=None, geral=False):
    t = trecho if len(trecho) <= TRECHO_MAX else trecho[:TRECHO_MAX - 1] + "…"
    return {"condicao": condicao, "valor": valor, "trecho": t, "origem": origem, "referencia": referencia,
            "geral": geral}


def extrair(texto: str, origem: str, referencia: Optional[str] = None, lista_fechada: bool = False,
            paragrafos: bool = False, estrito: bool = False) -> List[dict]:
    """Evidências encontradas no texto: [{condicao, valor, trecho, origem, referencia}].
    condicao 'restricao' guarda trechos de exigência (entrada mínima, aprovação de crédito...).
    lista_fechada: o texto é a lista das formas ACEITAS (página da Caixa): forma ausente = não permitida.
    paragrafos: texto de PDF, em que a quebra de linha corta a frase no meio (edital).
    estrito: só permissão expressa vira "permitido" (edital: menção a FGTS/financiamento é comum e não afirma nada)."""
    fin_pos, fgts_pos, parc_pos = ((_FIN_ESTRITO, _FGTS_ESTRITO, _PARC_ESTRITO) if estrito
                                   else (_FIN_POS, _FGTS_POS, _PARC_POS))
    if paragrafos:
        texto = re.sub(r"(?<![.:;])[ \t]*\n(?!\s*\n)[ \t]*", " ", texto or "")
    segs = _segmentos(texto)
    evid, vistos = [], set()
    geral = False
    def add(c, v, t):
        if (c, v, t) not in vistos:
            vistos.add((c, v, t)); evid.append(_evid(c, v, t, origem, referencia, geral))
    for i, seg in enumerate(segs):
        n = _norm(seg)
        if n.endswith(":") and len(n) < 40:      # só um título ("PARCELAMENTO:"): o conteúdo vem nas linhas seguintes
            continue
        anterior = _norm(segs[i - 1]) if i else ""
        if not (_PAGAMENTO.search(n) or re.search(r"forma|condic\w* de pagamento", anterior)):
            continue
        historico = bool(_HISTORICO.search(n))
        condicional = bool(_CONDICIONAL.search(n))
        mencao = bool(_MENCAO.search(n)) or bool(_HIPOTESE.search(n))
        geral = bool(_GERAL.search(n))
        if condicional:
            add("restricao", NAO_INFORMADO, seg)
        elif _RESTRICAO.search(n):
            add("restricao", NAO_INFORMADO, seg)
        # exclusividade explícita: só à vista / só recursos próprios
        if _EXCLUSIVO.search(n) and not condicional:
            add("a_vista", PERMITIDO, seg)
            add("financiamento", NAO_PERMITIDO, seg)
            add("parcelamento", NAO_PERMITIDO, seg)
            if "recursos proprios" in n and not _FGTS_POS.search(n.replace("recursos proprios", "")):
                add("fgts", NAO_PERMITIDO, seg)
        elif _A_VISTA.search(n) and not historico:
            add("a_vista", PERMITIDO, seg)
        # financiamento
        if _FIN_NEG.search(n):
            add("financiamento", NAO_PERMITIDO, seg)
        elif fin_pos.search(n) and not (historico or condicional or mencao):
            add("financiamento", PERMITIDO, seg)
        # FGTS
        if _FGTS_NEG.search(n):
            add("fgts", NAO_PERMITIDO, seg)
        elif fgts_pos.search(n) and not (condicional or mencao):
            add("fgts", PERMITIDO, seg)
        # parcelamento
        if _PARC_NEG.search(n):
            add("parcelamento", NAO_PERMITIDO, seg)
        elif parc_pos.search(n) and not _PARC_FALSO.search(n) and not (historico or condicional or mencao):
            add("parcelamento", PERMITIDO, seg)
    if lista_fechada and segs:
        resumo = " · ".join(segs)
        achadas = {e["condicao"] for e in evid}
        for c in ("financiamento", "fgts", "parcelamento"):
            if c not in achadas:
                add(c, NAO_PERMITIDO, f"Formas aceitas: {resumo}")
    return evid


def consolidar(evidencias: List[dict]) -> Dict[str, dict]:
    """{condicao: {valor, origem, evidencias}} para as 4 condições. Vale a origem mais específica que
    falou do assunto; dentro dela, permitido e não permitido ao mesmo tempo é conflito."""
    saida = {}
    for c in CONDICOES:
        doc = [e for e in evidencias if e["condicao"] == c and e["valor"] in (PERMITIDO, NAO_PERMITIDO)]
        if not doc:
            saida[c] = {"valor": NAO_INFORMADO, "origem": None, "evidencias": []}
            continue
        melhor = max(ORIGENS.get(e["origem"], 0) for e in doc)
        topo = [e for e in doc if ORIGENS.get(e["origem"], 0) == melhor]
        if any(not e.get("geral") for e in topo):     # o que é dito do próprio imóvel vale mais que a condição geral
            topo = [e for e in topo if not e.get("geral")]
        valores = {e["valor"] for e in topo}
        valor = valores.pop() if len(valores) == 1 else CONFLITO
        outras = [e for e in doc if e not in topo and e["valor"] != valor]   # inclui a condição geral divergente
        saida[c] = {"valor": valor, "origem": topo[0]["origem"], "evidencias": topo,
                    "divergencias": outras}   # fonte menos específica dizendo outra coisa: mostrar, não decidir
    return saida


def somente_a_vista(consolidado: Dict[str, dict]) -> bool:
    """Exige pagamento à vista: à vista permitido e financiamento e parcelamento expressamente não permitidos."""
    return (consolidado["a_vista"]["valor"] == PERMITIDO and consolidado["financiamento"]["valor"] == NAO_PERMITIDO
            and consolidado["parcelamento"]["valor"] == NAO_PERMITIDO)
