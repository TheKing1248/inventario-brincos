"""Ponte com o Fertili 360: confronto com a lista exportada e lançamentos prontos para colar."""

import os
import sqlite3
import tempfile
from datetime import timedelta

from inventario import fertili as F
from inventario import manejo as M
from inventario import rebanho as R
from inventario.armazenamento.banco import Banco
from inventario.interface import textos
from inventario.interface.acoes import Recado
from testes.test_interface import ComPrograma
from testes.test_manejo import CHIPS, HOJE, ComBanco, br

CABECALHO = "Número;EID;Lote;Nascimento;Situação;Sexo"


def arquivo(*linhas, cabecalho=CABECALHO, codigo="utf-8"):
    fd, caminho = tempfile.mkstemp(suffix=".csv")
    with os.fdopen(fd, "wb") as f:
        f.write("\r\n".join((cabecalho, *linhas)).encode(codigo))
    return caminho


class TestLeitura(ComBanco):
    def test_formatos(self):
        esperado = [{"numero": "A1", "chip": CHIPS[0], "sexo": "F", "nascimento": "01/03/2024"}]
        linha = f"A1;{CHIPS[0]};L;01/03/2024;Vivo;Fêmea"
        for caminho in (arquivo(linha), arquivo(linha, codigo="cp1252"), arquivo(linha, codigo="utf-8-sig"),
                        arquivo(linha.replace(";", ","), cabecalho=CABECALHO.replace(";", ",")),
                        arquivo(linha, "A2;;L;;Morto;Macho", ";;;;;")):
            self.assertEqual(F.ler_bovinos(caminho), esperado)

    def test_recusas(self):
        for caminho, recado in ((arquivo("x;y", cabecalho="Nome;Data"), "Número e EID"), (arquivo(), "nenhum animal"),
                                (arquivo("A1;9,01025E+14;;;;"), "arredondados"), (arquivo(cabecalho="PK\x03\x04"), "Excel")):
            with self.assertRaisesRegex(F.ErroFertili, recado):
                F.ler_bovinos(caminho)


class TestConfronto(ComBanco):
    def confrontar(self, *linhas, **opcoes):
        diferencas, guardar = F.confrontar(self.db, F.ler_bovinos(arquivo(*linhas)), **opcoes)
        return [(d["tipo"], d["animal_id"], d["numero"]) for d in diferencas], guardar

    def test_tudo_igual_so_oferece_guardar_o_numero(self):
        a, b = self.animal(CHIPS[0], categoria="Vaca", nascimento="03/2024"), self.animal(CHIPS[1])
        linhas = f"A1;{CHIPS[0]};;15/03/2024;;F", f"A2;...{CHIPS[1][-7:]};;;;"
        self.assertEqual(self.confrontar(*linhas), ([], {a: "A1", b: "A2"}))
        self.assertEqual(F.guardar_numeros(self.db, {a: "A1", b: "A2"}), 2)
        self.assertEqual(self.confrontar(*linhas), ([], {}))
        self.assertEqual(F.guardar_numeros(self.db, {a: "OUTRO"}), 0)
        self.assertEqual(R.animal(self.db, a)["numero_fertili"], "A1")

    def test_diferencas(self):
        a, b = self.animal(CHIPS[0], categoria="Vaca", nascimento="2020"), self.animal(CHIPS[1])
        diferencas, guardar = self.confrontar(f"A1;{CHIPS[0]};;01/01/2021;;M", f"A9;{CHIPS[2]};;;;")
        self.assertEqual(diferencas, [(F.DIFERENTE, a, "A1"), (F.DIFERENTE, a, "A1"), (F.SO_LA, None, "A9"),
                                      (F.SO_AQUI, b, "")])
        self.assertEqual(guardar, {a: "A1"})

    def test_repetido_la_nao_e_ligado_nem_guardado(self):
        self.animal(CHIPS[0])
        b = self.animal("", marca_fogo="77")
        diferencas, guardar = self.confrontar(f"77;{CHIPS[0]};;;;", "77;;;;;")
        self.assertEqual([d[0] for d in diferencas], [F.REPETIDO, F.REPETIDO, F.SO_LA, F.SO_AQUI])
        self.assertEqual((diferencas[-1][1], guardar), (b, {}))

    def test_mesmo_numero_com_outro_chip(self):
        a = self.animal(CHIPS[0], numero_fertili="A1")
        self.assertEqual(self.confrontar(f"a1;{CHIPS[1]};;;;"), ([(F.DIFERENTE, a, "a1")], {}))

    def test_so_a_fazenda_da_lista_conta_como_falta(self):
        outra = R.salvar_fazenda(self.db, "Outra")
        self.animal(CHIPS[0])
        self.assertEqual(self.confrontar(f"X;{CHIPS[2]};;;;", fazenda_id=outra)[0], [(F.SO_LA, None, "X")])


class TestLancamentos(ComBanco):
    def lancar(self, tipo, *animais, dias=0, **dados):
        m = M.iniciar(self.db, tipo, self.fazenda, br(HOJE - timedelta(days=dias)), **dados)
        for a in animais:
            a, valor = a if isinstance(a, tuple) else (a, "")
            M.registrar_animal(self.db, m, R.animal(self.db, a), valor=valor)
        M.finalizar(self.db, m)
        return m

    def linhas(self):
        return [(b["tela"], b["linhas"]) for b in F.pendentes(self.db)]

    def test_iatf_vira_implante_remocao_e_inseminacao(self):
        a = self.animal(CHIPS[0], categoria="Vaca", numero_fertili="A1")
        d0 = self.lancar(M.IATF, a, dias=10)
        iatf = M.manejo(self.db, d0)["iatf_id"]
        self.lancar(M.IATF, a, dias=2, iatf_id=iatf, dia=8)
        self.lancar(M.IATF, a, iatf_id=iatf, dia=10, semen="Touro X", inseminador="João")
        dia = lambda n: br(HOJE - timedelta(days=n))
        self.assertEqual(self.linhas(), [
            (F.IMPLANTE, [("A1", dia(10), "")]), (F.REMOCAO, [("A1", dia(2), "")]),
            (F.INSEMINACAO, [("A1", dia(0), "Touro X", "João", "", "", "")])])

    def test_cada_tipo_tem_as_colunas_da_tela(self):
        a = self.animal(CHIPS[0], categoria="Vaca", numero_fertili="A1")
        self.lancar(M.REMEDIO, a, produto="Cydectin", dose="5 ml", motivo="verme")
        self.lancar(M.CURA, a, motivo="Umbigo", produto="Spray")
        self.lancar(M.PESAGEM, (a, "402,50 kg"))
        self.lancar(M.DIAGNOSTICO, (a, "p"))
        self.lancar(M.OUTRO, a, nome="Castração")
        self.lancar(M.OUTRO, a, nome="Marcação")
        hoje = br(HOJE)
        blocos = self.linhas()
        self.assertEqual(blocos, [
            (F.SANITARIO, [("A1", hoje, "Cydectin", "5 ml · verme")]), (F.SANITARIO, [("A1", hoje, "Umbigo", "Spray")]),
            (F.PESAGENS, [("A1", hoje, "402,5", "")]), (F.GESTACAO, [("A1", hoje, "Prenha", "", "")]),
            (F.CASTRACAO, [("A1", hoje, "")]), (None, [])])
        for tela, linhas in blocos[:-1]:
            self.assertEqual({len(l) for l in linhas}, {len(F.COLUNAS_DA_TELA[tela])})
        self.assertEqual(F.para_colar([("A\t1", "x\ny"), ("B", 2)]), "A 1\tx y\nB\t2")

    def test_sem_numero_ou_repetido_fica_pendente(self):
        a = self.animal(CHIPS[0], numero_fertili="A1")
        b, c, d = self.animal(CHIPS[1]), self.animal(CHIPS[2], numero_fertili="R"), self.animal("", numero_fertili="r", marca_fogo="5")
        m = self.lancar(M.VACINA, a, b, c, d, produto="Raiva")
        [bloco] = F.pendentes(self.db)
        self.assertEqual((len(bloco["linhas"]), bloco["sem_numero"], bloco["repetidos"]), (1, 1, 2))
        F.marcar_lancados(self.db, bloco["itens"])
        [resto] = F.pendentes(self.db)
        self.assertEqual((resto["linhas"], resto["itens"], F.lancados(self.db)[0]["itens"]), ([], [], bloco["itens"]))
        F.marcar_lancados(self.db, bloco["itens"], False)
        self.assertEqual((len(F.pendentes(self.db)[0]["itens"]), F.lancados(self.db)), (1, []))
        M.reabrir(self.db, m)
        self.assertEqual(F.pendentes(self.db), [])          # em andamento, ainda não

    def test_banco_sem_as_colunas_e_atualizado(self):
        self.db.fechar()
        con = sqlite3.connect(self.db.caminho)
        for coluna in ("valor", "fertili_em"):
            con.execute(f"ALTER TABLE manejo_animais DROP COLUMN {coluna}")
        con.commit()
        con.close()
        self.db = Banco(self.db.caminho)
        self.addCleanup(self.db.fechar)
        self.lancar(M.PESAGEM, (self.animal(CHIPS[0]), "300"))
        self.integro()


class TestValores(ComBanco):
    def test_peso_e_resultado(self):
        for texto, valor in (("402", "402"), ("402.50", "402,5"), (" 30,25 KG", "30,25"), ("400,00", "400")):
            self.assertEqual(M.ler_valor(M.PESAGEM, texto), valor)
        for tipo, texto in ((M.PESAGEM, ""), (M.PESAGEM, "9"), (M.PESAGEM, "4000"), (M.PESAGEM, CHIPS[0]),
                            (M.DIAGNOSTICO, "talvez"), (M.DIAGNOSTICO, None)):
            with self.assertRaises(M.ErroManejo):
                M.ler_valor(tipo, texto)


class TestNaTela(ComPrograma):
    def setUp(self):
        super().setUp()
        self.fazenda = R.salvar_fazenda(self.db, "Modelo")
        self.pedir("app.abrir", pagina="manejo")

    def test_pesagem_so_grava_com_o_peso(self):
        self.pedir("pagina.iniciar", tipo=M.PESAGEM, fazenda_id=self.fazenda, data=br(HOJE))
        self.assertEqual(self.bastao(CHIPS[0]), "Qual o peso?")
        self.assertEqual((self.pagina()["pede"]["tipo"], self.pagina()["animais"]), ("pesagem", 0))
        self.assertIsNone(R.animal_do_brinco(self.db, CHIPS[0]))        # nem o perfil, enquanto não vem o peso
        for nome, dados in (("responder", {"valor": "4"}), ("finalizar", {})):
            with self.assertRaises(Recado):
                self.pedir(f"pagina.{nome}", **dados)
        self.pedir("pagina.responder", valor="402")
        self.assertEqual((self.app.painel["cor"], self.app.painel["frase"]), (textos.OK, "402 kg"))
        self.assertEqual((self.pagina()["pede"], self.pagina()["ultimos"][0]["texto"]), (None, "402 kg"))
        self.bastao(CHIPS[0])
        self.assertEqual((self.app.painel["cor"], self.pagina()["pede"]), (textos.REPETIDO, None))
        self.bastao(CHIPS[1])
        self.bastao(CHIPS[2])
        self.assertIn("anterior", self.app.painel["detalhe"])
        self.pedir("pagina.apagar")                                     # Cmd+Z tira só o que espera
        self.assertEqual((self.pagina()["pede"], self.pagina()["animais"]), (None, 1))

    def test_diagnostico_recusa_macho(self):
        R.identificar_animal(self.db, self.fazenda, chip=CHIPS[0], categoria="Touro")
        self.pedir("pagina.iniciar", tipo=M.DIAGNOSTICO, fazenda_id=self.fazenda, data=br(HOJE))
        self.assertEqual(self.bastao(CHIPS[0]), "Não gravado")
        self.bastao(CHIPS[1])
        self.pedir("pagina.responder", valor="Vazia")
        self.assertEqual(R.animal_do_brinco(self.db, CHIPS[1])["sexo"], "F")

    def test_comparar_guardar_e_lancar(self):
        self.pedir("pagina.iniciar", tipo=M.VACINA, fazenda_id=self.fazenda, data=br(HOJE), produto="Raiva")
        self.bastao(CHIPS[0])
        self.pedir("pagina.finalizar")
        self.pedir("app.abrir", pagina="animais")
        with self.assertRaises(Recado):
            self.pedir("pagina.comparar_com_fertili", caminho=arquivo("a", cabecalho="b"))
        self.pedir("pagina.comparar_com_fertili", caminho=arquivo(f"A1;{CHIPS[0]};;;;", f"A2;{CHIPS[1]};;;;"))
        d = self.janela()["dados"]
        self.assertEqual((d["lista"], d["a_guardar"], len(d["tabela"]["linhas"])), (F.SO_LA, 1, 1))
        self.na_janela("guardar")
        self.assertEqual(self.janela()["dados"]["a_guardar"], 0)
        self.na_janela("fechar")
        self.pedir("app.abrir", pagina="manejo")
        self.pedir("pagina.lancar_no_fertili")
        [(m, texto)] = self.janela()["dados"]["colar"].items()
        self.assertEqual(texto, f"A1\t{br(HOJE)}\tRaiva\t")
        self.na_janela("planilha", manejo_id=int(m), caminho=arquivo())
        self.na_janela("marcar", manejo_id=int(m))
        self.assertEqual([l[2] for l in self.janela()["dados"]["listas"]], [0, 1])
        self.na_janela("ver", lista="lancados")
        self.na_janela("marcar", manejo_id=int(m), lancado=False)
        self.assertEqual([l[2] for l in self.janela()["dados"]["listas"]], [1, 0])
