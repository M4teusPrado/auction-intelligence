import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from captacao.dominio import simulador
from captacao.dominio.simulador import PremissaInvalida

# Exemplo feito à mão:
# lance 100.000; leiloeiro 5% = 5.000; ITBI 3% = 3.000; registro 1,5% = 1.500;
# débitos 2.000; reforma 200 x 50 m² = 10.000; custo mensal 500 x 12 = 6.000
# investimento = 127.500
# venda 180.000; corretagem 6% = 10.800; lucro antes do IR = 41.700; IR 15% = 6.255
# lucro = 35.445; retorno = 35.445 / 127.500 = 27,80%
EXEMPLO = dict(lance=100000, comissao_leiloeiro_pct=5, itbi_pct=3, registro_pct=1.5, debitos=2000,
               desocupacao=0, reforma_m2=200, area_reforma=50, custo_mensal=500, prazo_meses=12,
               valor_venda=180000, corretagem_pct=6, ir_pct=15)


class Conta(unittest.TestCase):
    def test_exemplo_a_mao(self):
        r = simulador.simular(EXEMPLO)
        self.assertEqual(r["investimento"], 127500.0)
        custos = {c["rotulo"]: c["valor"] for c in r["custos"]}
        self.assertEqual((custos["Comissão do leiloeiro"], custos["ITBI"], custos["Escritura e registro"],
                          custos["Reforma"], custos["Custo mensal × prazo"]), (5000, 3000, 1500, 10000, 6000))
        v = r["venda"]
        self.assertEqual((v["corretagem"], v["lucro_antes_ir"], v["ir"], v["lucro"]), (10800, 41700, 6255, 35445))
        self.assertEqual(v["roi_pct"], 27.8)
        self.assertEqual(r["avisos"], [])
        self.assertEqual(r["etapas"], {"compra": 109500, "taxas_compra": 9500, "ate_vender": 18000})
        self.assertEqual(r["etapas"]["compra"] + r["etapas"]["ate_vender"], r["investimento"])
        self.assertEqual(v["recebe"], 180000 - 10800 - 6255)
        self.assertIsNone(r["financiamento"])
        # TIR: a taxa mensal devolvida deve zerar o valor presente do próprio fluxo de caixa
        fluxos = v["fluxo_caixa"]
        tir = v["tir_mes_pct"] / 100       # arredondado para exibição; tolerância cobre o arredondamento
        self.assertAlmostEqual(sum(cf / (1 + tir) ** t for t, cf in enumerate(fluxos)), 0, delta=100)
        self.assertAlmostEqual((1 + tir) ** 12 - 1, v["tir_aa_pct"] / 100, delta=0.001)

    def test_reforma_total_vale_no_lugar_do_m2(self):
        # 10.000 de reforma total = mesma conta que 200/m² × 50 m²
        r = simulador.simular({**EXEMPLO, "reforma_m2": 0, "reforma_total": 10000})
        self.assertEqual(r["investimento"], 127500.0)
        r2 = simulador.simular({**EXEMPLO, "reforma_total": 4000})      # informado ganha do m²
        self.assertEqual({c["rotulo"]: c["valor"] for c in r2["custos"]}["Reforma"], 4000)

    def test_curva_por_mes_de_venda(self):
        r = simulador.simular(EXEMPLO)
        curva = r["curva_prazo"]
        self.assertEqual([c["mes"] for c in curva], list(range(1, 25)))
        no_prazo = curva[11]                                               # mês 12 = o próprio prazo
        self.assertEqual((no_prazo["lucro"], no_prazo["roi_pct"]), (r["venda"]["lucro"], r["venda"]["roi_pct"]))
        lucros = [c["lucro"] for c in curva]
        self.assertEqual(lucros, sorted(lucros, reverse=True))             # cada mês a mais custa o custo mensal
        self.assertIsNone(simulador.simular({**EXEMPLO, "valor_venda": None}).get("curva_prazo"))
        self.assertEqual((no_prazo["recebe"], no_prazo["investimento"]), (r["venda"]["recebe"], r["investimento"]))

    def test_investimento_no_lance_maximo(self):
        r = simulador.simular({**EXEMPLO, "meta_roi_pct": 20})
        c = simulador.simular({**EXEMPLO, "lance": r["lance_maximo"]})
        self.assertEqual(r["investimento_no_lance_maximo"], c["investimento"])

    def test_prejuizo_nao_gera_imposto(self):
        r = simulador.simular({**EXEMPLO, "valor_venda": 120000})
        self.assertEqual(r["venda"]["ir"], 0)
        self.assertLess(r["venda"]["lucro"], 0)

    def test_sem_valor_de_venda_nao_calcula_retorno(self):
        p = dict(EXEMPLO); del p["valor_venda"]
        r = simulador.simular(p)
        self.assertIsNone(r["venda"])
        self.assertEqual(r["investimento"], 127500.0)
        self.assertIn("valor de venda", r["avisos"][0])

    def test_lance_maximo(self):
        # 0,85 x (151.200 - 1,095 L) = 0,20 x (1,095 L + 18.000)  =>  L = 108.649,7
        r = simulador.simular({**EXEMPLO, "meta_roi_pct": 20})
        self.assertAlmostEqual(r["lance_maximo"], 108649, delta=1)
        no_limite = simulador.simular({**EXEMPLO, "lance": r["lance_maximo"]})
        self.assertGreaterEqual(no_limite["venda"]["roi_pct"], 19.99)

    def test_lance_maximo_sem_outros_custos(self):
        # só percentuais: investimento = 1,095 L; lucro = 0,85 x (150.400 - 1,095 L)
        # 0,85 x (150.400 - 1,095 L) = 0,20 x 1,095 L  =>  127.840 = 1,14975 L  =>  L = 111.189,4
        r = simulador.simular({"lance": 98000, "valor_venda": 160000, "meta_roi_pct": 20})
        self.assertAlmostEqual(r["lance_maximo"], 111189, delta=1)
        self.assertEqual(r["avisos"], [])

    def test_meta_impossivel(self):
        r = simulador.simular({**EXEMPLO, "meta_roi_pct": 900})
        self.assertIsNone(r["lance_maximo"])
        self.assertTrue(any("meta" in a for a in r["avisos"]))

    def test_padrao_usa_dados_da_fonte_e_nao_a_avaliacao(self):
        p = simulador.padrao_para({"preco": 98000.0, "area_privativa": None, "area_total": 70.0,
                                   "valor_avaliacao": 200000.0})
        self.assertEqual((p["lance"], p["area_reforma"], p["valor_venda"]), (98000.0, 70.0, None))
        self.assertEqual(p["itbi_pct"], 3.0)


class Financiamento(unittest.TestCase):
    def test_tabela_sac_amortizacao_constante(self):
        t = simulador._tabela_amortizacao(12000, 12, 0.01, "SAC", 0.0, "mensal")
        self.assertEqual(len(t), 12)
        self.assertTrue(all(abs(l["amortizacao"] - 1000) < 0.01 for l in t))
        self.assertEqual(t[-1]["saldo"], 0.0)
        self.assertAlmostEqual(sum(l["amortizacao"] for l in t), 12000, delta=0.1)
        self.assertGreater(t[0]["parcela"], t[-1]["parcela"])     # parcela cai com o tempo

    def test_tabela_price_parcela_constante(self):
        t = simulador._tabela_amortizacao(12000, 12, 0.01, "PRICE", 0.0, "mensal")
        self.assertEqual(len(t), 12)
        self.assertTrue(all(abs(l["parcela"] - t[0]["parcela"]) < 0.01 for l in t))
        self.assertEqual(t[-1]["saldo"], 0.0)
        self.assertAlmostEqual(sum(l["amortizacao"] for l in t), 12000, delta=0.1)

    def test_correcao_anual_so_incide_no_mes_12(self):
        t = simulador._tabela_amortizacao(12000, 13, 0.0, "SAC", 0.01, "anual")
        self.assertEqual([l["correcao"] for l in t[:11]], [0.0] * 11)
        self.assertGreater(t[11]["correcao"], 0.0)                # mês 12
        self.assertEqual(t[12]["correcao"], 0.0)                  # mês 13, não é múltiplo de 12

    def test_financiado_com_entrada_100pct_equivale_a_vista(self):
        r_vista = simulador.simular(EXEMPLO)
        r_fin = simulador.simular({**EXEMPLO, "modalidade_compra": "financiado", "entrada_pct": 100,
                                   "parcelas": 12, "juros_mes_pct": 2, "sistema_amortizacao": "SAC"})
        self.assertAlmostEqual(r_fin["investimento"], r_vista["investimento"], delta=0.01)
        self.assertAlmostEqual(r_fin["venda"]["lucro"], r_vista["venda"]["lucro"], delta=0.01)

    def test_financiado_parcelas_entram_no_investimento(self):
        r = simulador.simular({**EXEMPLO, "modalidade_compra": "financiado", "entrada_pct": 20,
                               "parcelas": 12, "juros_mes_pct": 1, "sistema_amortizacao": "SAC"})
        self.assertAlmostEqual(r["investimento"], 132700, delta=1)
        self.assertEqual(r["venda"]["saldo_devedor_na_venda"], 0.0)       # parcelas == prazo
        self.assertIsNotNone(r["financiamento"])
        self.assertEqual(r["financiamento"]["valor_financiado"], 80000.0)
        self.assertEqual(len(r["financiamento"]["tabela"]), 12)

    def test_parcelas_que_nao_acabam_antes_da_venda_sao_pagas_no_final(self):
        r = simulador.simular({**EXEMPLO, "prazo_meses": 6, "modalidade_compra": "financiado",
                               "entrada_pct": 20, "parcelas": 24, "juros_mes_pct": 1,
                               "sistema_amortizacao": "PRICE"})
        self.assertGreater(r["venda"]["saldo_devedor_na_venda"], 0)
        self.assertIn("saldo devedor restante", " ".join(r["avisos"]))

    def test_validacao_modalidade_e_parcelas(self):
        with self.assertRaises(PremissaInvalida):
            simulador.simular({**EXEMPLO, "modalidade_compra": "a prazo"})
        with self.assertRaises(PremissaInvalida):
            simulador.simular({**EXEMPLO, "modalidade_compra": "financiado", "parcelas": 0})
        with self.assertRaises(PremissaInvalida):
            simulador.simular({**EXEMPLO, "sistema_amortizacao": "SAP"})


class Validacao(unittest.TestCase):
    def test_invalidos(self):
        for extra in ({"itbi_pct": 101}, {"lance": -1}, {"lance": "100"}, {"lance": True},
                      {"lance": float("nan")}, {"lance": float("inf")}, {"prazo_meses": 0},
                      {"prazo_meses": 121}, {"foo": 1}, {"lance": None}, {"itbi_pct": None},
                      {"meta_roi_pct": 5000}):
            with self.subTest(extra=extra), self.assertRaises(PremissaInvalida):
                simulador.simular({**EXEMPLO, **extra})
        with self.assertRaises(PremissaInvalida):
            simulador.simular([1, 2])

    def test_vazio_vira_padrao_ou_nulo(self):
        r = simulador.simular({"lance": 100000})
        self.assertEqual(r["premissas"]["itbi_pct"], 3.0)
        self.assertIsNone(r["premissas"]["valor_venda"])


if __name__ == "__main__":
    unittest.main()
