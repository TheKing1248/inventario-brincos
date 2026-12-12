"""Regras do módulo Rebanho: animais, fazendas, brincos aplicados e linha do tempo."""

import os
import sqlite3
import tempfile
import unittest

import testes  # noqa: F401
from inventario import estoque as E
from inventario import rebanho as R
from inventario import relatorios
from inventario.armazenamento.banco import Banco

CHIP = "901025000000001"
VISUAL = "V-AMARELO-R08"


class TestRebanho(unittest.TestCase):
    def setUp(self):
        self.db = Banco(os.path.join(tempfile.mkdtemp(), "t.db"))
        self.boa_vista = R.salvar_fazenda(self.db, "Boa Vista", "Rio Verde")
        self.santa_rita = R.salvar_fazenda(self.db, "Santa Rita")
        for tag in (CHIP, VISUAL):
            self.db.salvar_brinco(tag, status="ativo")

    def tearDown(self):
        self.db.fechar()

    def identificar(self, **extra):
        dados = dict(chip=CHIP, visual=VISUAL, marca_fogo="47", sexo="f", raca="Nelore", categoria="Novilha")
        dados.update(extra)
        return R.identificar_animal(self.db, self.boa_vista, **dados)

    def test_fazendas(self):
        self.assertEqual([f["nome"] for f in R.listar_fazendas(self.db)], ["Boa Vista", "Santa Rita"])
        with self.assertRaises(R.ErroRebanho):
            R.salvar_fazenda(self.db, "boa vista")          # mesmo nome, outra caixa
        with self.assertRaises(R.ErroRebanho):
            R.salvar_fazenda(self.db, "  ")
        R.salvar_fazenda(self.db, "Boa Vista II", fazenda_id=self.boa_vista)
        self.assertEqual(R.fazenda(self.db, self.boa_vista)["nome"], "Boa Vista II")

    def test_identificar_da_saida_nos_brincos_e_cria_a_linha_do_tempo(self):
        feito = self.identificar()
        a = R.animal(self.db, feito["animal_id"])
        self.assertEqual((a["chip"], a["visual"], a["marca_fogo"], a["sexo"], a["fazenda"]),
                         (CHIP, VISUAL, "47", "F", "Boa Vista"))
        self.assertEqual(self.db.brinco(CHIP)["status"], E.APLICADO_NO_ANIMAL)
        self.assertEqual(self.db.em_estoque(), 0, "os dois brincos saíram do estoque")
        self.assertEqual(R.animal_do_brinco(self.db, VISUAL)["id"], a["id"])
        tipos = [e["tipo"] for e in R.linha_do_tempo(self.db, a["id"])]
        self.assertEqual(sorted(tipos), [R.ENTRADA, R.IDENTIFICACAO])
        self.assertTrue(self.db.verificar_integridade()["ok"])
        self.assertEqual(R.contar(self.db), (1, 1))

    def test_identificar_recusa_o_que_nao_pode(self):
        with self.assertRaises(R.ErroRebanho):              # sem nenhuma identificação
            R.identificar_animal(self.db, self.boa_vista, sexo="M")
        with self.assertRaises(R.ErroRebanho):              # sem fazenda
            R.identificar_animal(self.db, None, chip=CHIP)
        self.db.salvar_brinco(CHIP, status="vendido")
        with self.assertRaises(R.ErroRebanho) as erro:      # brinco fora do estoque por outro motivo
            self.identificar()
        self.assertIn("vendido", str(erro.exception))
        self.assertEqual(R.contar(self.db), (0, 0), "nada foi gravado pela metade")
        self.assertEqual(self.db.brinco(VISUAL)["status"], "ativo")
        self.db.salvar_brinco(CHIP, status="ativo")
        self.identificar()
        with self.assertRaises(R.ErroRebanho) as erro:      # o mesmo brinco em outro animal
            R.identificar_animal(self.db, self.boa_vista, chip=CHIP)
        self.assertIn("já está no animal nº 1", str(erro.exception))

    def test_brinco_fora_do_cadastro_e_cadastrado_na_hora_e_so_marca_de_fogo_basta(self):
        feito = R.identificar_animal(self.db, self.boa_vista, chip="901025000000099")
        self.assertEqual(feito["brincos"], [("901025000000099", "novo")])
        self.assertEqual(self.db.brinco("901025000000099")["status"], E.APLICADO_NO_ANIMAL)
        so_marca = R.identificar_animal(self.db, self.boa_vista, marca_fogo="12")
        self.assertEqual(so_marca["brincos"], [])
        self.assertTrue(self.db.verificar_integridade()["ok"])

    def test_desfazer_identificacao_devolve_os_brincos(self):
        feito = self.identificar()
        novo = R.identificar_animal(self.db, self.boa_vista, chip="901025000000099")
        R.desfazer_identificacao(self.db, novo)
        self.assertIsNone(self.db.brinco("901025000000099"), "brinco criado junto sai do cadastro")
        R.desfazer_identificacao(self.db, feito)
        self.assertEqual((self.db.brinco(CHIP)["status"], self.db.brinco(VISUAL)["status"]), ("ativo", "ativo"))
        self.assertEqual(R.contar(self.db), (0, 0))
        self.assertTrue(self.db.verificar_integridade()["ok"])
        feito = self.identificar()
        R.transferir(self.db, feito["animal_id"], self.santa_rita)
        with self.assertRaises(R.ErroRebanho):              # com histórico, não se apaga mais
            R.desfazer_identificacao(self.db, feito)

    def test_transferencia_guarda_por_onde_o_animal_passou(self):
        aid = self.identificar(pasto="Pasto 1")["animal_id"]
        self.assertIsNone(R.transferir(self.db, aid, self.boa_vista), "já está lá: não cria evento")
        ev1 = R.transferir(self.db, aid, self.santa_rita, "Mangueiro")
        ev2 = R.transferir(self.db, aid, self.boa_vista)
        a = R.animal(self.db, aid)
        self.assertEqual((a["fazenda"], a["pasto"]), ("Boa Vista", ""))
        passagens = R.fazendas_por_onde_passou(self.db, aid)
        self.assertEqual([p["fazenda"] for p in passagens], ["Boa Vista", "Santa Rita", "Boa Vista"])
        self.assertIsNone(passagens[0]["ate"])
        self.assertEqual(passagens[1]["pasto"], "Mangueiro")
        self.assertEqual(passagens[2]["ate"], passagens[1]["desde"])
        textos = [R.descrever_evento(e) for e in R.linha_do_tempo(self.db, aid) if e["tipo"] == R.TRANSFERENCIA]
        self.assertIn("Boa Vista → Santa Rita (pasto Mangueiro)", textos)
        self.assertTrue(self.db.verificar_integridade()["ok"])

        with self.assertRaises(R.ErroRebanho):              # só a última transferência pode ser desfeita
            R.desfazer_transferencia(self.db, ev1)
        R.desfazer_transferencia(self.db, ev2)
        a = R.animal(self.db, aid)
        self.assertEqual((a["fazenda"], a["pasto"]), ("Santa Rita", "Mangueiro"))
        self.assertTrue(self.db.verificar_integridade()["ok"])

    def test_correcao_da_ficha_fica_anotada(self):
        aid = self.identificar()["animal_id"]
        self.assertEqual(R.corrigir_animal(self.db, aid, raca="Nelore", sexo="F"), [], "nada mudou")
        self.assertEqual(R.corrigir_animal(self.db, aid, raca="Angus", nome="Mimosa"), ["nome", "raca"])
        self.assertEqual(R.animal(self.db, aid)["raca"], "Angus")
        ultimo = R.linha_do_tempo(self.db, aid)[0]
        self.assertEqual(ultimo["tipo"], R.CORRECAO)
        self.assertIn("raça: “Nelore” → “Angus”", ultimo["descricao"])
        so_marca = R.identificar_animal(self.db, self.boa_vista, marca_fogo="12")["animal_id"]
        with self.assertRaises(R.ErroRebanho):              # não pode ficar sem identificação nenhuma
            R.corrigir_animal(self.db, so_marca, marca_fogo="")

    def test_busca(self):
        self.identificar()
        R.identificar_animal(self.db, self.santa_rita, marca_fogo="88", raca="Angus", lote="L2")
        busca = lambda *a, **k: [x["id"] for x in R.buscar_animais(self.db, *a, **k)]
        self.assertEqual(busca(), [2, 1])
        self.assertEqual(busca("r08"), [1])                 # número do brinco
        self.assertEqual(busca("0000001"), [1])             # parte do chip
        self.assertEqual(busca("88"), [2])                  # marca de fogo
        self.assertEqual(busca("angus"), [2])
        self.assertEqual(busca(fazenda_id=self.santa_rita), [2])
        self.assertEqual(busca("nada disso"), [])
        self.assertEqual(R.valores_usados(self.db, "raca"), ["Angus", "Nelore"])

    def test_estoque_nao_mexe_em_brinco_que_esta_num_animal(self):
        aid = self.identificar()["animal_id"]
        sessao = self.db.nova_sessao("Entrada", modo="entrada")
        self.assertEqual(E.processar_leitura(self.db, sessao, CHIP, "entrada")[0], E.NO_ANIMAL)
        self.db.fechar_sessao(sessao)
        sessao = self.db.nova_sessao("Saída", modo="saida")
        self.assertEqual(E.processar_leitura(self.db, sessao, VISUAL, "saida")[0], E.NO_ANIMAL)
        E.definir_situacao(self.db, [CHIP, VISUAL], "ativo")
        self.assertEqual(self.db.brinco(CHIP)["status"], E.APLICADO_NO_ANIMAL)
        self.assertEqual(R.animal(self.db, aid)["chip"], CHIP)
        self.assertTrue(self.db.verificar_integridade()["ok"])

    def test_cadastro_do_estoque_nao_exclui_nem_muda_brinco_aplicado(self):
        self.identificar()
        self.db.salvar_brinco("901025000000050", status="ativo")
        self.assertEqual(self.db.excluir_brincos([CHIP, VISUAL, "901025000000050"]), 1, "só o livre é excluído")
        self.db.salvar_brinco(CHIP, status="vendido", lote="L9")       # ficha do brinco ou planilha importada
        b = self.db.brinco(CHIP)
        self.assertEqual((b["status"], b["lote"]), (E.APLICADO_NO_ANIMAL, "L9"), "o resto da ficha muda; a situação não")
        self.db.salvar_brinco("901025000000051", status=E.APLICADO_NO_ANIMAL)   # "aplicado" vindo de fora
        self.assertEqual(self.db.brinco("901025000000051")["status"], "ativo")
        self.db.desfazer_leituras([], CHIP, None)                      # apagar uma leitura antiga dele
        self.assertIsNotNone(self.db.brinco(CHIP))
        self.assertTrue(self.db.verificar_integridade()["ok"])

    def test_achar_animais_pelo_que_foi_digitado(self):
        self.identificar()
        R.identificar_animal(self.db, self.boa_vista, visual="V-AZUL-R08", marca_fogo="b7")
        achar = lambda t: [a["id"] for a in R.achar_animais(self.db, t)]
        self.assertEqual(achar("901 025000000001"), [1])
        self.assertEqual(achar("r08"), [1, 2], "o mesmo número em duas cores")
        self.assertEqual(achar("47"), [1])
        self.assertEqual(achar("B7"), [2])
        self.assertEqual(achar("R0"), [], "só vale a identificação inteira")
        self.assertEqual(R.resumo(R.animal(self.db, 1)), "nº 1 · 901 025000000001 · Amarelo nº R08 · marca 47")

    def test_relatorio_geral_traz_o_rebanho(self):
        self.identificar()
        texto = relatorios.relatorio_geral(self.db)
        for trecho in ("Rebanho", "Animais por fazenda", "Boa Vista", "Amarelo nº R08", "aplicado"):
            self.assertIn(trecho, texto)

    def test_banco_da_versao_1_ganha_as_tabelas_e_uma_copia_de_seguranca(self):
        caminho = os.path.join(tempfile.mkdtemp(), "antigo.db")
        con = sqlite3.connect(caminho)                      # um banco só com o estoque, como na versão 1
        con.executescript("""CREATE TABLE brincos (id INTEGER PRIMARY KEY, tag TEXT UNIQUE NOT NULL,
            numero_visual TEXT DEFAULT '', descricao TEXT DEFAULT '', lote TEXT DEFAULT '', local TEXT DEFAULT '',
            status TEXT DEFAULT 'ativo', observacao TEXT DEFAULT '', criado_em TEXT, atualizado_em TEXT);
            INSERT INTO brincos (tag, status) VALUES ('901025000000001', 'ativo');""")
        con.commit()
        con.close()
        db = Banco(caminho)
        try:
            copia = caminho + ".antes-do-rebanho"
            self.assertTrue(os.path.exists(copia))
            antigas = {r[0] for r in sqlite3.connect(copia).execute("SELECT name FROM sqlite_master WHERE type='table'")}
            self.assertNotIn("animais", antigas, "a cópia é do banco como estava")
            self.assertEqual(db.em_estoque(), 1, "os brincos continuam lá")
            fazenda = R.salvar_fazenda(db, "Boa Vista")
            R.identificar_animal(db, fazenda, chip="901025000000001")
            self.assertTrue(db.verificar_integridade()["ok"])
        finally:
            db.fechar()
        momento = os.path.getmtime(copia)
        Banco(caminho).fechar()                             # abrir de novo não refaz a cópia
        self.assertEqual(os.path.getmtime(copia), momento)

    def test_integridade_acusa_vinculo_quebrado(self):
        aid = self.identificar()["animal_id"]
        self.db.con.execute("UPDATE brincos SET status='ativo' WHERE tag=?", (CHIP,))     # mexido por fora
        self.db.con.execute("UPDATE animais SET fazenda_id=? WHERE id=?", (self.santa_rita, aid))
        problemas = " | ".join(self.db.verificar_integridade()["consistencia"])
        self.assertIn("não constam como aplicados", problemas)
        self.assertIn("não bate com o último movimento", problemas)


if __name__ == "__main__":
    unittest.main()
