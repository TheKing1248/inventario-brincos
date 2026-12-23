"""O trabalho com vários manejos de uma vez: listas, mudança no meio, troca de brinco e animal sem chip."""

import time

from inventario import conjuntos, exportacao
from inventario import fertili as F
from inventario import manejo as M
from inventario import rebanho as R
from inventario.armazenamento import celular_manejo
from testes.test_interface import ComPrograma
from testes.test_manejo import CHIPS, ComBanco

RAIVA, POLI = {"tipo": "vacina", "produto": "Raiva"}, {"tipo": "vacina", "produto": "Polivalente"}
LOTE, MOSCA, GESTACAO = {"tipo": "lugar", "nome": "Compra"}, {"tipo": "outro", "nome": "Brinco de mosca"}, {"tipo": "diagnostico"}


class TestTrabalho(ComBanco):
    def feito(self, animal_id):
        return [M.titulo(m) for m in reversed(M.do_animal(self.db, animal_id))]

    def test_cada_animal_fica_so_com_a_lista_da_hora(self):
        raiva, poli = M.iniciar_varios(self.db, [RAIVA, POLI], self.fazenda)
        a = M.passar(self.db, tag=CHIPS[0])["animal_id"]
        M.ligar(self.db, poli, False)
        b = M.passar(self.db, tag=CHIPS[1])["animal_id"]
        self.assertEqual((len(M.do_animal(self.db, a)), len(M.do_animal(self.db, b))), (2, 1))
        self.assertEqual(len(M.telas(self.db, M.abertos(self.db))), 2, "as duas listas ficam a um toque")
        M.usar_tela(self.db, [raiva, poli])
        self.assertTrue(M.passar(self.db, tag=CHIPS[1])["repetido"])
        self.assertEqual(len(M.do_animal(self.db, b)), 1, "ler de novo não acrescenta o que não foi feito")
        self.assertEqual(M.finalizar(self.db, raiva), 2)
        self.assertEqual(M.abertos(self.db), [])
        self.integro()

    def test_mudar_um_animal_nao_muda_a_lista(self):
        raiva, poli = M.iniciar_varios(self.db, [RAIVA, POLI], self.fazenda)
        a = M.passar(self.db, tag=CHIPS[0])["animal_id"]
        self.assertFalse(M.mudar_animal(self.db, poli, R.animal(self.db, a), False))
        self.assertEqual([m["id"] for m in M.lista(M.abertos(self.db))], [raiva, poli])
        self.assertEqual(len(M.do_animal(self.db, a)), 1)
        self.assertTrue(M.mudar_animal(self.db, raiva, R.animal(self.db, a), False), "sem nada, o perfil criado agora sai junto")
        self.assertIsNone(R.animal_do_brinco(self.db, CHIPS[0]))
        self.integro()

    def test_lote_leva_o_animal_e_desfazer_devolve(self):
        outra = R.salvar_fazenda(self.db, "Outra")
        a = self.animal(CHIPS[0], lote="Velho")
        M.iniciar_varios(self.db, [LOTE], outra)
        M.passar(self.db, tag=CHIPS[0])
        self.assertEqual((R.animal(self.db, a)["lote"], R.animal(self.db, a)["fazenda_id"]), ("Compra", outra))
        M.tirar_animal(self.db, M.abertos(self.db), a)
        self.assertEqual((R.animal(self.db, a)["lote"], R.animal(self.db, a)["fazenda_id"]), ("Velho", self.fazenda))
        self.integro()

    def test_troca_de_brinco_mantem_o_perfil_e_se_desfaz(self):
        a = self.animal(CHIPS[0], marca_fogo="77")
        M.iniciar_varios(self.db, [RAIVA], self.fazenda)
        item = M.trocar_brinco(self.db, R.animal(self.db, a), CHIPS[1], M.PERDIDO)
        M.passar(self.db, tag=CHIPS[1])
        self.assertEqual((R.animal_do_brinco(self.db, CHIPS[1])["id"], R.animal_do_brinco(self.db, CHIPS[0])), (a, None))
        self.assertEqual(self.db.brinco(CHIPS[0])["status"], "perdido")
        self.assertEqual(R.brincos_retirados(self.db), {CHIPS[0]: a})
        self.assertIn("Vacina Raiva", self.feito(a))
        self.integro()
        M.desfazer(self.db, item)
        self.assertEqual(R.animal(self.db, a)["chip"], CHIPS[0])
        self.integro()

    def por_no_lote(self, fazenda, nome, animal_id):
        m = M.iniciar(self.db, "lugar", fazenda, nome=nome)
        M.registrar_animal(self.db, m, R.animal(self.db, animal_id))
        M.finalizar(self.db, m)
        return M.itens(self.db, m)[0]["id"]

    def onde(self, animal_id):
        a = R.animal(self.db, animal_id)
        return a["lote"], a["fazenda_id"]

    def test_desfazer_lote_antigo_nao_apaga_o_mais_novo(self):
        f2, f3 = R.salvar_fazenda(self.db, "F2"), R.salvar_fazenda(self.db, "F3")
        for primeiro in (True, False):
            a = self.animal(CHIPS[0 if primeiro else 1], lote="Velho")
            um, dois = self.por_no_lote(f2, "L1", a), self.por_no_lote(f3, "L2", a)
            M.desfazer(self.db, um if primeiro else dois)
            self.assertEqual(self.onde(a), ("L2", f3) if primeiro else ("L1", f2))
            M.desfazer(self.db, dois if primeiro else um)
            self.assertEqual(self.onde(a), ("Velho", self.fazenda))
        self.integro()

    def test_desfazer_lote_respeita_a_ficha_e_a_transferencia(self):
        f2, f3 = R.salvar_fazenda(self.db, "F2"), R.salvar_fazenda(self.db, "F3")
        a, b, c = (self.animal(chip) for chip in CHIPS[:3])
        na_ficha = self.por_no_lote(self.fazenda, "L1", a)
        R.corrigir_animal(self.db, a, lote="L9")
        M.desfazer(self.db, na_ficha)
        self.assertEqual(self.onde(a), ("L9", self.fazenda))
        transferido = self.por_no_lote(f2, "L1", b)
        R.transferir(self.db, b, f3)
        M.desfazer(self.db, transferido)
        self.assertEqual(self.onde(b), ("", f3))
        um = self.por_no_lote(self.fazenda, "L1", c)
        R.corrigir_animal(self.db, c, lote="L9")
        dois = self.por_no_lote(self.fazenda, "L2", c)
        M.desfazer(self.db, um)
        M.desfazer(self.db, dois)
        self.assertEqual(self.onde(c)[0], "L9", "volta ao que estava na ficha entre os dois")

    def test_trocar_o_lote_de_um_animal_no_trabalho_aberto(self):
        a = self.animal(CHIPS[0], lote="Velho")
        um = M.iniciar_varios(self.db, [LOTE], self.fazenda)[0]
        M.passar(self.db, tag=CHIPS[0])
        dois = M.acrescentar(self.db, {"tipo": "lugar", "nome": "Outro"}, na_lista=False)
        M.mudar_animal(self.db, dois, R.animal(self.db, a), True)
        M.mudar_animal(self.db, um, R.animal(self.db, a), False)
        self.assertEqual(self.onde(a)[0], "Outro")
        M.mudar_animal(self.db, dois, R.animal(self.db, a), False)
        self.assertEqual(self.onde(a)[0], "Velho")

    def test_troca_recusada_nao_muda_nada(self):
        a, _b = self.animal(CHIPS[0]), self.animal(CHIPS[1])
        M.iniciar_varios(self.db, [RAIVA], self.fazenda)
        for novo, motivo in ((CHIPS[1], M.PERDIDO), (CHIPS[2], "sei lá"), (CHIPS[0], M.ESTRAGADO)):
            with self.assertRaises(M.ErroManejo):
                M.trocar_brinco(self.db, R.animal(self.db, a), novo, motivo)
        self.assertEqual((R.animal(self.db, a)["chip"], len(M.abertos(self.db))), (CHIPS[0], 1))
        self.integro()

    def test_animal_sem_chip_recebe_manejo_e_ganha_o_chip_depois(self):
        M.iniciar_varios(self.db, [RAIVA], self.fazenda)
        a = M.criar_animal(self.db, marca_fogo="55")
        M.passar(self.db, a)
        M.trocar_brinco(self.db, a, CHIPS[0], M.PERDIDO)
        self.assertEqual(R.animal_do_brinco(self.db, CHIPS[0])["id"], a["id"])
        self.assertIn("Vacina Raiva", self.feito(a["id"]))
        self.integro()

    def test_listas_usadas_ficam_guardadas_sem_repetir(self):
        for _ in range(2):
            ids = M.iniciar_varios(self.db, [RAIVA, POLI], self.fazenda)
            M.passar(self.db, tag=CHIPS[0])
            M.finalizar(self.db, ids[0])
        self.assertEqual([len(c["itens"]) for c in conjuntos.listar(self.db)], [2])

    def test_montar_alterar_e_apagar_uma_lista(self):
        chave = conjuntos.montar(self.db, [LOTE, RAIVA, MOSCA], "Compra de gado")
        nova = conjuntos.montar(self.db, [LOTE, RAIVA], "Compra de gado", no_lugar_de=chave)
        self.assertEqual([(c["chave"], len(c["itens"])) for c in conjuntos.listar(self.db)], [(nova, 2)])
        conjuntos.apagar(self.db, nova)
        self.assertEqual((conjuntos.listar(self.db), set(conjuntos.apagados(self.db))), ([], {chave, nova}))
        for ruim in ([], [{"tipo": "vacina"}], [RAIVA, RAIVA], [{"tipo": "troca"}], ["x"], None):
            with self.assertRaises(M.ErroManejo, msg=str(ruim)):
                conjuntos.montar(self.db, ruim)

    def test_fertili_recebe_o_chip_novo_e_reconhece_o_antigo(self):
        a = self.animal(CHIPS[0])
        R.corrigir_animal(self.db, a, numero_fertili="F1")
        ids = M.iniciar_varios(self.db, [LOTE], self.fazenda)
        M.trocar_brinco(self.db, R.animal(self.db, a), CHIPS[1], M.ESTRAGADO)
        M.passar(self.db, tag=CHIPS[1])
        M.finalizar(self.db, ids[0])
        blocos = {b["tela"]: b for b in F.pendentes(self.db)}
        self.assertEqual(blocos[F.BRINCO]["linhas"][0][::2], ("F1", CHIPS[1]))
        self.assertIn(None, blocos, "o lote só entra à mão")
        dif, _ = F.confrontar(self.db, [{"numero": "F1", "chip": CHIPS[0], "sexo": "", "nascimento": ""}])
        self.assertEqual([(d["tipo"], d["animal_id"]) for d in dif], [(F.DIFERENTE, a)])
        self.assertIn(CHIPS[1], dif[0]["texto"])


class TestTelaDoTrabalho(ComPrograma):
    A, B = CHIPS[0], CHIPS[1]

    def setUp(self):
        super().setUp()
        self.fazenda = R.salvar_fazenda(self.db, "Boa Vista")
        self.pedir("app.abrir", pagina="manejo")

    def comecar(self, *itens, nome=""):
        chave = self.pedir("pagina.guardar_conjunto", itens=list(itens), nome=nome)
        self.pedir("pagina.iniciar_conjunto", chave=chave, fazenda_id=self.fazenda)

    @property
    def dados(self):
        return self.app.paginas["manejo"].dados()

    def test_lista_diagnostico_e_troca_de_tela(self):
        self.comecar(RAIVA, GESTACAO, nome="IATF")
        self.bastao(self.A)
        self.assertEqual((self.dados["pede"]["tipo"], self.dados["animais"]), ("diagnostico", 1))
        self.pedir("pagina.responder", valor="Prenha")
        self.assertIn("Prenha", self.app.painel["frase"])
        gestacao = next(m["id"] for m in self.dados["manejos"] if m["titulo"] == "Diagnóstico")
        self.pedir("pagina.ligar", manejo_id=gestacao, ligado=False)
        self.bastao(self.B)
        self.assertIsNone(self.dados["pede"])
        self.assertEqual([(t["titulo"], t["atual"]) for t in self.dados["telas"]], [("IATF", False), ("Vacina Raiva", True)])

    def test_ficha_exportacao_e_ida_para_o_celular_com_lote_e_troca(self):
        self.comecar(LOTE)
        self.bastao(self.A)
        a = R.animal_do_brinco(self.db, self.A)
        self.pedir("pagina.trocar_brinco", animal_id=a["id"], motivo="Estragado")
        self.bastao(self.B)
        self.pedir("pagina.finalizar")
        self.pedir("pagina.ficha", animal_id=a["id"])
        self.app.janelas[-1].dados()
        self.assertIn("manejos.csv", exportacao.tabelas(self.db))
        ida = celular_manejo.exportar(self.db)
        self.assertIn("Lote Compra · Boa Vista", [m["texto"] for m in ida["manejos_do_animal"][str(a["id"])]])
        self.assertEqual((ida["sugestoes"]["nomes"], ida["sugestoes"]["motivos"]), ([], []), "nome de lote e motivo de troca não são sugestão")

    def test_troca_de_brinco_pela_marca_de_fogo(self):
        a = R.identificar_animal(self.db, self.fazenda, chip=self.A, marca_fogo="77")["animal_id"]
        self.comecar(RAIVA)
        achados = self.pedir("pagina.achar", texto="77")
        self.pedir("pagina.trocar_brinco", animal_id=achados[0]["animal_id"], motivo="Perdido")
        self.assertTrue(self.dados["trocando"])
        self.bastao(self.B)
        self.assertEqual((R.animal(self.db, a)["chip"], self.dados["animais"], self.dados["trocando"]), (self.B, 1, False))
        self.pedir("pagina.apagar")
        self.assertEqual((R.animal(self.db, a)["chip"], self.dados["animais"]), (self.A, 0))

    def test_numero_repetido_pede_a_escolha_e_o_desconhecido_pode_ser_criado(self):
        for cor in ("AZUL", "AMARELO"):
            R.identificar_animal(self.db, self.fazenda, visual=f"V-{cor}-15")
        self.comecar(RAIVA)
        r = self.pedir("pagina.digitar", texto="15")
        self.assertEqual((r["limpar"], len(r["achados"]), r["criar"]), (False, 2, False))
        self.pedir("pagina.escolher", animal_id=r["achados"][0]["animal_id"])
        self.assertEqual(self.dados["animais"], 1)
        self.assertTrue(self.pedir("pagina.digitar", texto="999")["criar"])
        self.pedir("pagina.criar", numero="999")
        self.assertEqual((self.dados["animais"], self.dados["ultimos"][0]["numero"]), (2, "999"))

    def test_mil_animais_nao_deixam_a_tela_lenta(self):
        self.comecar(RAIVA, POLI, MOSCA)
        with self.db.transacao():
            for n in range(1000):
                M.passar(self.db, tag=f"9010250003{n:05d}")
        inicio = time.perf_counter()
        self.assertEqual(self.dados["animais"], 1000)
        self.assertLess(time.perf_counter() - inicio, 0.5)
