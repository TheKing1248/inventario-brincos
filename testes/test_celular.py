import os
import tempfile
import unittest

import testes  # noqa: F401  (pasta de dados temporária)
from inventario.armazenamento.banco import Banco
from inventario.armazenamento.planilhas import importar_cadastro
from inventario.bastao.protocolo import calcular_codigo

CABECALHO = "chip;numero_visual;descricao;lote;local;observacao;lido_em;alterado_em;tipo_chip;codigo;linha_do_bastao"


def linha(tag, visual="", descricao="", lote="Curral", local="", obs="", lido="2026-12-22 08:00:00", alterado=None,
          bruto=None):
    if bruto is None:
        texto = f"UFDXB    {tag[:3]} {tag[3:]}*"
        bruto = texto + calcular_codigo(texto)
    return ";".join((tag, visual, descricao, lote, local, obs, lido, alterado or lido, "FDXB",
                     bruto.partition("*")[2], bruto))


class TestCelular(unittest.TestCase):
    A, B = "901025000111111", "901025000222222"

    def setUp(self):
        self.pasta = tempfile.mkdtemp()
        self.db = Banco(os.path.join(self.pasta, "c.db"))

    def importar(self, *linhas):
        caminho = os.path.join(self.pasta, "bastao.csv")
        with open(caminho, "w", encoding="utf-8-sig", newline="") as f:
            f.write("\r\n".join((CABECALHO, *linhas)) + "\r\n")
        return importar_cadastro(self.db, caminho)

    def leituras(self):
        return self.db.con.execute("SELECT * FROM leituras ORDER BY id").fetchall()

    def test_cadastro_e_leituras(self):
        self.assertEqual(self.importar(linha(self.A, "12", "Mimosa", local="Pasto 2", obs="prenhe"),
                                       linha(self.B, lido="2026-12-22 08:05:00")), (2, 0))
        b = self.db.brinco(self.A)
        self.assertEqual((b["numero_visual"], b["descricao"], b["lote"], b["local"], b["observacao"], b["status"]),
                         ("12", "Mimosa", "Curral", "Pasto 2", "prenhe", "ativo"))
        sessao, = self.db.listar_sessoes()
        self.assertEqual((sessao["nome"], sessao["inicio"], sessao["fim"], sessao["animais"]),
                         ("Celular: Curral", "2026-12-22 08:00:00", "2026-12-22 08:05:00", 2))
        l = self.leituras()[0]
        self.assertEqual((l["lido_em"], l["tipo_chip"], l["resultado"]), ("2026-12-22 08:00:00", "FDXB", "adicionado"))
        self.assertTrue(l["bruto"].startswith("UFDXB    901 025000111111*"))
        self.assertTrue(self.db.verificar_integridade()["ok"])

    def test_importar_de_novo_nao_duplica(self):
        self.importar(linha(self.A))
        self.importar(linha(self.A), linha(self.B, lido="2026-12-22 09:00:00"))
        self.assertEqual([l["tag"] for l in self.leituras()], [self.A, self.B])
        self.assertEqual(len(self.db.listar_sessoes()), 2)

    def test_vazio_no_celular_nao_apaga(self):
        self.db.salvar_brinco(self.A, descricao="Mimosa", local="Sede")
        self.importar(linha(self.A, lido="2099-01-01 08:00:00"))
        self.assertEqual((self.db.brinco(self.A)["descricao"], self.db.brinco(self.A)["local"]), ("Mimosa", "Sede"))

    def test_vale_o_mais_recente(self):
        self.db.salvar_brinco(self.A, descricao="do computador")
        self.importar(linha(self.A, "7", "antiga do celular", lido="2020-01-01 08:00:00"))
        b = self.db.brinco(self.A)
        self.assertEqual((b["descricao"], b["numero_visual"]), ("do computador", "7"))   # só completou o vazio
        self.importar(linha(self.A, "7", "nova do celular", lido="2020-01-01 08:00:00", alterado="2099-01-01 08:00:00"))
        self.assertEqual(self.db.brinco(self.A)["descricao"], "nova do celular")
        self.assertEqual(len(self.leituras()), 1)

    def test_em_dois_lotes_vale_a_ultima_leitura(self):
        self.importar(linha(self.A, lote="Embarque", lido="2026-12-22 10:00:00"), linha(self.A, lote="Curral"))
        self.assertEqual(self.db.brinco(self.A)["lote"], "Embarque")
        self.assertEqual([(l["lido_em"][11:13], l["resultado"]) for l in self.leituras()],
                         [("08", "adicionado"), ("10", "ja_no_estoque")])

    def test_situacao_nao_muda(self):
        self.db.salvar_brinco(self.A, status="vendido")
        self.importar(linha(self.A, lido="2099-01-01 08:00:00"))
        self.assertEqual(self.db.brinco(self.A)["status"], "vendido")
        self.assertEqual(self.leituras()[0]["resultado"], "inativo")

    def test_sessao_aberta_continua_aberta(self):
        aberta = self.db.nova_sessao("Entrada", modo="entrada")
        self.importar(linha(self.A))
        self.assertEqual(self.db.sessao_aberta()["id"], aberta)

    def test_linhas_ruins_sao_ignoradas(self):
        self.assertEqual(self.importar(
            linha(self.A, bruto="UFDXB    901 025000111111*0000"),        # código não confere
            linha(self.A, bruto="901 025000222222"),                      # número diferente do da linha
            linha(self.A, lido="22/12/2026"),
            linha("123", bruto=""),
            linha(self.B, bruto="")), (1, 4))                              # digitado: não há o que conferir
        self.assertIsNone(self.db.brinco(self.A))

    def test_apostrofo_contra_formula_sai(self):
        self.importar(linha(self.A, obs="'-5 kg"))
        self.assertEqual(self.db.brinco(self.A)["observacao"], "-5 kg")


if __name__ == "__main__":
    unittest.main()
