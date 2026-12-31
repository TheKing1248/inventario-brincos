"""Perfil do animal e manejos: regras, pacote de dados e telas."""

import csv
import io
import os
import sqlite3
import tempfile
import unittest
import zipfile
from datetime import date, timedelta

import testes  # noqa: F401
from inventario import exportacao, idade
from inventario import manejo as M
from inventario import rebanho as R
from inventario.armazenamento import integridade
from inventario.armazenamento.banco import Banco
from inventario.interface import textos
from testes.test_interface import ComPrograma

CHIPS = [f"90102500000010{n}" for n in range(5)]
HOJE = date.today()
br = lambda d: f"{d:%d/%m/%Y}"


class TestIdade(unittest.TestCase):
    def test_nascimento_e_idade(self):
        hoje = date(2026, 12, 22)
        for digitado, gravado in (("15/3/2025", "15/03/2025"), ("3/2025", "03/2025"), ("2025", "2025"), ("", ""),
                                  ("8 meses", "04/2026"), ("2 anos", "12/2024"), ("1 ano e 6 meses", "06/2025"),
                                  ("12 meses", "12/2025"), ("20 dias", "02/12/2026")):
            self.assertEqual(idade.normalizar(digitado, hoje), gravado, digitado)
        for errado in ("31/02/2025", "ontem", "8", "01/2027", "1925"):
            with self.assertRaises(ValueError, msg=errado):
                idade.normalizar(errado, hoje)
        for nascimento, texto in (("04/2026", "8 meses"), ("22/12/2025", "1 ano"), ("23/12/2025", "11 meses"),
                                  ("06/2025", "1 ano e 6 meses"), ("2024", "cerca de 2 anos"), ("", ""), ("texto antigo", "")):
            self.assertEqual(idade.por_extenso(nascimento, hoje), texto, nascimento)


class ComBanco(unittest.TestCase):
    def setUp(self):
        self.pasta = tempfile.mkdtemp()
        self.db = Banco(os.path.join(self.pasta, "inventario.db"))
        self.addCleanup(self.db.fechar)
        self.fazenda = R.salvar_fazenda(self.db, "Boa Vista")

    def animal(self, chip, **dados):
        return R.identificar_animal(self.db, self.fazenda, chip=chip, **dados)["animal_id"]

    def integro(self):
        self.assertEqual(integridade.verificar_consistencia(self.db.con), [])


class TestDadosDoFertili(ComBanco):
    def test_numero_no_fertili_e_procurado_e_separado_da_marca(self):
        a = self.animal(CHIPS[0], marca_fogo="77")
        R.corrigir_animal(self.db, a, numero_fertili="ABC 12")
        self.assertEqual([x["id"] for x in R.buscar_animais(self.db, "abc 12")], [a])
        self.assertEqual((R.animal(self.db, a)["marca_fogo"], R.animal(self.db, a)["numero_fertili"]), ("77", "ABC 12"))
        cabecalho, linhas = exportacao.tabelas(self.db)["animais.csv"]
        self.assertEqual(linhas[0][cabecalho.index("número no Fertili")], "ABC 12")

    def test_semen_e_inseminador_so_na_inseminacao(self):
        d0 = HOJE - timedelta(days=10)
        dados = {"semen": "Touro X", "inseminador": "João"}
        m = M.iniciar(self.db, M.IATF, self.fazenda, br(d0), **dados)
        M.registrar_chip(self.db, m, CHIPS[0])
        M.finalizar(self.db, m)
        iatf = M.manejo(self.db, m)["iatf_id"]
        for dia, esperado in ((8, ("", "")), (10, ("Touro X", "João"))):
            m = M.iniciar(self.db, M.IATF, self.fazenda, br(d0 + timedelta(days=dia)), iatf_id=iatf, dia=dia, **dados)
            self.assertEqual(tuple(M.manejo(self.db, m)[c] for c in dados), esperado)
            M.registrar_chip(self.db, m, CHIPS[0])
            M.finalizar(self.db, m)
        self.assertIn("sêmen Touro X · inseminador João", M.descrever(M.do_animal(self.db, R.animal_do_brinco(self.db, CHIPS[0])["id"])[0]))
        cabecalho, linhas = exportacao.tabelas(self.db)["manejos.csv"]
        self.assertEqual([l[cabecalho.index("sêmen")] for l in linhas], ["", "", "Touro X"])
        self.assertEqual(M.valores_usados(self.db, "inseminador"), ["João"])
        self.integro()

    def test_banco_sem_as_colunas_novas_e_atualizado(self):
        self.db.fechar()
        con = sqlite3.connect(self.db.caminho)
        for tabela, coluna in (("animais", "numero_fertili"), ("manejos", "semen"), ("manejos", "inseminador")):
            con.execute(f"ALTER TABLE {tabela} DROP COLUMN {coluna}")
        con.commit()
        con.close()
        self.db = Banco(self.db.caminho)
        self.addCleanup(self.db.fechar)
        R.corrigir_animal(self.db, self.animal(CHIPS[0]), numero_fertili="9")
        self.integro()


class TestPerfil(ComBanco):
    def test_categoria_diz_o_sexo(self):
        a = R.animal(self.db, self.animal(CHIPS[0], categoria="tourinho"))
        self.assertEqual((a["categoria"], a["sexo"]), ("Tourinho", "M"))
        a = R.animal(self.db, self.animal(CHIPS[1], categoria="Bezerro", sexo="f"))
        self.assertEqual((a["categoria"], a["sexo"]), ("Bezerra", "F"))
        with self.assertRaisesRegex(R.ErroRebanho, "Vaca é fêmea"):
            self.animal(CHIPS[2], categoria="Vaca", sexo="M")
        with self.assertRaises(R.ErroRebanho):
            R.corrigir_animal(self.db, 1, categoria="Vaca")
        self.assertIn("nascimento", R.corrigir_animal(self.db, 1, nascimento="8 meses"))

    def test_ficha_antiga_com_texto_livre_continua_editavel(self):
        aid = self.animal(CHIPS[0])
        self.db.con.execute("UPDATE animais SET nascimento='safra passada'")
        self.assertEqual(R.corrigir_animal(self.db, aid, nascimento="safra passada", raca="Nelore"), ["raca"])

    def test_marca_de_fogo_aponta_para_um_animal_so(self):
        aid = self.animal(CHIPS[0], marca_fogo="J7")
        with self.assertRaisesRegex(R.ErroRebanho, f"animal nº {aid}"):
            self.animal(CHIPS[1], marca_fogo="j7")
        outro = self.animal(CHIPS[1])
        with self.assertRaises(R.ErroRebanho):
            R.corrigir_animal(self.db, outro, marca_fogo="J7")
        self.assertEqual(R.corrigir_animal(self.db, aid, marca_fogo="j7"), ["marca_fogo"], "o próprio animal pode")

    def test_completar_e_desfazer(self):
        aid = self.animal(CHIPS[0])
        feito = R.completar_identificacao(self.db, aid, "V-AZUL-15", "88")
        a = R.animal(self.db, aid)
        self.assertEqual((a["visual"], a["marca_fogo"], self.db.brinco("V-AZUL-15")["status"]), ("V-AZUL-15", "88", "aplicado"))
        self.integro()
        R.desfazer_complemento(self.db, feito)
        a = R.animal(self.db, aid)
        self.assertEqual((a["visual"], a["marca_fogo"], self.db.brinco("V-AZUL-15")), (None, "", None))
        self.integro()


class TestManejo(ComBanco):
    def test_iatf_do_d0_ao_d10(self):
        d0 = HOJE - timedelta(days=10)
        a, b = self.animal(CHIPS[0], categoria="Vaca"), self.animal(CHIPS[1], categoria="Novilha")
        m = M.iniciar(self.db, "iatf", self.fazenda, data=br(d0), dias="D0, D8 e D10")
        self.assertEqual(M.registrar_chip(self.db, m, CHIPS[0])[0], M.FEITO)
        self.assertEqual(M.registrar_chip(self.db, m, CHIPS[1])[0], M.FEITO)
        self.assertEqual(M.registrar_chip(self.db, m, CHIPS[1]), (M.JA_FEITO, None))
        self.assertEqual(M.finalizar(self.db, m), 2)
        p = M.protocolos(self.db)[0]
        self.assertEqual([(e["dia"], e["prevista"]) for e in M.etapas(self.db, p["id"])],
                         [(0, d0.isoformat()), (8, (d0 + timedelta(8)).isoformat()), (10, HOJE.isoformat())])

        m = M.iniciar(self.db, "iatf", self.fazenda, data=br(d0 + timedelta(8)), iatf_id=p["id"], dia=8)
        self.assertEqual([x["id"] for x in M.faltando(self.db, m)], [a, b])
        M.registrar_chip(self.db, m, CHIPS[0])
        self.assertEqual(M.registrar_chip(self.db, m, CHIPS[2])[0], M.FORA_DO_D0)
        self.assertEqual([x["id"] for x in M.faltando(self.db, m)], [b])
        M.finalizar(self.db, m)
        m = M.iniciar(self.db, "iatf", self.fazenda, iatf_id=p["id"], dia=8)       # os que faltaram, noutro dia
        self.assertEqual(M.registrar_chip(self.db, m, CHIPS[0])[0], M.JA_FEITO, "a etapa vale somando os manejos")
        M.registrar_chip(self.db, m, CHIPS[1])
        M.finalizar(self.db, m)
        m = M.iniciar(self.db, "iatf", self.fazenda, iatf_id=p["id"], dia=10)
        M.registrar_chip(self.db, m, CHIPS[0])
        self.assertEqual(M.iatf_do_animal(self.db, a)[0]["etapas"],
                         [(0, d0.isoformat()), (8, (d0 + timedelta(8)).isoformat()), (10, HOJE.isoformat())])
        M.finalizar(self.db, m)
        self.assertEqual(len(M.protocolos(self.db)), 1, "ainda falta um no D10")
        M.reabrir(self.db, m)
        M.registrar_chip(self.db, m, CHIPS[1])
        M.finalizar(self.db, m)
        self.assertEqual(M.protocolos(self.db), [], "completa: sai da lista das que estão em andamento")
        self.integro()

    def test_iatf_recusa_macho_e_etapa_antes_do_d0(self):
        self.animal(CHIPS[0], categoria="Touro")
        m = M.iniciar(self.db, "iatf", self.fazenda)
        with self.assertRaisesRegex(M.ErroManejo, "macho"):
            M.registrar_chip(self.db, m, CHIPS[0])
        self.assertEqual(M.registrar_chip(self.db, m, CHIPS[1])[0], M.PERFIL_NOVO)
        self.assertEqual(R.animal_do_brinco(self.db, CHIPS[1])["sexo"], "F")
        M.finalizar(self.db, m)
        with self.assertRaisesRegex(M.ErroManejo, "depois do D0"):
            M.iniciar(self.db, "iatf", self.fazenda, iatf_id=1, dia=8)
        for dias in ("", "8, 10", "0"):
            with self.assertRaises(M.ErroManejo):
                M.iniciar(self.db, "iatf", self.fazenda, dias=dias)

    def test_o_que_e_obrigatorio_e_a_data(self):
        for tipo in ("remedio", "vacina", "cura", "outro"):
            with self.assertRaisesRegex(M.ErroManejo, "Informe"):
                M.iniciar(self.db, tipo, self.fazenda)
        for data in (br(HOJE + timedelta(1)), "31/02/2026", "ontem"):
            with self.assertRaises(M.ErroManejo):
                M.iniciar(self.db, "vacina", self.fazenda, produto="Aftosa", data=data)
        M.iniciar(self.db, "vacina", self.fazenda, produto="Aftosa")
        with self.assertRaisesRegex(M.ErroManejo, "em andamento"):
            M.iniciar(self.db, "vacina", self.fazenda, produto="Raiva")

    def test_lancado_depois_vale_o_dia_em_que_foi_feito(self):
        aid = self.animal(CHIPS[0])
        dia = HOJE - timedelta(days=3)
        m = M.iniciar(self.db, "cura", self.fazenda, motivo="bicheira", produto="Spray", data=br(dia))
        M.registrar_chip(self.db, m, CHIPS[0])
        e = next(e for e in R.linha_do_tempo(self.db, aid) if e["tipo"] == R.MANEJO)
        self.assertEqual((e["data"][:10], R.descrever_evento(e)), (dia.isoformat(), "Cura bicheira · Spray"))
        self.integro()

    def test_chip_sem_perfil_cria_e_desfaz(self):
        self.db.salvar_brinco(CHIPS[0], status="ativo")
        m = M.iniciar(self.db, "remedio", self.fazenda, produto="Ivermectina", dose="5 mL", categoria="bezerro")
        _r, do_estoque = M.registrar_chip(self.db, m, CHIPS[0])
        _r, novo = M.registrar_chip(self.db, m, CHIPS[1])
        a = R.animal_do_brinco(self.db, CHIPS[0])
        self.assertEqual((a["categoria"], a["sexo"], a["fazenda"]), ("Bezerro", "M", "Boa Vista"))
        self.integro()
        self.assertTrue(M.desfazer(self.db, do_estoque))
        self.assertEqual(self.db.brinco(CHIPS[0])["status"], "ativo", "voltou ao estoque")
        R.corrigir_animal(self.db, R.animal_do_brinco(self.db, CHIPS[1])["id"], raca="Nelore")
        self.assertFalse(M.desfazer(self.db, novo), "o perfil já foi usado: fica")
        self.assertEqual(R.contar(self.db), (1, 1))
        self.assertEqual(M.finalizar(self.db, m), 0)
        self.assertEqual(M.listar(self.db), [], "manejo sem animal não fica gravado")
        self.integro()

    def test_brinco_que_nao_pode_ser_usado_nao_deixa_rastro(self):
        self.db.salvar_brinco(CHIPS[0], status="vendido")
        m = M.iniciar(self.db, "vacina", self.fazenda, produto="Raiva")
        with self.assertRaises(M.ErroManejo):
            M.registrar_chip(self.db, m, CHIPS[0])
        self.assertEqual((R.contar(self.db), M.manejo(self.db, m)["animais"]), ((0, 0), 0))


class TestBancoAnterior(unittest.TestCase):
    def test_banco_sem_manejo_e_atualizado_com_copia_e_o_backup_dele_restaura(self):
        pasta = tempfile.mkdtemp()
        antigo, atual = os.path.join(pasta, "antigo.db"), os.path.join(pasta, "atual.db")
        db = Banco(antigo)
        fazenda = R.salvar_fazenda(db, "Boa Vista")
        R.identificar_animal(db, fazenda, chip=CHIPS[0])
        for t in ("manejo_animais", "manejos", "iatf"):
            db.con.execute(f"DROP TABLE {t}")
        db.con.commit()
        db.fechar()
        novo = Banco(atual)
        self.addCleanup(novo.fechar)
        self.assertEqual(novo.restaurar(antigo)["ok"], True)
        self.assertEqual((R.contar(novo), M.listar(novo)), ((1, 1), []))

        Banco(antigo).fechar()
        con = sqlite3.connect(antigo + ".antes-do-manejo")
        self.addCleanup(con.close)
        self.assertEqual(con.execute("SELECT COUNT(*) FROM animais").fetchone()[0], 1)
        self.assertIsNone(con.execute("SELECT 1 FROM sqlite_master WHERE name='manejos'").fetchone())


class TestPacote(ComBanco):
    def test_pacote_com_perfis_e_manejos_conferido(self):
        self.animal(CHIPS[0], visual="V-AMARELO-R08", marca_fogo="47", categoria="Vaca", nascimento="2 anos")
        d0 = HOJE - timedelta(days=8)
        m = M.iniciar(self.db, "iatf", self.fazenda, data=br(d0), nome="Lote 1")
        M.registrar_chip(self.db, m, CHIPS[0])
        M.finalizar(self.db, m)
        m = M.iniciar(self.db, "iatf", self.fazenda, iatf_id=1, dia=8)
        M.registrar_chip(self.db, m, CHIPS[0])
        M.finalizar(self.db, m)
        m = M.iniciar(self.db, "remedio", self.fazenda, produto="=1+1", dose="5 mL")
        M.registrar_chip(self.db, m, CHIPS[0])
        caminho = os.path.join(self.pasta, "rebanho.zip")
        self.assertEqual(exportacao.exportar(self.db, caminho), (1, 3))
        self.assertEqual(exportacao.conferir(caminho), ["animais.csv", "manejos.csv", "iatf.csv"])
        with zipfile.ZipFile(caminho) as z:
            ler = lambda n: list(csv.DictReader(io.StringIO(z.read(n).decode("utf-8-sig")), delimiter=";"))
            perfil, manejos, iatf = ler("animais.csv")[0], ler("manejos.csv"), ler("iatf.csv")
            conteudo = {n: z.read(n) for n in z.namelist()}
        self.assertEqual((perfil["chip"], perfil["brinco"], perfil["cor do brinco"], perfil["marca de fogo"], perfil["idade"]),
                         (CHIPS[0], "R08", "Amarelo", "47", "2 anos"))
        self.assertEqual([(x["manejo"], x["etapa"]) for x in manejos], [("IATF", "D0"), ("IATF", "D8"), ("Remédio", "")])
        self.assertEqual(manejos[2]["produto"], "'=1+1", "não vira fórmula no Excel")
        self.assertEqual((iatf[0]["protocolo"], iatf[0]["D0"], iatf[0]["D8"], iatf[0]["D10"]), ("Lote 1", br(d0), br(HOJE), ""))
        conteudo["manejos.csv"] = conteudo["manejos.csv"].replace(b"5 mL", b"6 mL")
        with zipfile.ZipFile(caminho, "w") as z:
            for n, c in conteudo.items():
                z.writestr(n, c)
        with self.assertRaisesRegex(ValueError, "manejos.csv"):
            exportacao.conferir(caminho)


class TestTelaManejo(ComPrograma):
    def setUp(self):
        super().setUp()
        self.fazenda = R.salvar_fazenda(self.db, "Boa Vista")
        self.pedir("app.abrir", pagina="manejo")

    def test_vacinar_com_o_bastao(self):
        self.assertEqual(self.bastao(CHIPS[0]), "Escolha o manejo primeiro")
        with self.assertRaises(R.ErroRebanho):
            self.pedir("pagina.iniciar", tipo="vacina", fazenda_id=self.fazenda)
        self.pedir("pagina.iniciar", tipo="vacina", fazenda_id=self.fazenda, produto="Raiva", categoria="Vaca")
        self.assertEqual(self.bastao(CHIPS[0]), "Vacina Raiva")
        self.assertEqual(self.app.painel["cor"], textos.OK)
        self.bastao(CHIPS[0])
        self.assertEqual(self.app.painel["cor"], textos.REPETIDO)
        self.pedir("pagina.ficha", animal_id=1)
        self.assertEqual(self.janela()["dados"]["manejos"][0]["nome"], "Vacina Raiva")
        self.bastao(CHIPS[1])
        self.assertEqual(self.pagina()["animais"], 2, "a ficha aberta não faz perder animal")
        self.pedir("pagina.apagar")
        self.assertEqual((self.pagina()["animais"], R.contar(self.db)), (1, (1, 1)))
        self.pedir("app.abrir", pagina="entrada")
        self.pedir("app.abrir", pagina="manejo")
        self.assertTrue(self.pagina()["andando"], "continua de onde parou")
        self.assertEqual(self.pedir("pagina.finalizar"), 1)
        self.assertTrue(self.pagina()["finalizado"])
        self.pedir("pagina.anteriores")
        self.assertEqual(self.app.pagina, "historico", "o Histórico é uma tela, não uma janela")
        self.pedir("pagina.ver", manejo_id=1)
        self.assertEqual(len(self.pagina()["dia"]["animais"]), 1)

    def test_iatf_em_andamento_aparece_com_a_proxima_etapa(self):
        self.pedir("pagina.iniciar", tipo="iatf", fazenda_id=self.fazenda, data=br(HOJE - timedelta(8)), categoria="Vaca")
        self.bastao(CHIPS[0])
        self.pedir("pagina.finalizar")
        self.pedir("pagina.outro")
        i = self.pagina()["iatfs"][0]
        self.assertEqual((i["proxima"], i["quando"]), (8, "é hoje"))
        self.pedir("pagina.iniciar", tipo="iatf", fazenda_id=self.fazenda, iatf_id=i["id"], dia=8)
        self.assertEqual((self.pagina()["animais"], self.pagina()["faltando"]), (0, 1))
        self.bastao(CHIPS[0])
        self.assertEqual((self.pagina()["animais"], self.pagina()["faltando"]), (1, 0))

    def test_identificar_completa_o_perfil_criado_no_manejo(self):
        self.pedir("pagina.iniciar", tipo="vacina", fazenda_id=self.fazenda, produto="Raiva")
        self.bastao(CHIPS[0])
        self.pedir("app.abrir", pagina="identificar")
        self.bastao(CHIPS[0])
        self.assertEqual(self.app.painel["detalhe"], "Completa o animal nº 1")
        self.assertTrue(self.pedir("pagina.gravar", chip=CHIPS[0], numero="15", marca="88"))
        a = R.animal(self.db, 1)
        self.assertEqual((R.contar(self.db), a["visual"], a["marca_fogo"]), ((1, 1), "V-AMARELO-15", "88"))
        self.pedir("pagina.apagar")
        self.assertEqual((R.contar(self.db), R.animal(self.db, 1)["visual"]), ((1, 1), None))

    def test_completar_varios_perfis_de_uma_vez(self):
        for chip, categoria in ((CHIPS[0], ""), (CHIPS[1], ""), (CHIPS[2], "Touro")):
            R.identificar_animal(self.db, self.fazenda, chip=chip, categoria=categoria)
        self.pedir("app.abrir", pagina="animais")
        self.pedir("pagina.completar", ids=[1, 2, 3])
        with self.assertRaisesRegex(ValueError, "nº 3"):
            self.na_janela("salvar", categoria="Vaca", sexo="", nascimento="", raca="")
        self.assertEqual(R.animal(self.db, 1)["categoria"], "", "nada mudou em nenhum")
        self.app.janelas[-1].ids = [1, 2]
        self.na_janela("salvar", categoria="Vaca", sexo="", nascimento="2 anos", raca="")
        self.assertEqual([R.animal(self.db, n)["categoria"] for n in (1, 2)], ["Vaca", "Vaca"])
        caminho = os.path.join(tempfile.mkdtemp(), "r.zip")
        self.pedir("pagina.exportar_pacote", caminho=caminho)
        self.assertIn("3 animais", self.app.aviso["texto"])


if __name__ == "__main__":
    unittest.main()
