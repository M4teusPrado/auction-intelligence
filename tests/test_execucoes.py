"""Caso de uso Executar (auditoria do job de coleta em execucoes_coleta)."""
import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from captacao.adaptadores.persistencia.sqlite import RepositorioSQLite
from captacao.aplicacao.execucoes import executar
from captacao.aplicacao.portas import Coleta, ErroDeFonte
from captacao.dominio.modelo import ImovelCaptado


def imovel(fonte, id_fonte):
    return ImovelCaptado(fonte=fonte, id_fonte=id_fonte, uf="SP", cidade="CAMPINAS", bairro="", endereco=f"RUA {id_fonte}",
                         preco=100000.0, valor_avaliacao=None, desconto_pct=None, modalidade="Leilão", tipo="casa",
                         area_privativa=50.0, area_terreno=100.0, area_total=None, descricao="", link="", data_fonte="")


class FonteFalsa:
    """recortes_com_erro: recortes que levantam ErroDeFonte em vez de coletar."""
    def __init__(self, nome, por_recorte, recortes_com_erro=()):
        self.nome, self.rotulo, self.descricao = nome, nome, "falsa"
        self._por_recorte, self._recortes_com_erro = por_recorte, set(recortes_com_erro)

    def recortes(self):
        return list(self._por_recorte) + list(self._recortes_com_erro)

    def coletar(self, recorte, arquivo=None, nome_arquivo="", limite=None):
        if recorte in self._recortes_com_erro:
            raise ErroDeFonte(f"{self.nome} {recorte} fora do ar")
        ims = self._por_recorte.get(recorte, [])
        return Coleta(imoveis=list(ims), recorte=recorte, origem=f"falsa:{recorte}")

    def descrever_modalidade(self, modalidade):
        return None


class ExecutarUmRecorte(unittest.TestCase):
    def test_recorte_unico_fica_ok_e_auditado(self):
        with RepositorioSQLite(":memory:") as repo:
            f = FonteFalsa("banco_x", {"SP": [imovel("banco_x", "1"), imovel("banco_x", "2")]})
            r = executar(f, repo, "SP", origem="teste")
            self.assertEqual((r["total"], r["novos"], r["erros_parciais"]), (2, 2, []))
            hist = repo.historico_execucoes(10)
            self.assertEqual(len(hist), 1)
            self.assertEqual((hist[0]["fonte"], hist[0]["escopo"], hist[0]["origem"], hist[0]["status"]),
                             ("banco_x", "SP", "teste", "ok"))

    def test_recorte_que_falha_vira_erro_e_propaga(self):
        with RepositorioSQLite(":memory:") as repo:
            f = FonteFalsa("banco_x", {}, recortes_com_erro=["SP"])
            with self.assertRaises(ErroDeFonte):
                executar(f, repo, "SP", origem="teste")
            hist = repo.historico_execucoes(10)
            self.assertEqual(hist[0]["status"], "erro")
            self.assertIn("fora do ar", hist[0]["erro"])


class ExecutarTodos(unittest.TestCase):
    def test_agrega_todos_os_recortes(self):
        with RepositorioSQLite(":memory:") as repo:
            f = FonteFalsa("soleon", {
                "site_a": [imovel("soleon", "a1")],
                "site_b": [imovel("soleon", "b1"), imovel("soleon", "b2")],
            })
            r = executar(f, repo, "todos", origem="cli")
            self.assertEqual(r["total"], 3)
            self.assertEqual(repo.historico_execucoes(10)[0]["status"], "ok")

    def test_um_recorte_falhando_nao_aborta_os_outros(self):
        with RepositorioSQLite(":memory:") as repo:
            f = FonteFalsa("soleon", {"site_a": [imovel("soleon", "a1")]}, recortes_com_erro=["site_b"])
            r = executar(f, repo, "todos", origem="cli")
            self.assertEqual(r["total"], 1)                      # site_a passou
            self.assertEqual(len(r["erros_parciais"]), 1)         # site_b registrado como falha parcial
            hist = repo.historico_execucoes(10)[0]
            self.assertEqual(hist["status"], "ok")                 # falha parcial não derruba o status
            self.assertIn("site_b", hist["erro"])

    def test_todos_os_recortes_falhando_vira_erro(self):
        with RepositorioSQLite(":memory:") as repo:
            f = FonteFalsa("soleon", {}, recortes_com_erro=["site_a", "site_b"])
            with self.assertRaises(ErroDeFonte):
                executar(f, repo, "todos", origem="cli")
            self.assertEqual(repo.historico_execucoes(10)[0]["status"], "erro")


class StatusEHistorico(unittest.TestCase):
    def test_status_execucoes_mostra_a_ultima_de_cada_fonte(self):
        with RepositorioSQLite(":memory:") as repo:
            executar(FonteFalsa("caixa", {"SP": [imovel("caixa", "1")]}), repo, "SP", origem="cli")
            executar(FonteFalsa("caixa", {"SP": [imovel("caixa", "2")]}), repo, "SP", origem="manual")
            executar(FonteFalsa("megaleiloes", {"SP": [imovel("megaleiloes", "1")]}), repo, "SP", origem="cli")
            status = repo.status_execucoes()
            self.assertEqual(set(status), {"caixa", "megaleiloes"})
            self.assertEqual(status["caixa"]["origem"], "manual")  # a última, não a primeira

    def test_historico_vem_do_mais_recente_pro_mais_antigo(self):
        with RepositorioSQLite(":memory:") as repo:
            executar(FonteFalsa("caixa", {"SP": [imovel("caixa", "1")]}), repo, "SP", origem="cli")
            executar(FonteFalsa("megaleiloes", {"SP": [imovel("megaleiloes", "1")]}), repo, "SP", origem="cli")
            hist = repo.historico_execucoes(10)
            self.assertEqual([h["fonte"] for h in hist], ["megaleiloes", "caixa"])


if __name__ == "__main__":
    unittest.main()
