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


class TestManejosDoCelular(ComPrograma):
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

    def pagina_celular(self):
        return self.app.paginas["celular"].dados()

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
        self.assertEqual(envelope["versao"], 4)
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
