import json
import os
import tempfile
import unittest

import testes  # noqa: F401  (pasta de dados temporária)
from inventario import contagem as C
from inventario import rebanho as R
from inventario.armazenamento import celular
from inventario.armazenamento.banco import Banco
from inventario.armazenamento.planilhas import importar_cadastro
from inventario.bastao.protocolo import calcular_codigo
from testes.test_interface import ComPrograma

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



def chip_e_linha(tag):
    texto = f"UFDXB    {tag[:3]} {tag[3:]}*"
    return {"chip": tag, "linha_do_bastao": texto + calcular_codigo(texto)}


def item(resultado, tag="", hora="08:00:00", **extra):
    return {**(chip_e_linha(tag) if tag else {}), "resultado": resultado, "lido_em": f"2026-12-20 {hora}", **extra}


class TestRebanhoNoCelular(ComPrograma):
    """Ida e volta: o rebanho vai para o celular e a contagem volta."""
    A, B, C_, SOLTO = (f"9010250000000{n:02d}" for n in (1, 2, 3, 77))

    def setUp(self):
        super().setUp()
        self.pasta = tempfile.mkdtemp()
        self.boa_vista = R.salvar_fazenda(self.db, "Boa Vista")
        self.santa_rita = R.salvar_fazenda(self.db, "Santa Rita")
        for chip, visual, fazenda, marca in ((self.A, "V-AMARELO-0123", self.boa_vista, ""), (self.B, None, self.boa_vista, ""),
                                             (self.C_, None, self.santa_rita, ""), (None, None, self.boa_vista, "J7")):
            R.identificar_animal(self.db, fazenda, chip=chip, visual=visual, marca_fogo=marca, lote="L1", categoria="Vaca")

    def arquivo(self, *contagens, leituras=(), **outros):
        caminho = os.path.join(self.pasta, "volta.json")
        with open(caminho, "w", encoding="utf-8") as f:
            json.dump({"formato": celular.FORMATO_VOLTA, "versao": 1, "leituras": list(leituras),
                       "contagens": list(contagens), **outros}, f)
        return caminho

    def contagem(self, *itens, **outros):
        return {"nome": "Balanço 2026", "fazenda": "boa vista", "lote": "L1", "responsavel": "Zé", "observacao": "chuva",
                "inicio": "2026-12-20 07:50:00", "fim": "2026-12-20 09:00:00", "itens": list(itens), **outros}

    def trazer(self, *contagens, **outros):
        return self.pedir("app.trazer_do_celular", caminho=self.arquivo(*contagens, **outros))

    def test_levar_o_rebanho(self):
        caminho = os.path.join(self.pasta, "ida.json")
        self.pedir("app.levar_para_o_celular", caminho=caminho)
        self.assertIn("4 animais", self.tela()["aviso"]["texto"])
        with open(caminho, encoding="utf-8") as f:
            d = json.load(f)
        self.assertEqual([f["nome"] for f in d["fazendas"]], ["Boa Vista", "Santa Rita"])
        a = next(a for a in d["animais"] if a["chip"] == self.A)
        self.assertEqual((a["visual"], a["fazenda_id"], a["lote"], a["situacao"]), ("V-AMARELO-0123", self.boa_vista, "L1", "rebanho"))

    def test_trazer_uma_contagem(self):
        r = self.trazer(self.contagem(
            item(C.CONTADO, self.A), item(C.OUTRA_FAZENDA, self.C_, "08:01:00", detalhe="consta em Santa Rita"),
            item(C.SEM_ANIMAL, self.SOLTO, "08:02:00"), item(C.CONTADO, marca_fogo="j7", hora="08:03:00"),
            item(C.FALTANDO, self.B, "09:00:00")))
        self.assertEqual(r, {"brincos": 0, "contagens": 1, "ignoradas": 0})
        c, = C.listar(self.db)
        self.assertEqual((c["fazenda"], c["responsavel"], c["observacao"], c["fim"]), ("Boa Vista", "Zé", "chuva", "2026-12-20 09:00:00"))
        self.assertEqual(C.resumo(self.db, c["id"]), {"esperados": 3, "contados": 2, "faltando": 1, "de_fora": 1, "sem_animal": 1})
        self.assertEqual([a["chip"] for a in C.faltando(self.db, c["id"])], [self.B])
        evento = next(e for e in R.linha_do_tempo(self.db, 3) if e["tipo"] == R.CONTAGEM)
        self.assertEqual((evento["data"], evento["descricao"]),
                         ("2026-12-20 08:01:00", "Visto em “Balanço 2026” · Boa Vista, lote L1 (consta em Santa Rita)"))
        self.assertTrue(self.db.verificar_integridade()["ok"])

    def test_trazer_de_novo_nao_duplica(self):
        c = self.contagem(item(C.CONTADO, self.A))
        self.trazer(c)
        self.assertEqual(self.trazer(c)["contagens"], 0)
        self.assertEqual(len(C.listar(self.db)), 1)
        self.assertEqual(sum(e["tipo"] == R.CONTAGEM for e in R.linha_do_tempo(self.db, 1)), 1)

    def test_nao_mexe_na_contagem_aberta_nem_na_fazenda_do_animal(self):
        aberta = C.iniciar(self.db, self.santa_rita)
        self.trazer(self.contagem(item(C.OUTRA_FAZENDA, self.C_)))
        self.assertEqual(C.aberta(self.db)["id"], aberta)
        self.assertEqual(R.animal(self.db, 3)["fazenda"], "Santa Rita")

    def test_fazenda_desconhecida_recusa_tudo(self):
        with self.assertRaisesRegex(ValueError, "Outra.*não está cadastrada"):
            self.trazer(self.contagem(item(C.CONTADO, self.A)), self.contagem(fazenda="Outra"),
                        leituras=[{**chip_e_linha(self.SOLTO), "lido_em": "2026-12-20 08:00:00", "alterado_em": "2026-12-20 08:00:00"}])
        self.assertEqual(C.listar(self.db), [])
        self.assertIsNone(self.db.brinco(self.SOLTO))

    def test_itens_ruins_sao_ignorados(self):
        ruim = {**item(C.CONTADO, self.B), "linha_do_bastao": "UFDXB    901 025000000002*0000"}
        r = self.trazer(self.contagem(item(C.CONTADO, self.A), item(C.CONTADO, self.A), ruim, item("inventado", self.B),
                                      item(C.CONTADO, marca_fogo="NAO EXISTE")))
        self.assertEqual(r["ignoradas"], 4)
        self.assertEqual(C.resumo(self.db, 1)["contados"], 1)
        self.assertEqual(self.tela()["aviso"]["cor"], "repetido")

    def test_animal_de_outro_computador_vira_chip_sem_animal(self):
        self.trazer(self.contagem(item(C.CONTADO, self.SOLTO, animal=1)))
        i, = C.itens(self.db, 1)
        self.assertEqual((i["animal_id"], i["resultado"]), (None, C.SEM_ANIMAL))

    def test_arquivos_errados(self):
        ida = os.path.join(self.pasta, "ida.json")
        celular.exportar_rebanho(self.db, ida)
        cortado = os.path.join(self.pasta, "cortado.json")
        with open(cortado, "w", encoding="utf-8") as f:
            f.write('{"formato": "cel')
        for caminho, frase in ((ida, "vai para o celular"), (cortado, "incompleto"), (self.arquivo(versao=2), "mais novo")):
            with self.subTest(frase), self.assertRaisesRegex(ValueError, frase):
                self.pedir("app.trazer_do_celular", caminho=caminho)


if __name__ == "__main__":
    unittest.main()
