"""Página do imóvel na Caixa: texto das formas de pagamento, situação e filtro (via condições de pagamento). Sem rede."""
import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from captacao.adaptadores.fontes.caixa import FonteCaixa, FormatoInesperado, interpretar_detalhe
from captacao.adaptadores.persistencia.sqlite import RepositorioSQLite
from captacao.aplicacao import ficha, triagem
from captacao.aplicacao.portas import ErroDeFonte
sys.path.insert(0, os.path.dirname(__file__))
from test_sob_demanda import imovel_caixa

with open(os.path.join(os.path.dirname(__file__), "exemplo_caixa_detalhe.html"), "rb") as f:
    PAGINA = f.read()

SEM_FINANCIAMENTO = ("<p>Valor de avaliação: R$ 1,00</p><p>FORMAS DE PAGAMENTO ACEITAS:<br />Recursos próprios.<br />"
                     "<br />REGRAS PARA PAGAMENTO DAS DESPESAS (caso existam):<br />Condomínio: comprador.</p>")


class Leitura(unittest.TestCase):
    def test_pagina_real_em_disputa_com_financiamento_e_fgts(self):
        d = interpretar_detalhe(PAGINA.decode("utf-8"))
        self.assertEqual(d["situacao_site"], "Imóvel em disputa")
        self.assertEqual(d["formas"], ["Recursos próprios.", "Permite utilização de FGTS. Consulte condições e enquadramento.",
                                       "Permite financiamento - SBPE. Consulte condições antes de efetuar a proposta."])
        self.assertTrue(d["despesas"][0].startswith("Condomínio"))

    def test_so_recursos_proprios_nao_aceita(self):
        d = interpretar_detalhe(SEM_FINANCIAMENTO)
        self.assertEqual(d["formas"], ["Recursos próprios."])
        self.assertEqual(d["situacao_site"], "")

    def test_pagina_sem_dados_vira_erro(self):
        with self.assertRaises(FormatoInesperado):
            interpretar_detalhe("<html><body>Imóvel não encontrado</body></html>")


class Baixador:
    def __init__(self, dados=PAGINA, erro=None):
        self.pedidos, self.dados, self.erro = [], dados, erro

    def baixar(self, url, usar_cache=True, sob_demanda=False):
        self.pedidos.append((url, usar_cache, sob_demanda))
        if self.erro:
            raise ErroDeFonte(self.erro)
        return self.dados


class Consulta(unittest.TestCase):
    def setUp(self):
        self.repo = RepositorioSQLite(":memory:"); self.addCleanup(self.repo.close)
        self.repo.gravar_coleta("caixa", "SP", "t", [imovel_caixa()])
        self.iid = self.repo.con.execute("SELECT id FROM imoveis").fetchone()[0]
        self.fontes = {"caixa": FonteCaixa(baixar_lista=lambda uf: b"")}

    def test_le_uma_vez_por_dia_e_sob_demanda(self):
        b = Baixador()
        r = ficha.consultar_pagina_fonte(self.repo, b, self.iid, self.fontes, agora="2026-11-30T10:00:00")
        self.assertEqual(len(r["pagina"]["formas"]), 3)
        self.assertEqual(b.pedidos, [("https://venda-imoveis.caixa.gov.br/sistema/detalhe-imovel.asp?hdnimovel=8787715548453",
                                      False, True)])
        r = ficha.consultar_pagina_fonte(self.repo, b, self.iid, self.fontes, agora="2026-11-30T20:00:00")
        self.assertFalse(r["consultada"]); self.assertEqual(len(b.pedidos), 1)
        ficha.consultar_pagina_fonte(self.repo, b, self.iid, self.fontes, agora="2026-12-01T11:00:00")
        self.assertEqual(len(b.pedidos), 2)
        f = ficha.ficha(self.repo, self.iid, fontes=self.fontes)
        self.assertEqual(f["pagina_fonte"]["situacao_site"], "Imóvel em disputa")
        fin = next(c for c in f["pagamento"]["condicoes"] if c["condicao"] == "financiamento")
        self.assertEqual((fin["valor"], fin["origem"]), ("permitido", "pagina_fonte"))
        self.assertIn("SBPE", fin["evidencias"][0]["trecho"])

    def test_erro_nao_apaga_leitura_boa(self):
        ficha.consultar_pagina_fonte(self.repo, Baixador(), self.iid, self.fontes, agora="2026-11-30T10:00:00")
        r = ficha.consultar_pagina_fonte(self.repo, Baixador(erro="o site respondeu 403"), self.iid, self.fontes,
                                         agora="2026-12-02T10:00:00")
        self.assertEqual(len(r["pagina"]["formas"]), 3)
        self.assertIsNone(r["pagina"]["erro"])

    def test_erro_sem_leitura_anterior_fica_registrado(self):
        r = ficha.consultar_pagina_fonte(self.repo, Baixador(erro="o site respondeu 403"), self.iid, self.fontes,
                                         agora="2026-11-30T10:00:00")
        self.assertEqual(r["pagina"]["erro"], "o site respondeu 403")
        self.assertEqual(r["pagina"]["formas"], [])

    def test_filtro_financiamento(self):
        self.assertEqual(triagem.listar(self.repo, {"financiamento": ["1"]})["total"], 0)
        ficha.consultar_pagina_fonte(self.repo, Baixador(), self.iid, self.fontes, agora="2026-11-30T10:00:00")
        r = triagem.listar(self.repo, {"financiamento": ["1"]})
        self.assertEqual(r["total"], 1)
        self.assertEqual(r["itens"][0]["pg_financiamento"], "permitido")
        self.assertEqual(triagem.listar(self.repo, {"fgts": ["1"]})["total"], 1)
        self.assertEqual(triagem.listar(self.repo, {"parcelamento": ["1"]})["total"], 0)
        ficha.consultar_pagina_fonte(self.repo, Baixador(SEM_FINANCIAMENTO.encode()), self.iid, self.fontes,
                                     forcar=True, agora="2026-11-30T11:00:00")
        self.assertEqual(triagem.listar(self.repo, {"financiamento": ["1"]})["total"], 0)


class BuscaAchaQuemSaiu(unittest.TestCase):
    def test_busca_por_numero_mostra_imovel_que_saiu_da_lista(self):
        repo = RepositorioSQLite(":memory:"); self.addCleanup(repo.close)
        repo.gravar_coleta("caixa", "SP", "t", [imovel_caixa()])
        repo.con.execute("UPDATE imoveis SET situacao='saiu_da_lista'"); repo.con.commit()
        self.assertEqual(triagem.listar(repo, {})["total"], 0)
        r = triagem.listar(repo, {"busca": ["8787715548453"]})
        self.assertEqual(r["total"], 1)
        self.assertEqual(r["itens"][0]["situacao"], "saiu_da_lista")


if __name__ == "__main__":
    unittest.main()
