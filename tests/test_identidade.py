"""Mesmo imóvel em portais diferentes (matrícula + cartório; endereço como sugestão fraca)."""
import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from captacao.dominio.identidade import agrupar, matricula_num, mesmo_imovel, numero_cri


def r(i, fonte, cidade="SAO PAULO", matricula="", cartorio="", area=None, end=""):
    return {"id": i, "fonte": fonte, "cidade": cidade, "matricula": matricula, "cartorio": cartorio,
            "area_privativa": area, "chave_endereco": end}


class Regras(unittest.TestCase):
    def test_normalizacao(self):
        self.assertEqual(matricula_num("120.044"), "120044")
        self.assertEqual(matricula_num("00784"), "784")
        for txt, n in (("6º CRI - SÃO PAULO/SP", 6), ("18 CRI DE SAO PAULO", 18), ("1° CRI DE PONTAL", 1),
                       ("2º Oficial de Registro de Imóveis de Campinas", 2), ("SÃO PAULO/SP", None), ("CRI DE ATIBAIA", None)):
            self.assertEqual(numero_cri(txt), n, txt)

    def test_mesma_matricula_e_cri(self):
        self.assertEqual(mesmo_imovel(r(1, "zuk", matricula="784", cartorio="6º CRI - SÃO PAULO/SP"),
                                      r(2, "megaleiloes", matricula="784", cartorio="6 CRI DE SAO PAULO")), "matricula")

    def test_mesma_matricula_cri_diferente_nao_e_o_mesmo(self):
        self.assertIsNone(mesmo_imovel(r(1, "zuk", matricula="784", cartorio="6º CRI"),
                                       r(2, "megaleiloes", matricula="784", cartorio="14º CRI")))

    def test_cri_ausente_exige_area_ou_endereco(self):
        a = r(1, "zuk", matricula="784", cartorio="6º CRI", area=75.0)
        self.assertEqual(mesmo_imovel(a, r(2, "megaleiloes", matricula="784", cartorio="SÃO PAULO/SP", area=76.0)),
                         "matricula_provavel")
        self.assertIsNone(mesmo_imovel(a, r(3, "megaleiloes", matricula="784", cartorio="SÃO PAULO/SP", area=200.0)))

    def test_mesma_fonte_ou_cidade_diferente_nunca(self):
        self.assertIsNone(mesmo_imovel(r(1, "zuk", matricula="1", cartorio="1º CRI"), r(2, "zuk", matricula="1", cartorio="1º CRI")))
        self.assertIsNone(mesmo_imovel(r(1, "zuk", matricula="1", cartorio="1º CRI"),
                                       r(2, "megaleiloes", cidade="CAMPINAS", matricula="1", cartorio="1º CRI")))

    def test_endereco_so_com_numero(self):
        self.assertEqual(mesmo_imovel(r(1, "caixa", end="sp|sao paulo|rua anny 870"), r(2, "zuk", end="sp|sao paulo|rua anny 870")),
                         "endereco")
        self.assertIsNone(mesmo_imovel(r(1, "caixa", end="sp|sao paulo|rua anny"), r(2, "zuk", end="sp|sao paulo|rua anny")))

    def test_agrupar_transitivo(self):
        g = agrupar([r(5, "zuk", matricula="784", cartorio="6º CRI"), r(3, "megaleiloes", matricula="784", cartorio="6 CRI"),
                     r(9, "caixa", end="x"), r(7, "soleon", matricula="784", cartorio="6º CRI")])
        self.assertEqual(g, {5: (3, "matricula"), 3: (3, "matricula"), 7: (3, "matricula")})


from captacao.adaptadores.persistencia.sqlite import RepositorioSQLite
from captacao.aplicacao import identidade as uso, triagem
from captacao.dominio.modelo import DadosLeilao, ImovelCaptado


def anuncio(fonte, id_fonte, matricula, cartorio, area=70.0):
    return ImovelCaptado(fonte=fonte, id_fonte=id_fonte, uf="SP", cidade="SAO PAULO", bairro="", endereco=f"Rua {id_fonte}",
                         preco=100.0, valor_avaliacao=None, desconto_pct=None, modalidade="Extrajudicial", tipo="casa",
                         area_privativa=area, area_terreno=None, area_total=None, descricao="", link=f"https://{fonte}/{id_fonte}",
                         data_fonte="", categoria="casa", leilao=DadosLeilao(matricula=matricula, cartorio=cartorio))


class NaLista(unittest.TestCase):
    def test_fila_mostra_uma_vez_com_os_outros_anuncios(self):
        repo = RepositorioSQLite(":memory:"); self.addCleanup(repo.close)
        repo.gravar_coleta("megaleiloes", "SP", "t", [anuncio("megaleiloes", "x1", "784", "6 CRI DE SAO PAULO"),
                                                      anuncio("megaleiloes", "x2", "999", "1 CRI")])
        repo.gravar_coleta("zuk", "SP", "t", [anuncio("zuk", "1-2", "784", "6º CRI - SÃO PAULO/SP")])
        c = uso.atualizar(repo)
        self.assertEqual((c["anuncios"], c["unicos"]), (3, 2))
        itens = triagem.listar(repo, {})["itens"]
        self.assertEqual(sorted(i["id_fonte"] for i in itens), ["x1", "x2"])
        x1 = next(i for i in itens if i["id_fonte"] == "x1")
        self.assertEqual([o["fonte"] for o in x1["outros_anuncios"]], ["zuk"])
        self.assertEqual(triagem.listar(repo, {"mostrar_repetidos": ["1"]})["total"], 3)
        self.assertEqual(triagem.listar(repo, {"busca": ["Rua 1-2"]})["total"], 1)   # a busca sempre acha


if __name__ == "__main__":
    unittest.main()
