"""Manejos e perfis que vêm do celular, e o que vai para ele."""

import json
import os
import tempfile

import testes  # noqa: F401
from inventario import contagem as C
from inventario import manejo as M
from inventario import rebanho as R
from inventario.armazenamento import celular
from testes.test_celular import gravar, linha
from testes.test_interface import ComPrograma

A, B, NOVO, TOURO = (f"90102500000020{n}" for n in range(4))
IATF, D0, D8, VACINA = (c * 32 for c in "abcd")


def passou(chip, dia="2026-12-01", hora="08:00:00", **extra):
    return {"chip": chip, "feito_em": f"{dia} {hora}", "linha_do_bastao": linha(chip)["linha_do_bastao"], **extra}


def manejo(chave, tipo, *animais, data="2026-12-01", **extra):
    return {"chave": chave, "tipo": tipo, "fazenda": "Boa Vista", "data": data, "inicio": f"{data} 07:00:00",
            "fim": f"{data} 11:00:00", "animais": list(animais), **extra}


PROTOCOLO = {"chave": IATF, "nome": "Lote 1", "dias": [0, 8, 10], "d0": "2026-12-01"}


class ComCelular(ComPrograma):
    def setUp(self):
        super().setUp()
        self.pasta = tempfile.mkdtemp()
        self.fazenda = R.salvar_fazenda(self.db, "Boa Vista")
        for chip, categoria in ((A, "Vaca"), (B, ""), (TOURO, "Touro")):
            R.identificar_animal(self.db, self.fazenda, chip=chip, categoria=categoria)

    def trazer(self, *manejos, iatfs=(PROTOCOLO,), perfis=(), **envelope):
        caminho = gravar(os.path.join(self.pasta, "v.json"),
                         extra={"manejos": list(manejos), "iatfs": list(iatfs), "perfis": list(perfis)}, **envelope)
        r = self.pedir("app.trazer_do_celular", caminho=caminho)
        self.assertTrue(self.db.verificar_integridade()["ok"])
        return r

    def pagina_celular(self):
        return self.app.paginas["celular"].dados()


class TestManejosDoCelular(ComCelular):
    def test_iatf_do_campo_e_de_novo_sem_duplicar(self):
        lote = (manejo(D8, "iatf", passou(A, "2026-12-09"), data="2026-12-09", iatf=IATF, dia=8),
                manejo(D0, "iatf", passou(A), passou(NOVO), passou(TOURO), iatf=IATF, dia=0, categoria="Novilha"))
        r = self.trazer(*lote)
        self.assertEqual((r["manejos"], r["animais"], r["sem_efeito"]), (2, 1, 1), "o touro ficou de fora")
        self.assertEqual(M.iatf_do_animal(self.db, 1), [{"nome": "Lote 1", "etapas": [(0, "2026-12-01"), (8, "2026-12-09"), (10, "")]}])
        novo = R.animal_do_brinco(self.db, NOVO)
        self.assertEqual((novo["categoria"], novo["sexo"], novo["criado_em"][:10]), ("Novilha", "F", "2026-12-01"))
        self.assertTrue(self.pagina_celular()["manejos"])
        self.assertEqual(self.trazer(*lote)["manejos"], 0)
        self.assertEqual(len(M.listar(self.db)), 2)

    def test_etapa_ja_lancada_aqui_nao_repete_e_a_aberta_continua(self):
        self.trazer(manejo(D0, "iatf", passou(A), passou(B), iatf=IATF, dia=0))
        aqui = M.iniciar(self.db, "iatf", self.fazenda, data="09/12/2026", iatf_id=1, dia=8)
        M.registrar_chip(self.db, aqui, A)
        r = self.trazer(manejo(D8, "iatf", passou(A, "2026-12-09"), data="2026-12-09", iatf=IATF, dia=8))
        self.assertEqual((r["manejos"], r["sem_efeito"]), (0, 1))
        self.assertEqual(M.aberto(self.db)["id"], aqui)
        self.assertEqual(len(M.listar(self.db)), 2, "manejo que ficou sem animal não é gravado")

    def test_arquivo_errado_nao_muda_nada(self):
        for ruim in (manejo("x", "vacina", passou(A), produto="Raiva"), manejo(VACINA, "vacina", passou(A)),
                     manejo(VACINA, "vacina", passou(A), produto="Raiva", fazenda="Outra"),
                     manejo(D8, "iatf", passou(A), iatf="e" * 32, dia=8), manejo(D8, "iatf", passou(A), iatf=IATF, dia=7),
                     manejo(VACINA, "vacina", passou(A), produto="Raiva", data="01/12/2026")):
            with self.assertRaises(ValueError, msg=str(ruim)):
                self.trazer(manejo(D0, "iatf", passou(A), iatf=IATF, dia=0), ruim)
            self.assertEqual((M.listar(self.db), M.protocolos(self.db)), ([], []))

    def test_linha_ruim_fica_de_fora(self):
        ruim = {**passou(A), "linha_do_bastao": linha(A)["linha_do_bastao"][:-4] + "0000"}
        r = self.trazer(manejo(VACINA, "vacina", ruim, passou(B), produto="Raiva"))
        self.assertEqual((r["manejos"], r["ignoradas"]), (1, 1))

    def test_perfil_completado_no_campo(self):
        depois = "2099-01-01 00:00:00"
        r = self.trazer(perfis=[{"chip": B, "visual": "V-AZUL-15", "marca_fogo": "88", "categoria": "vaca", "alterado_em": depois},
                                {"chip": A, "categoria": "Novilha", "raca": "Nelore", "alterado_em": "2020-01-01 00:00:00"},
                                {"chip": TOURO, "marca_fogo": "88", "raca": "Angus", "alterado_em": depois}])
        b, a, touro = (R.animal_do_brinco(self.db, c) for c in (B, A, TOURO))
        self.assertEqual((b["visual"], b["marca_fogo"], b["categoria"], b["sexo"]), ("V-AZUL-15", "88", "Vaca", "F"))
        self.assertEqual((a["categoria"], a["raca"]), ("Vaca", "Nelore"), "o que é mais antigo só preenche o vazio")
        self.assertEqual((touro["marca_fogo"], touro["raca"]), ("", "Angus"), "a marca repetida não entra; o resto entra")
        self.assertEqual((r["perfis"], r["sem_efeito"], r["divergencias"]), (3, 0, 2), "a categoria e a marca repetida viram pergunta")

    def test_o_que_vai_para_o_celular(self):
        self.trazer(manejo(D0, "iatf", passou(A), iatf=IATF, dia=0, produto="Implante"))
        caminho = os.path.join(self.pasta, "ida.json")
        celular.exportar_rebanho(self.db, caminho)
        with open(caminho, encoding="utf-8") as f:
            envelope = json.load(f)
        c = json.loads(envelope["conteudo"])
        self.assertEqual(envelope["versao"], 5)
        self.assertEqual(c["iatfs"], [{**PROTOCOLO, "etapas": {"0": [1], "8": [], "10": []}}])
        self.assertEqual(c["manejos_do_animal"], {"1": [{"data": "2026-12-01", "texto": "IATF D0 · Lote 1 · Implante"}]})
        self.assertEqual((c["manejos_recebidos"], c["sugestoes"]["produtos"]["iatf"]), ([D0], ["Implante"]))

    def test_arquivo_da_versao_3_continua_valendo(self):
        conteudo = json.dumps({"sessoes": [], "cadastros": [], "contagens": []})
        r = self.trazer(versao=3, conteudo=conteudo, sha256=celular.verificacao(celular.FORMATO_VOLTA, 3, conteudo))
        self.assertEqual(r["ignoradas"], 0)

    def test_manejo_apagado_aqui_nao_volta_do_celular(self):
        vacina = manejo(VACINA, "vacina", passou(A), produto="Raiva")
        self.trazer(vacina)
        item = M.itens(self.db, M.listar(self.db)[0]["id"])[0]
        M.desfazer(self.db, item["id"])
        self.assertEqual(M.listar(self.db), [])
        self.assertEqual(self.trazer(vacina)["manejos"], 0)
        caminho = os.path.join(self.pasta, "ida.json")
        celular.exportar_rebanho(self.db, caminho)
        with open(caminho, encoding="utf-8") as f:
            self.assertIn(VACINA, json.loads(json.load(f)["conteudo"])["manejos_recebidos"])

    def test_tirar_do_manejo_quem_faltou_numa_contagem_mantem_o_perfil(self):
        self.trazer(manejo(VACINA, "vacina", passou(NOVO), produto="Raiva"))
        contagem = C.iniciar(self.db, self.fazenda)
        C.finalizar(self.db, contagem)
        item = M.itens(self.db, M.listar(self.db)[0]["id"])[0]
        self.assertFalse(M.desfazer(self.db, item["id"]))
        self.assertIsNotNone(R.animal_do_brinco(self.db, NOVO))
        self.assertTrue(self.db.verificar_integridade()["ok"])


LUGAR, TROCA = "e" * 32, "f" * 32


class TestLoteETrocaDoCelular(ComCelular):
    def troca(self, antigo, novo, hora="09:00:00", chave=TROCA, **extra):
        return manejo(chave, "troca", passou(antigo, hora=hora, valor=novo, **{"linha_do_bastao": linha(novo)["linha_do_bastao"], **extra}),
                      nome="chip", motivo="Perdido")

    def historico(self, animal_id):
        return " | ".join(e["descricao"] or "" for e in self.db.con.execute(
            "SELECT descricao FROM eventos_animal WHERE animal_id=?", (animal_id,)))

    def test_depois_da_troca_o_brinco_novo_e_do_mesmo_animal(self):
        vacina = manejo(VACINA, "vacina", passou(A, hora="08:00:00"), passou(NOVO, hora="09:05:00"), produto="Raiva")
        duas = manejo(VACINA, "vacina", passou(NOVO, hora="09:05:00"), produto="Raiva")
        for r in (self.trazer(duas, self.troca(A, NOVO)), self.trazer(duas, self.troca(A, NOVO)), self.trazer(vacina)):
            self.assertEqual(r["animais"], 0)
        self.assertEqual((R.animal(self.db, 1)["chip"], len(M.do_animal(self.db, 1)), len(R.buscar_animais(self.db))), (NOVO, 2, 3))

    def test_animal_criado_e_trocado_no_campo(self):
        outro = "901025000002009"
        r = self.trazer(self.troca(NOVO, outro), manejo(VACINA, "vacina", passou(NOVO), passou(TOURO), produto="Raiva"))
        self.assertEqual((r["animais"], R.animal_do_brinco(self.db, outro)["id"], len(R.buscar_animais(self.db))), (1, 4, 4))

    def test_troca_que_nao_serve_aqui_nao_mistura_os_animais(self):
        r = self.trazer(self.troca(A, B), manejo(VACINA, "vacina", passou(B, hora="09:05:00"), produto="Raiva"))
        self.assertEqual((r["sem_efeito"], R.animal(self.db, 1)["chip"], R.animal(self.db, 2)["chip"]), (1, A, B))
        self.assertEqual((len(M.do_animal(self.db, 1)), len(M.do_animal(self.db, 2))), (1, 0), "a vacina é de quem ganhou o brinco lá")
        self.assertIn("não entrou", self.historico(1))

    def test_brinco_ja_trocado_aqui_fica(self):
        aqui = "901025000002008"
        R.trocar_brinco(self.db, 1, aqui, "Perdido", "perdido")
        self.trazer(self.troca(A, NOVO), manejo(VACINA, "vacina", passou(NOVO, hora="09:05:00"), produto="Raiva"))
        self.assertEqual((R.animal(self.db, 1)["chip"], len(R.buscar_animais(self.db)), len(M.do_animal(self.db, 1))), (aqui, 3, 1))

    def recebidos(self):
        caminho = os.path.join(self.pasta, "i.json")
        celular.exportar_rebanho(self.db, caminho)
        with open(caminho, encoding="utf-8") as f:
            return json.loads(json.load(f)["conteudo"])["manejos_recebidos"]

    def test_o_que_nao_entrou_nao_volta_a_cada_sincronizacao(self):
        R.corrigir_animal(self.db, 2, lote="Daqui")
        recusados = (self.troca(A, B), manejo(LUGAR, "lugar", passou(B, lote_antes=""), nome="Compra"),
                     manejo(D0, "iatf", passou(TOURO), iatf=IATF, dia=0))
        self.assertEqual([self.trazer(*recusados)["sem_efeito"] for _ in range(3)], [3, 0, 0])
        self.assertEqual((self.historico(1).count("não entrou"), self.historico(2).count("não entrou")), (1, 1))
        self.assertLessEqual({TROCA, LUGAR, D0}, set(self.recebidos()))
        self.assertEqual((M.listar(self.db), M.protocolos(self.db)), ([], []))

    def test_troca_recusada_que_volta_ainda_diz_de_quem_e_o_brinco_novo(self):
        R.trocar_brinco(self.db, 1, "901025000002008", "Perdido", "perdido")
        self.trazer(self.troca(A, NOVO))
        r = self.trazer(self.troca(A, NOVO), manejo(VACINA, "vacina", passou(NOVO, hora="09:05:00"), produto="Raiva"))
        self.assertEqual((r["animais"], len(R.buscar_animais(self.db)), len(M.do_animal(self.db, 1))), (0, 3, 1))

    def test_linha_com_erro_nao_e_dada_como_recebida(self):
        ruim = {**passou(A), "linha_do_bastao": linha(A)["linha_do_bastao"][:-4] + "0000"}
        self.trazer(manejo(VACINA, "vacina", ruim, produto="Raiva"))
        self.assertNotIn(VACINA, self.recebidos())

    def test_dois_lotes_no_mesmo_trabalho_na_ordem_em_que_foram_postos(self):
        r = self.trazer(manejo(LUGAR, "lugar", passou(A, hora="09:10:00", lote_antes="Dois"), nome="Um"),
                        manejo(D0, "lugar", passou(A, hora="09:00:00", lote_antes=""), nome="Dois"))
        self.assertEqual((r["sem_efeito"], R.animal(self.db, 1)["lote"]), (0, "Um"))

    def test_troca_ruim_e_contada(self):
        for extra in ({"valor": "123"}, {"valor": A}, {"linha_do_bastao": linha(A)["linha_do_bastao"]}, {"feito_em": "ontem"}):
            item = {**self.troca(A, NOVO), "animais": [{**self.troca(A, NOVO)["animais"][0], **extra}]}
            self.assertEqual(self.trazer(item)["ignoradas"], 1, extra)
        self.assertEqual((M.listar(self.db), R.animal(self.db, 1)["chip"]), ([], A))

    def test_lote_do_campo_e_o_que_mudou_aqui_fica(self):
        self.trazer(manejo(LUGAR, "lugar", passou(A, lote_antes=""), nome="Compra", lote=LUGAR))
        self.assertEqual((R.animal(self.db, 1)["lote"], M.listar(self.db)[0]["lote"]), ("Compra", LUGAR))
        R.corrigir_animal(self.db, 1, lote="Daqui")
        r = self.trazer(manejo(D0, "lugar", passou(A, lote_antes="Compra"), nome="Outro"))
        self.assertEqual((r["sem_efeito"], R.animal(self.db, 1)["lote"]), (1, "Daqui"))

    def test_listas_vao_e_voltam(self):
        itens = [{"tipo": "vacina", "produto": "Raiva"}, {"tipo": "outro", "nome": "Brinco de mosca"}]
        def trazer(*listas):
            caminho = gravar(os.path.join(self.pasta, "v.json"), extra={"conjuntos": list(listas)})
            return self.pedir("app.trazer_do_celular", caminho=caminho)["ignoradas"]
        self.assertEqual(trazer({"chave": LUGAR, "nome": "Compra", "itens": itens}, {"chave": TROCA, "nome": "", "itens": [{"tipo": "vacina"}]},
                                {"chave": "x", "itens": itens}, "lixo"), 3)

        def ida():
            caminho = os.path.join(self.pasta, "i.json")
            celular.exportar_rebanho(self.db, caminho)
            with open(caminho, encoding="utf-8") as f:
                return json.loads(json.load(f)["conteudo"])
        self.assertEqual(ida()["conjuntos"], [{"chave": LUGAR, "nome": "Compra", "itens": itens}])
        trazer({"chave": LUGAR, "apagado": True})
        self.assertEqual((ida()["conjuntos"], ida()["conjuntos_apagados"]), ([], [LUGAR]))
        trazer({"chave": LUGAR, "nome": "Compra", "itens": itens})
        self.assertEqual(ida()["conjuntos"], [], "a que foi apagada não volta")

