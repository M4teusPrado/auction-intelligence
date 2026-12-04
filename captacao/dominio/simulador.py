"""Simulador de custos e retorno de um imóvel de leilão. Regra fixa, sem IA.

Todas as premissas são visíveis e editáveis. Os valores padrão são EXEMPLOS a
confirmar com quem opera (Ruan), não verdade: percentuais comuns de mercado onde
existe referência, e zero onde o valor depende do imóvel (débitos, reforma...).
O valor de venda não tem padrão: a avaliação da Caixa não é valor de mercado.
"""
import math
from typing import Dict, Optional

# chave: (rótulo, unidade, padrão, explicação, grupo)
PREMISSAS = {
    "lance": ("Lance / preço de compra", "R$", None,
              "Começa no preço da Caixa; no leilão o lance final pode ser maior.", "compra"),
    "comissao_leiloeiro_pct": ("Comissão do leiloeiro", "%", 5.0,
              "Comum em leilão com leiloeiro (5% sobre o lance). Em venda direta costuma não haver.", "compra"),
    "itbi_pct": ("ITBI", "%", 3.0,
              "3% na cidade de São Paulo; cada cidade tem alíquota própria. Calculado sobre o lance "
              "(a prefeitura pode usar o valor venal, se maior).", "compra"),
    "registro_pct": ("Escritura e registro", "%", 1.5,
              "Estimativa genérica; o custo real segue a tabela do cartório do estado.", "compra"),
    "debitos": ("Débitos que ficam com o comprador", "R$", 0.0,
              "IPTU e condomínio atrasados, conforme o edital. Preencher depois da investigação.", "custos"),
    "desocupacao": ("Desocupação", "R$", 0.0,
              "Advogado ou acordo, se o imóvel estiver ocupado.", "custos"),
    "reforma_total": ("Reforma (total)", "R$", 0.0,
              "Quanto você acha que vai gastar com a reforma, no total. Quando informado, vale no lugar "
              "de reforma por m² × área.", "custos"),
    "reforma_m2": ("Reforma por m²", "R$/m²", 0.0, "Preencher conforme o estado do imóvel.", "custos"),
    "area_reforma": ("Área a reformar", "m²", None,
              "Começa na área privativa (ou total) informada pela Caixa.", "custos"),
    "custo_mensal": ("Custo mensal até vender", "R$/mês", 0.0,
              "IPTU, condomínio e contas enquanto o imóvel não é vendido.", "custos"),
    "prazo_meses": ("Prazo até a venda", "meses", 12.0,
              "Da arrematação até receber o valor da venda.", "venda"),
    "valor_venda": ("Valor de venda estimado", "R$", None,
              "Sem padrão: a avaliação da Caixa não é valor de mercado. Use pesquisa de mercado.", "venda"),
    "corretagem_pct": ("Corretagem na venda", "%", 6.0,
              "Referência comum de comissão de corretor; negociável.", "venda"),
    "ir_pct": ("Imposto sobre o ganho", "%", 15.0,
              "Ganho de capital de pessoa física, simplificado (sem isenções nem deduções). "
              "Confirmar com contador.", "venda"),
    "meta_roi_pct": ("Retorno mínimo desejado", "%", None,
              "Opcional. Com ele o simulador calcula o lance máximo que ainda atinge esse retorno.", "venda"),
    "entrada_pct": ("Entrada", "%", 20.0,
              "Percentual do lance pago na arrematação; o restante é parcelado/financiado. "
              "Sem efeito na modalidade à vista (sempre 100%).", "financiamento"),
    "parcelas": ("Número de parcelas", "meses", 12.0,
              "Quantidade de parcelas mensais do parcelamento judicial ou financiamento. "
              "Sem efeito na modalidade à vista.", "financiamento"),
    "juros_mes_pct": ("Juros ao mês", "%", 0.0,
              "Taxa de juros mensal do parcelamento/financiamento. Sem efeito na modalidade à vista.", "financiamento"),
    "correcao_pct": ("Correção monetária", "%", 0.0,
              "Percentual de correção do saldo devedor por período (ver período da correção), além dos "
              "juros. Sem efeito na modalidade à vista.", "financiamento"),
}
# chave: (rótulo, valores possíveis, padrão, explicação) — escolha entre opções, não número.
OPCOES = {
    "modalidade_compra": ("Modalidade de compra", ["vista", "parcelado", "financiado"], "vista",
              "À vista: paga o lance todo na arrematação. Parcelado: parcelamento judicial do próprio "
              "processo (condições no edital). Financiado: financiamento bancário após a arrematação. "
              "Parcelado e financiado usam a mesma conta (entrada, parcelas, juros, sistema)."),
    "sistema_amortizacao": ("Sistema de amortização", ["SAC", "PRICE"], "SAC",
              "SAC: amortização fixa, parcela cai com o tempo. PRICE: parcela fixa do início ao fim."),
    "periodo_correcao": ("Período da correção monetária", ["mensal", "anual"], "mensal",
              "Com que frequência a correção monetária é aplicada ao saldo devedor."),
}
PERCENTUAIS = {k for k, v in PREMISSAS.items() if v[1] == "%" and k != "meta_roi_pct"}
LIMITE = 1e10


class PremissaInvalida(ValueError):
    pass


def padrao_para(imovel: dict) -> Dict[str, Optional[float]]:
    """Premissas padrão preenchidas com o que a fonte informa sobre o imóvel."""
    p = {k: v[2] for k, v in PREMISSAS.items()}
    p.update({k: v[2] for k, v in OPCOES.items()})
    p["lance"] = imovel.get("preco")
    p["area_reforma"] = imovel.get("area_privativa") or imovel.get("area_total")
    lei = imovel.get("leilao") or {}
    if lei.get("comissao_pct") is not None:       # comissão informada pela fonte vale mais que o exemplo
        p["comissao_leiloeiro_pct"] = lei["comissao_pct"]
    return p


def validar(premissas) -> Dict[str, Optional[float]]:
    if not isinstance(premissas, dict):
        raise PremissaInvalida("premissas devem ser um objeto")
    extras = set(premissas) - set(PREMISSAS) - set(OPCOES)
    if extras:
        raise PremissaInvalida("premissa desconhecida: " + ", ".join(sorted(extras)))
    p = {}
    for k, (rotulo, valores, padrao, _) in OPCOES.items():
        v = premissas.get(k, padrao)
        if v not in valores:
            raise PremissaInvalida(f"{rotulo}: use um de: " + ", ".join(valores))
        p[k] = v
    for k, (rotulo, unidade, padrao, _, _) in PREMISSAS.items():
        v = premissas.get(k, padrao)
        if v is None or v == "":
            p[k] = None
            continue
        if isinstance(v, bool) or not isinstance(v, (int, float)):
            raise PremissaInvalida(f"{rotulo}: deve ser um número")
        v = float(v)
        if not math.isfinite(v) or v < 0 or v > LIMITE:
            raise PremissaInvalida(f"{rotulo}: fora do intervalo aceito")
        if k in PERCENTUAIS and v > 100:
            raise PremissaInvalida(f"{rotulo}: percentual acima de 100")
        if k == "meta_roi_pct" and v > 1000:
            raise PremissaInvalida(f"{rotulo}: acima de 1000%")
        p[k] = v
    if p["prazo_meses"] is None or not 1 <= p["prazo_meses"] <= 120:
        raise PremissaInvalida("Prazo até a venda: entre 1 e 120 meses")
    if p["modalidade_compra"] != "vista" and (p["parcelas"] is None or not 1 <= p["parcelas"] <= 600):
        raise PremissaInvalida("Número de parcelas: entre 1 e 600 para parcelado ou financiado")
    for k in PREMISSAS:
        if PREMISSAS[k][2] is not None and p[k] is None:
            raise PremissaInvalida(f"{PREMISSAS[k][0]}: informe um valor")
    return p


def _parcela_price(principal: float, n: int, juros: float) -> float:
    if n <= 0:
        return 0.0
    if juros == 0:
        return principal / n
    fator = (1 + juros) ** n
    return principal * juros * fator / (fator - 1)


def _tabela_amortizacao(principal: float, n: int, juros: float, sistema: str,
                         correcao: float, periodo_correcao: str) -> list:
    """Uma linha por mês (1..n): parcela, juros, amortização, correção aplicada e saldo após o mês.
    SAC: amortização constante, parcela cai. PRICE: parcela constante. A correção monetária incide
    sobre o saldo devedor no início do período (mensal: todo mês; anual: só nos múltiplos de 12),
    antes do cálculo dos juros do mês — a mesma ordem usada no SFH/SFI."""
    linhas, saldo = [], principal
    amort_fixa = principal / n if n > 0 else 0.0
    parcela_fixa = _parcela_price(principal, n, juros) if sistema == "PRICE" else None
    for mes in range(1, n + 1):
        correcao_mes = 0.0
        if correcao > 0 and (periodo_correcao == "mensal" or mes % 12 == 0):
            correcao_mes = saldo * correcao
            saldo += correcao_mes
        juros_mes = saldo * juros
        if sistema == "PRICE":
            parcela, amort = parcela_fixa, parcela_fixa - juros_mes
        else:
            amort, parcela = amort_fixa, amort_fixa + juros_mes
        saldo = max(0.0, saldo - amort)
        linhas.append({"mes": mes, "parcela": round(parcela, 2), "juros": round(juros_mes, 2),
                        "amortizacao": round(amort, 2), "correcao": round(correcao_mes, 2),
                        "saldo": round(saldo, 2)})
    return linhas


def _tir_mensal(fluxos: list) -> Optional[float]:
    """Taxa mensal que zera o valor presente do fluxo (fluxos[0] é o mês da compra, geralmente
    negativo). None quando não há troca de sinal no intervalo testado (ex.: nunca há retorno)."""
    def vpl(r):
        return sum(cf / (1 + r) ** t for t, cf in enumerate(fluxos))
    lo, hi = -0.99, 10.0
    v_lo, v_hi = vpl(lo), vpl(hi)
    if (v_lo > 0) == (v_hi > 0):
        return None
    for _ in range(100):
        meio = (lo + hi) / 2
        v_meio = vpl(meio)
        if (v_meio > 0) == (v_lo > 0):
            lo, v_lo = meio, v_meio
        else:
            hi = meio
    return (lo + hi) / 2


def _conta(p: dict, lance: float) -> dict:
    pct = lambda k: (p[k] or 0) / 100
    leiloeiro = lance * pct("comissao_leiloeiro_pct")
    itbi = lance * pct("itbi_pct")
    registro = lance * pct("registro_pct")
    # o total informado vale mais que a conta por m² (achado 04/12: R$/m² × área confundia quem simula)
    reforma = p["reforma_total"] if p.get("reforma_total") else (p["reforma_m2"] or 0) * (p["area_reforma"] or 0)
    custo_mensal = p["custo_mensal"] or 0.0
    prazo = int(p["prazo_meses"])

    financiado = p["modalidade_compra"] != "vista"
    if financiado:
        valor_entrada = lance * pct("entrada_pct")
        valor_financiado = lance - valor_entrada
        n_parcelas = int(p["parcelas"])
        tabela = _tabela_amortizacao(valor_financiado, n_parcelas, pct("juros_mes_pct"),
                                      p["sistema_amortizacao"], pct("correcao_pct"), p["periodo_correcao"])
    else:
        valor_entrada, valor_financiado, n_parcelas, tabela = lance, 0.0, 0, []

    desembolso_inicial = (valor_entrada + leiloeiro + itbi + registro
                           + p["debitos"] + p["desocupacao"] + reforma)
    meses_financ = min(n_parcelas, prazo)
    soma_parcelas = sum(t["parcela"] for t in tabela[:meses_financ])
    manutencao = custo_mensal * prazo
    investimento = desembolso_inicial + soma_parcelas + manutencao
    saldo_devedor_na_venda = tabela[prazo - 1]["saldo"] if n_parcelas > prazo else 0.0

    r = {"leiloeiro": leiloeiro, "itbi": itbi, "registro": registro, "reforma": reforma,
         "manutencao": manutencao, "valor_entrada": valor_entrada, "valor_financiado": valor_financiado,
         "desembolso_inicial": desembolso_inicial, "soma_parcelas": soma_parcelas,
         "saldo_devedor_na_venda": saldo_devedor_na_venda, "tabela_financiamento": tabela,
         "investimento": investimento}
    if p["valor_venda"] is not None:
        corretagem = p["valor_venda"] * pct("corretagem_pct")
        lucro_antes_ir = p["valor_venda"] - corretagem - saldo_devedor_na_venda - investimento
        ir = max(0.0, lucro_antes_ir) * pct("ir_pct")
        lucro = lucro_antes_ir - ir
        recebe = p["valor_venda"] - corretagem - ir - saldo_devedor_na_venda
        roi = lucro / investimento if investimento > 0 else None
        fluxos = [-desembolso_inicial]
        for mes in range(1, prazo + 1):
            saida = custo_mensal + (tabela[mes - 1]["parcela"] if mes <= n_parcelas else 0.0)
            fluxos.append((recebe if mes == prazo else 0.0) - saida)
        tir_mes = _tir_mensal(fluxos)
        tir_aa = (1 + tir_mes) ** 12 - 1 if tir_mes is not None else None
        r.update(corretagem=corretagem, lucro_antes_ir=lucro_antes_ir, ir=ir, lucro=lucro, recebe=recebe,
                 roi=roi, tir_mes=tir_mes, tir_aa=tir_aa, fluxo_caixa=fluxos)
    return r


def _lance_maximo(p: dict) -> Optional[float]:
    """Maior lance cujo retorno ainda atinge a meta (o retorno cai quando o lance sobe)."""
    meta = p["meta_roi_pct"] / 100
    def atinge(lance):
        roi = _conta(p, lance).get("roi")
        return roi is not None and roi >= meta
    # parte de R$ 1, não de zero: com lance zero e sem outros custos o investimento
    # seria zero e o retorno ficaria indefinido
    if not atinge(1.0):
        return None
    lo, hi = 1.0, p["valor_venda"]
    for _ in range(80):
        meio = (lo + hi) / 2
        lo, hi = (meio, hi) if atinge(meio) else (lo, meio)
    return math.floor(lo)


def curva_prazo(p: dict, ate: int = 24) -> list:
    """Lucro e retorno conforme o mês da venda (1..max(ate, prazo)), com as mesmas premissas:
    mostra até quando a venda ainda dá lucro. Só com valor de venda informado."""
    fim = max(ate, int(p["prazo_meses"]))
    saida = []
    for mes in range(1, fim + 1):
        c = _conta({**p, "prazo_meses": float(mes)}, p["lance"])
        saida.append({"mes": mes, "lucro": round(c["lucro"], 2), "recebe": round(c["recebe"], 2),
                      "investimento": round(c["investimento"], 2),
                      "roi_pct": None if c["roi"] is None else round(c["roi"] * 100, 2),
                      "tir_aa_pct": None if c["tir_aa"] is None else round(c["tir_aa"] * 100, 2)})
    return saida


def simular(premissas) -> dict:
    p = validar(premissas)
    avisos = []
    if p["lance"] is None:
        raise PremissaInvalida("Lance / preço de compra: informe um valor")
    c = _conta(p, p["lance"])
    linhas = [
        ("Lance / preço de compra", p["lance"]),
        ("Comissão do leiloeiro", c["leiloeiro"]),
        ("ITBI", c["itbi"]),
        ("Escritura e registro", c["registro"]),
        ("Débitos que ficam com o comprador", p["debitos"]),
        ("Desocupação", p["desocupacao"]),
        ("Reforma", c["reforma"]),
        ("Custo mensal × prazo", c["manutencao"]),
    ]
    financiado = p["modalidade_compra"] != "vista"
    if financiado:
        linhas.append(("Parcelas pagas até a venda", c["soma_parcelas"]))
        if c["saldo_devedor_na_venda"]:
            linhas.append(("Saldo devedor pago na venda", c["saldo_devedor_na_venda"]))
    r = {"premissas": p, "custos": [{"rotulo": a, "valor": round(b, 2)} for a, b in linhas],
         "investimento": round(c["investimento"], 2), "venda": None, "lance_maximo": None,
         "financiamento": None if not financiado else {
             "valor_entrada": round(c["valor_entrada"], 2), "valor_financiado": round(c["valor_financiado"], 2),
             "parcela_1": c["tabela_financiamento"][0]["parcela"] if c["tabela_financiamento"] else None,
             "parcela_ultima": c["tabela_financiamento"][-1]["parcela"] if c["tabela_financiamento"] else None,
             "tabela": c["tabela_financiamento"]},
         "etapas": {   # subtotais na ordem em que a tela mostra a conta
             "compra": round(c["valor_entrada"] + c["leiloeiro"] + c["itbi"] + c["registro"], 2),
             "taxas_compra": round(c["leiloeiro"] + c["itbi"] + c["registro"], 2),
             "ate_vender": round(p["debitos"] + p["desocupacao"] + c["reforma"] + c["manutencao"]
                                  + c["soma_parcelas"], 2)}}
    if p["valor_venda"] is None:
        avisos.append("Informe o valor de venda estimado para calcular lucro e retorno.")
    else:
        roi = c["roi"]
        r["venda"] = {"valor_venda": p["valor_venda"], "corretagem": round(c["corretagem"], 2),
                      "lucro_antes_ir": round(c["lucro_antes_ir"], 2), "ir": round(c["ir"], 2),
                      "saldo_devedor_na_venda": round(c["saldo_devedor_na_venda"], 2),
                      "recebe": round(c["recebe"], 2),
                      "lucro": round(c["lucro"], 2),
                      "roi_pct": None if roi is None else round(roi * 100, 2),
                      "tir_mes_pct": None if c["tir_mes"] is None else round(c["tir_mes"] * 100, 2),
                      "tir_aa_pct": None if c["tir_aa"] is None else round(c["tir_aa"] * 100, 2),
                      "fluxo_caixa": [round(f, 2) for f in c["fluxo_caixa"]]}
        r["curva_prazo"] = curva_prazo(p)
        if p["meta_roi_pct"] is not None:
            r["lance_maximo"] = _lance_maximo(p)
            if r["lance_maximo"] is not None:      # quanto sai do bolso, no total, dando o lance máximo
                r["investimento_no_lance_maximo"] = round(_conta(p, r["lance_maximo"])["investimento"], 2)
            if r["lance_maximo"] is None:
                avisos.append("Nem com lance zero a meta de retorno é atingida com essas premissas.")
    if (p["reforma_m2"] or 0) > 0 and not p["area_reforma"]:
        avisos.append("Reforma por m² informada, mas a área a reformar está vazia.")
    if financiado and p["parcelas"] and p["parcelas"] > p["prazo_meses"] and r["venda"] is not None:
        avisos.append("As parcelas não acabam até o prazo de venda: o saldo devedor restante é "
                       "pago com o dinheiro da venda.")
    r["avisos"] = avisos
    return r


def descricao_premissas() -> list:
    return [{"chave": k, "rotulo": v[0], "unidade": v[1], "padrao": v[2], "explicacao": v[3], "grupo": v[4]}
            for k, v in PREMISSAS.items()]


def descricao_opcoes() -> list:
    return [{"chave": k, "rotulo": v[0], "valores": v[1], "padrao": v[2], "explicacao": v[3]}
            for k, v in OPCOES.items()]
