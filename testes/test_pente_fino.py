"""Pente fino de 30/12/2026: os defeitos achados na revisão dos dois programas, um teste para cada.

Cada teste descreve um dia comum na fazenda que dava errado. Os do aplicativo estão no repositório dele."""

import os
import sqlite3
import tempfile
from datetime import date, timedelta

import testes  # noqa: F401
from inventario import identificacao as ID
from inventario import manejo as M
from inventario import rebanho as R
from inventario.armazenamento import celular
from inventario.interface import textos
from testes.test_celular import gravar, linha, sessao
from testes.test_celular_manejo import ComCelular, manejo, passou
from testes.test_interface import ComPrograma

A, B, NOVO = "901025000000200", "901025000000201", "901025000000209"
CHAVES = [c * 32 for c in "0123456789abcdef"]
HOJE = date.today()
br = lambda d: f"{d:%d/%m/%Y}"


class TestTrocaComOCelular(ComCelular):
    """O que travava ou desviava a sincronização."""

    def setUp(self):
        super().setUp()
        self.outra = R.salvar_fazenda(self.db, "Santa Rita")
        self.a = R.animal_do_brinco(self.db, A)["id"]

    def test_animal_vendido_aqui_nao_trava_o_que_vem_do_celular(self):
        R.mudar_situacao(self.db, self.a, "vendido")
        lote = manejo(CHAVES[0], "lugar", passou(A), passou(B), fazenda="Santa Rita", nome="Engorda")
        r = self.trazer(lote, sessoes=[sessao("entrada", linha(NOVO))])
        self.assertEqual((r["sessoes"], r["manejos"]), (1, 1), "o resto entra")
        self.assertEqual(R.animal(self.db, self.a)["fazenda_id"], self.fazenda, "o vendido fica onde estava")
        self.assertEqual(R.animal_do_brinco(self.db, B)["fazenda_id"], self.outra)
        self.assertEqual(self.trazer(lote)["manejos"], 0, "e não vem de novo")

    def test_fazenda_que_mudou_de_nome_e_achada_pelo_numero(self):
        R.salvar_fazenda(self.db, "Boa Vista I", "", "", self.fazenda)
        vacina = manejo(CHAVES[1], "vacina", passou(A), produto="Raiva", fazenda_numero=self.fazenda)
        self.assertEqual(self.trazer(vacina)["manejos"], 1)
        with self.assertRaises(Exception, msg="sem o número, o aviso de fazenda não cadastrada continua"):
            self.trazer(manejo(CHAVES[2], "vacina", passou(B), produto="Raiva"))

    def test_marca_de_fogo_de_um_vendido_usada_de_novo(self):
        vendida = R.identificar_animal(self.db, self.fazenda, marca_fogo="71", categoria="Vaca")["animal_id"]
        R.mudar_situacao(self.db, vendida, "vendido")
        antes = len(R.buscar_animais(self.db, situacao=None))
        novilha = {"chip": "", "marca_fogo": "71", "animal": -1, "feito_em": "2026-12-01 08:00:00"}
        self.trazer(manejo(CHAVES[3], "vacina", novilha, produto="Raiva"))
        self.assertEqual(len(M.do_animal(self.db, vendida)), 0, "a vacina não vai para o histórico da vendida")
        self.assertEqual(len(R.buscar_animais(self.db, situacao=None)), antes + 1, "a novilha ganha o perfil dela")

    def test_o_mesmo_arquivo_duas_vezes_nao_muda_nada(self):
        tudo = dict(sessoes=[sessao("entrada", linha(NOVO))])
        lotes = (manejo(CHAVES[4], "lugar", passou(A), passou(B), fazenda="Santa Rita", nome="X"),
                 manejo(CHAVES[5], "pesagem", passou(B, valor="300")))
        self.trazer(*lotes, **tudo)
        antes = "\n".join(self.db.con.iterdump())
        self.trazer(*lotes, **tudo)
        self.assertEqual("\n".join(self.db.con.iterdump()), antes)

    def test_erro_em_qualquer_gravacao_desfaz_a_importacao_inteira(self):
        caminho = gravar(os.path.join(self.pasta, "q.json"), sessoes=[sessao("entrada", linha(NOVO))], extra={
            "manejos": [manejo(CHAVES[6], "lugar", passou(A), passou(B), fazenda="Santa Rita", nome="X")], "iatfs": [],
            "perfis": [{"chip": A, "raca": "Nelore", "alterado_em": "2026-12-20 10:00:00", "chave": CHAVES[7], "antes": {}}]})
        antes, real = "\n".join(self.db.con.iterdump()), self.db.con

        class Falha:
            """A conexão de verdade, que falha na enésima gravação."""
            def __init__(self, alvo):
                self.alvo, self.feitas = alvo, 0

            def execute(self, comando, *resto):
                if comando.lstrip()[:6].upper() in ("INSERT", "UPDATE", "DELETE"):
                    self.feitas += 1
                    if self.feitas == self.alvo:
                        raise sqlite3.OperationalError("disk I/O error")
                return real.execute(comando, *resto)

            def __getattr__(self, nome):
                return getattr(real, nome)

        alvo = 0
        while True:
            alvo += 1
            self.db.con = Falha(alvo)
            try:
                celular.importar(self.db, caminho)
                break
            except sqlite3.OperationalError:
                self.db.con = real
                self.assertEqual("\n".join(real.iterdump()), antes, f"sobrou resto ao falhar na gravação {alvo}")
            finally:
                self.db.con = real
        self.assertGreater(alvo, 10)


class ComManejo(ComPrograma):
    def setUp(self):
        super().setUp()
        self.fazenda = R.salvar_fazenda(self.db, "Boa Vista")
        for chip in (A, B):
            R.identificar_animal(self.db, self.fazenda, chip=chip, categoria="Vaca")
        self.pedir("app.abrir", pagina="manejo")


class TestTelaDoManejo(ComManejo):
    def test_peso_digitado_continua_quando_o_bastao_rele_o_mesmo_animal(self):
        self.pedir("pagina.iniciar", tipo="pesagem", fazenda_id=self.fazenda)
        self.bastao(A)
        de = self.pagina()["pede"]["de"]
        self.bastao(A)
        self.assertEqual(self.pagina()["pede"]["de"], de, "a tela não refaz o campo: é o mesmo animal")
        self.app.leitura_recusada("código não confere")
        self.assertEqual((self.pagina()["pede"]["de"], self.app.painel["cor"]), (de, textos.ESPERA),
                         "a leitura com erro avisa, e a pergunta continua na tela")
        self.assertIn("Leitura com erro", self.app.aviso["texto"])
        self.bastao(B)
        self.assertNotEqual(self.pagina()["pede"]["de"], de, "outro animal, campo novo")

    def test_troca_de_brinco_espera_o_bastao_e_cancela_ao_fechar(self):
        self.pedir("pagina.iniciar", tipo="vacina", fazenda_id=self.fazenda, produto="Raiva")
        self.pedir("pagina.trocar_brinco", animal_id=1, motivo=M.PERDIDO)       # a janela abriu
        self.assertTrue(self.pagina()["trocando"])
        self.app.leitura_recusada("código não confere")
        self.assertTrue(self.pagina()["trocando"], "uma leitura com erro não faz esquecer a troca")
        self.bastao(NOVO)                                                                   # leu sem clicar em nada
        self.assertEqual(len(R.buscar_animais(self.db)), 2, "não cria outro animal")
        self.assertEqual(R.animal(self.db, 1)["chip"], NOVO)
        self.pedir("pagina.trocar_brinco", animal_id=2, motivo=M.PERDIDO)
        self.pedir("pagina.pular")                                                          # fechou no X
        self.bastao("901025000000300")
        self.assertEqual(R.animal(self.db, 2)["chip"], B, "troca cancelada não fica armada")

    def test_iatf_pela_metade_nao_pula_de_etapa_e_avisa_quem_faltou(self):
        self.pedir("pagina.iniciar", tipo="iatf", fazenda_id=self.fazenda, data=br(HOJE - timedelta(12)), categoria="Vaca")
        self.bastao(A)
        self.bastao(B)
        self.pedir("pagina.finalizar")
        self.pedir("pagina.outro")
        i = self.pagina()["iatfs"][0]
        self.assertEqual((i["proxima"], i["quando"], i["atrasada"]), (8, "atrasado 4 dias", True))
        self.pedir("pagina.iniciar", tipo="iatf", fazenda_id=self.fazenda, iatf_id=i["id"], dia=8)
        self.bastao(A)                                      # só uma das duas
        self.pedir("pagina.finalizar")
        self.pedir("pagina.outro")
        i = self.pagina()["iatfs"][0]
        self.assertEqual((i["proxima"], i["quando"]), (8, "faltam 1, atrasado 4 dias"), "o D8 continua, com quem falta")
        self.pedir("pagina.iniciar", tipo="iatf", fazenda_id=self.fazenda, iatf_id=i["id"], dia=10)
        self.bastao(B)
        self.assertEqual(self.app.painel["cor"], textos.REPETIDO)
        self.assertIn("Sem D8", self.app.painel["detalhe"])
        self.bastao(A)
        self.assertEqual(self.app.painel["cor"], textos.OK)

    def test_fazenda_nova_sem_sair_da_tela(self):
        self.pedir("app.nova_fazenda")
        self.assertEqual((self.app.pagina, self.janela()["tipo"]), ("manejo", "fazenda"))


class TestMesmoNumero(ComPrograma):
    def setUp(self):
        super().setUp()
        self.fazenda, self.outra = R.salvar_fazenda(self.db, "Boa Vista"), R.salvar_fazenda(self.db, "Santa Rita")
        self.ids = [R.identificar_animal(self.db, self.fazenda, visual=ID.chave_visual(cor, "15"))["animal_id"] for cor in ID.CORES_BRINCO[:2]]

    def test_transferir_e_contagem_deixam_escolher(self):
        self.pedir("app.abrir", pagina="transferir")
        self.pedir("pagina.escolher", fazenda_id=self.outra)
        r = self.pedir("pagina.digitar", texto="15")
        self.assertEqual([a["animal_id"] for a in r["achados"]], self.ids)
        self.pedir("pagina.escolher_animal", animal_id=self.ids[1])
        self.assertEqual([R.animal(self.db, i)["fazenda_id"] for i in self.ids], [self.fazenda, self.outra])
        self.pedir("app.abrir", pagina="contagem")
        self.pedir("pagina.iniciar", fazenda_id=self.fazenda, nome="Balanço")
        self.assertEqual(len(self.pedir("pagina.digitar", texto="15")["achados"]), 2)
        self.pedir("pagina.escolher_animal", animal_id=self.ids[0])
        self.assertEqual(self.pagina()["contados"], 1)


class TestDiaADia(ComPrograma):
    def setUp(self):
        super().setUp()
        self.fazenda, self.outra = R.salvar_fazenda(self.db, "Boa Vista"), R.salvar_fazenda(self.db, "Santa Rita")
        self.ids = [R.identificar_animal(self.db, self.fazenda, chip=chip)["animal_id"] for chip in (A, B, NOVO)]

    def test_baixa_de_varios_animais_de_uma_vez(self):
        self.pedir("app.abrir", pagina="animais")
        self.pedir("pagina.dar_baixa", ids=self.ids[:2])
        self.assertEqual(self.janela()["dados"]["total"], 2)
        self.na_janela("confirmar", situacao="vendido", data="28/12/2026", motivo="Frigorífico")
        self.assertEqual([R.animal(self.db, i)["situacao"] for i in self.ids], ["vendido", "vendido", "rebanho"])
        self.assertTrue(any("Frigorífico" in R.descrever_evento(e) for e in R.linha_do_tempo(self.db, self.ids[0])))
        self.assertTrue(self.db.verificar_integridade()["ok"])

    def test_com_a_janela_do_destino_aberta_ninguem_vai_para_o_destino_antigo(self):
        self.pedir("app.abrir", pagina="transferir")
        self.pedir("pagina.escolher", fazenda_id=self.outra)
        self.pedir("pagina.mudando_destino", aberta=True)
        self.bastao(A)
        self.assertEqual(R.animal(self.db, self.ids[0])["fazenda_id"], self.fazenda)
        self.assertIn("Nada foi gravado", self.app.aviso["texto"])
        self.pedir("pagina.mudando_destino", aberta=False)
        self.bastao(A)
        self.assertEqual(R.animal(self.db, self.ids[0])["fazenda_id"], self.outra)

    def test_bastao_que_cai_sozinho_avisa_e_o_desligado_de_proposito_nao(self):
        self.app._status("conectado", "Conectado a RFID_UART")
        self.app._status("desconectado", "Bastão desconectado")
        self.assertTrue(self.tela()["conexao"]["caiu"])
        self.assertIn("desconectou", self.app.aviso["texto"])
        self.app._status("conectado", "Conectado a RFID_UART")
        self.assertFalse(self.tela()["conexao"]["caiu"])
        self.app.aviso = None
        self.pedir("app.desconectar_bastao")
        self.app._status("desconectado", "Bastão desconectado")
        self.assertFalse(self.tela()["conexao"]["caiu"])

    def test_tela_inicial_so_avisa_quando_ha_o_que_fazer(self):
        self.app.config["ultimo_backup"] = f"{HOJE:%d/%m/%Y} 08:00  →  x.db"
        self.pedir("app.abrir", pagina="inicio")
        self.assertEqual(self.pagina()["avisos"], [])
        self.app.config["ultimo_backup"] = f"{HOJE - timedelta(20):%d/%m/%Y} 08:00  →  x.db"
        self.pedir("app.abrir", pagina="manejo")
        self.pedir("pagina.iniciar", tipo="iatf", fazenda_id=self.fazenda, data=br(HOJE - timedelta(9)), categoria="Vaca")
        self.bastao(A)
        self.pedir("pagina.finalizar")
        self.pedir("app.abrir", pagina="inicio")
        textos_ = [a["texto"] for a in self.pagina()["avisos"]]
        self.assertEqual(len(textos_), 2)
        self.assertIn("D8 atrasado 1 dia", textos_[0])
        self.assertIn("Último backup há 20 dias", textos_[1])

    def test_vacinas_e_pesagem_do_mesmo_dia_sao_um_manejo_so_no_historico(self):
        ids = M.iniciar_varios(self.db, [{"tipo": M.VACINA, "produto": "Polivalente"}, {"tipo": M.VACINA, "produto": "Raiva"},
                                         {"tipo": M.PESAGEM}], self.fazenda)
        for animal in self.ids[:2]:
            for m in ids:
                M.registrar_animal(self.db, m, R.animal(self.db, animal), valor="300" if m == ids[2] else "")
        M.finalizar(self.db, ids[0])
        self.pedir("app.abrir", pagina="manejo")
        self.pedir("pagina.anteriores")
        dias = self.pagina()["dias"]
        self.assertEqual(len(dias), 1, "três itens feitos juntos, um dia de curral")
        self.assertIn("Polivalente", dias[0]["partes"])
        self.assertIn("Pesagem", dias[0]["partes"])
        self.assertEqual(dias[0]["animais"], 2, "dois animais, e não seis")
        dia = self.pagina()["dia"]
        self.assertEqual((dia["total"], dia["resumo"]), (2, "média 300 kg"))
        self.assertEqual([a["detalhe"] for a in dia["animais"]], ["300 kg", "300 kg"], "cada animal uma vez, com o que recebeu")

    def test_historico_filtra_abre_a_ficha_e_diz_quem_faltou(self):
        for animal in self.ids:
            R.corrigir_animal(self.db, animal, lote="Engorda")
        ids = M.iniciar_varios(self.db, [{"tipo": M.VACINA, "produto": "Raiva"}, {"tipo": M.PESAGEM}], self.fazenda)
        for animal in self.ids[:-1]:                        # o último do lote não passou
            for m in ids:
                M.registrar_animal(self.db, m, R.animal(self.db, animal), valor="310" if m == ids[1] else "")
        self.pedir("app.abrir", pagina="manejo")
        self.pedir("pagina.finalizar")
        self.assertEqual(self.pagina()["faltaram"], 1)
        self.assertIn("Faltou 1 do lote Engorda", self.app.painel["detalhe"])
        self.pedir("pagina.ver_feito", faltaram=True)
        d = self.pagina()
        self.assertEqual((d["dia"]["so_faltaram"], [a["id"] for a in d["dia"]["animais"]]), (True, [self.ids[-1]]))
        self.pedir("pagina.voltar")
        self.assertEqual(self.pagina()["dia"]["total"], len(self.ids) - 1)
        self.assertEqual([t for t, _nome in self.pagina()["tipos"]], ["", M.VACINA, M.PESAGEM])
        self.pedir("pagina.filtrar", tipo=M.PESAGEM)
        self.assertEqual(len(self.pagina()["dias"]), 1)
        self.pedir("pagina.ver_animal", animal_id=self.ids[0])
        ficha = self.pagina()["animal"]
        self.assertEqual((ficha["peso"], ficha["dias"][0]["dia"], ficha["dias"][0]["texto"]), ("310 kg", "Hoje", "Raiva · 310 kg"))
        self.pedir("pagina.voltar")
        self.assertIsNone(self.pagina()["animal"])

    def test_tela_do_celular_tambem_mostra_o_backup(self):
        self.pedir("app.abrir", pagina="celular")
        d = self.pagina()
        self.assertEqual((d["ultimo_backup"], d["ultima_troca"]), ("", ""))
