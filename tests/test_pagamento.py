"""Condições de pagamento: só o que está escrito, com o trecho que prova. Frases reais das fontes."""
import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from captacao.dominio import pagamento as P


def valores(texto, origem="anuncio", **kw):
    c = P.consolidar(P.extrair(texto, origem, **kw))
    return {k: v["valor"] for k, v in c.items()}


class Extrair(unittest.TestCase):
    def test_somente_a_vista(self):
        v = valores("Desocupação por conta do adquirente, nos termos do art. 30 da lei 9.514/97. Pagamento somente à vista.")
        self.assertEqual(v, {"financiamento": "nao_permitido", "fgts": "nao_informado",
                             "parcelamento": "nao_permitido", "a_vista": "permitido"})

    def test_somente_a_vista_vedado_fgts(self):
        v = valores("Casa, 122,5 m2 de área privativa. SOMENTE À VISTA, VEDADA A UTILIZAÇÃO DE FGTS. IPTU: 04317700409")
        self.assertEqual(v["fgts"], "nao_permitido")
        self.assertEqual(v["financiamento"], "nao_permitido")

    def test_exclusivamente_recursos_proprios(self):
        v = valores("Exclusivamente à vista (somente recursos próprios).")
        self.assertEqual(v["fgts"], "nao_permitido")
        self.assertEqual(v["a_vista"], "permitido")

    def test_zuk_credito_imobiliario_e_parcelas(self):
        ev = P.extrair("Condições de pagamento | À vista ou Crédito Imobiliário (sujeito à análise) | "
                       "Sinal de 20% e o saldo em 420 parcelas mensais - válido apenas para arrematação com valor acima de "
                       "R$ 90.000,00", "anuncio")
        c = P.consolidar(ev)
        self.assertEqual(c["financiamento"]["valor"], "permitido")
        self.assertEqual(c["parcelamento"]["valor"], "permitido")
        self.assertIn("Crédito Imobiliário", c["financiamento"]["evidencias"][0]["trecho"])
        self.assertTrue(any(e["condicao"] == "restricao" and "sujeito" in e["trecho"] for e in ev))

    def test_frase_condicional_nao_vira_permitido(self):
        ev = P.extrair("Financiamento imobiliário: entrada mínima de 40% com recursos próprios, paga diretamente ao VENDEDOR, "
                       "e saldo de até 60% financiado por instituição financeira, somente para os lotes que permitirem essa "
                       "modalidade.", "anuncio")
        self.assertEqual(P.consolidar(ev)["financiamento"]["valor"], "nao_informado")
        self.assertTrue(any(e["condicao"] == "restricao" for e in ev))

    def test_excecao_e_mencao_nao_afirmam(self):
        v = valores("Prazo: Estimativa de 120 dias, após a aprovação da venda e compra pelo Vendedor "
                    "(exceto financiamento imobiliário ou uso de FGTS).")
        self.assertEqual(v["financiamento"], "nao_informado")
        self.assertEqual(v["fgts"], "nao_informado")

    def test_falsos_positivos(self):
        for t in ("Lotes 17 e 18 da Quadra J, do loteamento Parque Bela Vista, matrícula 92.072.",
                  "cedeu o crédito para a sociedade Travessia Securitizadora de Créditos Financeiros X S.A.",
                  "R.5 - alienação fiduciária em garantia de financiamento ao Banco X.",
                  "Loteamento aprovado nos termos da lei de parcelamento do solo (6.766/79).",
                  "Débitos de IPTU parcelados junto à Prefeitura."):
            self.assertEqual(set(valores(t).values()), {"nao_informado"}, t)

    def test_condicao_do_lote_vale_mais_que_a_geral(self):
        v = valores("À vista ou Financiamento em até 420 meses | *Imóveis a partir de R$ 90.000,00 com financiamento "
                    "de R$ 60.000,00. | Ocupado. Pagamento somente à vista.")
        self.assertEqual(v["financiamento"], "nao_permitido")

    def test_conflito_no_mesmo_nivel(self):
        self.assertEqual(valores("Aceita financiamento. | Não aceita financiamento.")["financiamento"], "conflito")

    def test_lista_fechada_da_pagina_caixa(self):
        v = valores("Recursos próprios.\nPermite utilização de FGTS. Consulte condições e enquadramento.",
                    "pagina_fonte", lista_fechada=True)
        self.assertEqual(v, {"financiamento": "nao_permitido", "fgts": "permitido",
                             "parcelamento": "nao_permitido", "a_vista": "permitido"})
        v = valores("Recursos próprios.\nPermite utilização de FGTS.\nPermite financiamento - SBPE. Consulte condições.",
                    "pagina_fonte", lista_fechada=True)
        self.assertEqual(v["financiamento"], "permitido")

    def test_origem_mais_especifica_vence_e_divergencia_aparece(self):
        ev = (P.extrair("Pagamento somente à vista.", "anuncio")
              + P.extrair("Permite financiamento - SBPE.", "pagina_fonte", lista_fechada=True))
        c = P.consolidar(ev)
        self.assertEqual(c["financiamento"]["valor"], "permitido")
        self.assertEqual(c["financiamento"]["origem"], "pagina_fonte")
        self.assertEqual(c["financiamento"]["divergencias"][0]["origem"], "anuncio")

    def test_somente_a_vista_derivado(self):
        self.assertTrue(P.somente_a_vista(P.consolidar(P.extrair("Pagamento somente à vista.", "anuncio"))))
        self.assertFalse(P.somente_a_vista(P.consolidar(P.extrair("À vista ou parcelado em 30 parcelas.", "anuncio"))))

    def test_edital_estrito_ignora_mencoes(self):
        texto = ("Todas as eventuais taxas ou tarifas exigidas para uso do FGTS deverão ser pagas pelo COMPRADOR.\n"
                 "responsabilizar-se pela emissão do contrato de crédito imobiliário.\n"
                 "Obter a Certidão de Matrícula (venda à vista com ou sem FGTS ou financiamento).")
        self.assertEqual(set(valores(texto, "edital", paragrafos=True, estrito=True).values()) - {"permitido"},
                         {"nao_informado"})
        self.assertEqual(valores(texto, "edital", paragrafos=True, estrito=True)["fgts"], "nao_informado")

    def test_edital_permissao_expressa_com_restricao(self):
        ev = P.extrair("Será permitido o pagamento através de financiamento imobiliário com outra instituição\n"
                       "financeira, desde que o imóvel esteja desocupado.", "edital", paragrafos=True, estrito=True)
        self.assertEqual(P.consolidar(ev)["financiamento"]["valor"], "permitido")
        self.assertTrue(any(e["condicao"] == "restricao" for e in ev))

    def test_edital_negacao(self):
        v = valores("Não é permitida a utilização do FGTS, nem de cartas de crédito para adquirir imóveis no leilão.",
                    "edital", paragrafos=True, estrito=True)
        self.assertEqual(v["fgts"], "nao_permitido")

    def test_titulo_sozinho_nao_afirma(self):
        self.assertEqual(valores("PARCELAMENTO:")["parcelamento"], "nao_informado")


if __name__ == "__main__":
    unittest.main()


from captacao.adaptadores.persistencia.sqlite import RepositorioSQLite
from captacao.aplicacao import pagamento as uso, triagem
from captacao.dominio.modelo import ImovelCaptado


def lote(id_fonte, descricao):
    return ImovelCaptado(fonte="megaleiloes", id_fonte=id_fonte, uf="SP", cidade="SOROCABA", bairro="", endereco=f"Rua {id_fonte}",
                         preco=100000.0, valor_avaliacao=150000.0, desconto_pct=33.0, modalidade="Extrajudicial",
                         tipo="casa", area_privativa=None, area_terreno=None, area_total=None, descricao=descricao,
                         link=f"https://exemplo/{id_fonte}", data_fonte="", categoria="casa")


class CasoDeUso(unittest.TestCase):
    def setUp(self):
        self.repo = RepositorioSQLite(":memory:"); self.addCleanup(self.repo.close)
        self.repo.gravar_coleta("megaleiloes", "", "t", [
            lote("1", "Condições de pagamento | À vista ou Crédito Imobiliário (sujeito à análise)"),
            lote("2", "Ocupado. Pagamento somente à vista."),
            lote("3", "Casa térrea, 2 dormitórios.")])
        self.ids = {r[1]: r[0] for r in self.repo.con.execute("SELECT id, id_fonte FROM imoveis")}

    def anexar_edital(self, imovel_id, paginas):
        a = self.repo.inserir_anexo(imovel_id, "edital", "Edital.pdf", "x.pdf", 1, "sha" + str(len(paginas)), "2026-11-30")
        self.repo.gravar_leitura(a, "lido", paginas)

    def test_filtros_e_contagem(self):
        uso.atualizar_varios(self.repo, self.ids.values(), "2026-11-30T10:00:00")
        self.assertEqual([i["id_fonte"] for i in triagem.listar(self.repo, {"financiamento": ["1"]})["itens"]], ["1"])
        c = self.repo.contar_pagamento()["financiamento"]
        self.assertEqual(c, {"permitido": 1, "nao_permitido": 1, "nao_informado": 1})
        f = uso.da_ficha(self.repo, self.ids["2"])
        self.assertTrue(f["somente_a_vista"])
        fin = next(x for x in f["condicoes"] if x["condicao"] == "financiamento")
        self.assertEqual(fin["evidencias"][0]["trecho"], "Pagamento somente à vista.")

    def test_edital_do_lote_entra_e_coletivo_fica_de_fora(self):
        self.anexar_edital(self.ids["3"], ["Será permitido o pagamento através de financiamento imobiliário."])
        self.assertEqual(uso.atualizar(self.repo, self.ids["3"])["resumo"]["financiamento"], "permitido")
        repo, iid = self.repo, self.ids["3"]
        repo.con.execute("DELETE FROM anexo_paginas"); repo.con.execute("DELETE FROM anexos")
        self.anexar_edital(iid, ["Tabela: 8787715548453 casa | 8787717130294 apto",
                                 "SOMENTE À VISTA, VEDADA A UTILIZAÇÃO DE FGTS"])
        self.assertEqual(uso.atualizar(repo, iid)["resumo"]["financiamento"], "nao_informado")
