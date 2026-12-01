"""Fonte Portal Zuk: leitura do lote, lista do mapa e coleta de um estado. Sem rede (páginas salvas)."""
import json, os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from captacao.adaptadores.fontes.zuk import FonteZuk, dentro, interpretar_lote, lotes_da_listagem
from captacao.aplicacao.portas import ErroDeFonte
from captacao.dominio import pagamento as P

AQUI = os.path.dirname(__file__)
LOTE = open(os.path.join(AQUI, "amostras", "zuk_extrajudicial_santander.html"), encoding="utf-8").read()
JUDICIAL = open(os.path.join(AQUI, "amostras", "zuk_judicial_mg.html"), encoding="utf-8").read()


def listagem(*lotes):
    return ("<html><script>var properties =  " + json.dumps(list(lotes)) + ";\nvar x = 1;</script></html>").encode()


class Lote(unittest.TestCase):
    def test_lote_extrajudicial_santander(self):
        im = interpretar_lote(LOTE, hoje="30/11/2026")
        self.assertEqual((im.fonte, im.id_fonte, im.uf, im.cidade, im.bairro), ("zuk", "38315-239690", "SP", "SAO PAULO", "Sacomã"))
        self.assertEqual(im.endereco, "Rua Alencar Araripe, 415")
        self.assertEqual((im.preco, im.desconto_pct, im.tipo), (198120.0, 45.0, "casa"))
        self.assertEqual((im.area_privativa, im.area_terreno), (75.0, 66.0))
        self.assertIsNone(im.valor_avaliacao)          # o Zuk não mostra a avaliação: não se calcula pelo desconto
        L = im.leilao
        self.assertEqual((L.comitente, L.tipo_venda, L.ocupacao, L.matricula), ("Banco Santander Brasil S/A", "Extrajudicial", "ocupado", "784"))
        self.assertEqual((L.comissao_pct, L.incremento), (5.0, 3000.0))
        self.assertEqual(L.documentos[0].tipo, "edital")
        self.assertTrue(L.documentos[0].url.startswith("https://documentacaoleilao.portalzuk.com.br/"))

    def test_condicoes_de_pagamento_do_lote_e_nao_da_propaganda(self):
        im = interpretar_lote(LOTE, hoje="30/11/2026")
        self.assertIn("Crédito Imobiliário", im.descricao)
        self.assertNotIn("Vai financiar", im.descricao)
        self.assertNotIn("Score no Serasa", im.descricao)
        c = P.consolidar(P.extrair(im.descricao, "anuncio"))
        self.assertEqual(c["financiamento"]["valor"], "permitido")
        self.assertEqual(c["parcelamento"]["valor"], "permitido")

    def test_lote_judicial_duas_pracas(self):
        im = interpretar_lote(JUDICIAL, hoje="30/11/2026")
        self.assertEqual((im.uf, im.tipo, im.modalidade), ("MG", "terreno", "Judicial"))
        self.assertEqual([p.numero for p in im.leilao.pracas], [1, 2])
        self.assertEqual(im.preco, 66850.53)          # a 1ª praça já passou: vale a 2ª
        self.assertEqual(im.leilao.processo, "1071343-30.2023.8.26.0100")

    def test_pagina_sem_lote_vira_erro(self):
        with self.assertRaises(ErroDeFonte):
            interpretar_lote("<html><h1>Página não encontrada</h1></html>")


class Listagem(unittest.TestCase):
    def test_lotes_do_mapa_e_caixa_de_sp(self):
        lotes = lotes_da_listagem(listagem({"il": 1, "ilo": 2, "la": "-23.5", "lo": "-46.6"},
                                           {"il": 3, "ilo": 4, "la": "-16.6", "lo": "-49.2"},
                                           {"il": "x"}).decode())
        self.assertEqual([l["codigo"] for l in lotes], ["1-2", "3-4"])
        self.assertEqual([dentro(l, "SP") for l in lotes], [True, False])

    def test_sem_lista_vira_erro(self):
        with self.assertRaises(ErroDeFonte):
            lotes_da_listagem(b"<html></html>".decode())


class ClienteFalso:
    def __init__(self, paginas):
        self.paginas, self.pedidos = paginas, []

    def baixar(self, url, usar_cache=True, sob_demanda=False):
        self.pedidos.append(url)
        if url not in self.paginas:
            raise ErroDeFonte(f"o site respondeu 404 para {url}")
        return self.paginas[url]


class Coleta(unittest.TestCase):
    def test_coleta_sp_le_lotes_da_regiao_e_descarta_vizinho(self):
        base = "https://www.portalzuk.com.br"
        cli = ClienteFalso({
            f"{base}/leilao-de-imoveis/u/todos-imoveis/sp": listagem(
                {"il": 38315, "ilo": 239690, "la": "-23.56", "lo": "-46.65"},     # SP
                {"il": 38169, "ilo": 238453, "la": "-20.1", "lo": "-44.9"},       # MG, dentro da caixa
                {"il": 9, "ilo": 9, "la": "-3.7", "lo": "-38.5"}),                # CE: nem é pedido
            f"{base}/imovel/38315-239690": LOTE.encode(),
            f"{base}/imovel/38169-238453": JUDICIAL.encode()})
        c = FonteZuk(cli).coletar("SP")
        self.assertEqual([im.id_fonte for im in c.imoveis], ["38315-239690"])
        self.assertTrue(c.completa)
        self.assertNotIn(f"{base}/imovel/9-9", cli.pedidos)

    def test_lote_com_erro_deixa_coleta_incompleta(self):
        base = "https://www.portalzuk.com.br"
        cli = ClienteFalso({
            f"{base}/leilao-de-imoveis/u/todos-imoveis/sp": listagem(
                {"il": 38315, "ilo": 239690, "la": "-23.56", "lo": "-46.65"},
                {"il": 1, "ilo": 1, "la": "-23.5", "lo": "-46.6"}),
            f"{base}/imovel/38315-239690": LOTE.encode()})
        c = FonteZuk(cli).coletar("SP")
        self.assertEqual(len(c.imoveis), 1)
        self.assertFalse(c.completa)            # quem não foi lido não pode ser marcado como saído
        self.assertEqual(len(c.avisos), 1)

    def test_importar_por_link(self):
        f = FonteZuk(ClienteFalso({"https://www.portalzuk.com.br/imovel/38315-239690": LOTE.encode()}))
        url = "https://www.portalzuk.com.br/imovel/sp/sao-paulo/sacoma/rua-alencar-araripe-415/38315-239690"
        self.assertTrue(f.aceita_url(url))
        self.assertFalse(f.aceita_url("https://www.portalzuk.com.br/edital/123"))
        self.assertEqual(f.importar_url(url).id_fonte, "38315-239690")


if __name__ == "__main__":
    unittest.main()
