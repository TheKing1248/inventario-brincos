"""Defeitos achados na revisão geral de 22/12/2026 (docs/REVISAO_GERAL.md)."""

import json
import os
import queue
import shutil
import sqlite3
import stat
import sys
import tempfile
import unittest
from unittest import mock

import testes  # noqa: F401
from inventario import contagem as C
from inventario import estoque as E
from inventario import rebanho as R
from inventario import relatorios
from inventario.armazenamento import celular, integridade
from inventario.armazenamento.banco import Banco, substituir_por_backup
from inventario.armazenamento.planilhas import exportar_csv, importar_cadastro, ler_cadastro_csv
from inventario.bastao import conexao_ble
from inventario.bastao.protocolo import MontadorDeLinhas, extrair_tag
from testes.test_interface import ComPrograma

CHIP = "901025000000001"
OUTRO = "901025000000002"

ESQUEMA_1_6 = """
CREATE TABLE brincos (id INTEGER PRIMARY KEY, tag TEXT NOT NULL UNIQUE, numero_visual TEXT DEFAULT '',
    descricao TEXT DEFAULT '', lote TEXT DEFAULT '', local TEXT DEFAULT '', status TEXT DEFAULT 'ativo',
    observacao TEXT DEFAULT '', criado_em TEXT NOT NULL, atualizado_em TEXT NOT NULL);
CREATE TABLE sessoes (id INTEGER PRIMARY KEY, nome TEXT NOT NULL, local TEXT DEFAULT '', inicio TEXT NOT NULL, fim TEXT);
CREATE TABLE leituras (id INTEGER PRIMARY KEY, sessao_id INTEGER, tag TEXT NOT NULL, tipo_chip TEXT DEFAULT '',
    lido_em TEXT NOT NULL, bruto TEXT DEFAULT '', repetida INTEGER DEFAULT 0);
INSERT INTO brincos (tag, criado_em, atualizado_em) VALUES ('901025000000001', '2026-01-01 08:00:00', '2026-01-01 08:00:00');
"""


class ComBanco(unittest.TestCase):
    def setUp(self):
        self.pasta = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.pasta, True)
        self.db = Banco(self.caminho("inventario.db"))
        self.addCleanup(self.db.fechar)

    def caminho(self, nome):
        return os.path.join(self.pasta, nome)

    def antigo(self):
        con = sqlite3.connect(self.caminho("antigo.db"))
        con.executescript(ESQUEMA_1_6)
        con.close()
        return self.caminho("antigo.db")

    def horario(self, texto):
        for modulo in ("inventario.armazenamento.banco", "inventario.rebanho", "inventario.contagem",
                       "inventario.armazenamento.celular"):
            p = mock.patch(modulo + ".agora", return_value=texto)
            p.start()
            self.addCleanup(p.stop)


class TestBackup(ComBanco):
    def test_backup_de_versao_antiga_restaura(self):
        antigo = self.antigo()
        self.assertEqual(integridade.verificar_arquivo(antigo)["estrutura"], [])
        self.db.restaurar(antigo)
        self.assertEqual(self.db.brinco(CHIP)["tipo"], "eletronico")
        self.assertTrue(self.db.verificar_integridade()["ok"])
        self.db.fechar()
        substituir_por_backup(self.db.caminho, antigo)
        self.db = Banco(self.db.caminho)
        self.assertIsNotNone(self.db.brinco(CHIP))

    def test_arquivo_de_outro_programa_ou_vazio_e_recusado(self):
        self.db.salvar_brinco(CHIP)
        alheio, vazio = self.caminho("alheio.db"), self.caminho("vazio.db")
        con = sqlite3.connect(alheio)
        con.execute("CREATE TABLE fotos (id)")
        con.commit()
        con.close()
        open(vazio, "w").close()
        for arquivo in (alheio, vazio, self.caminho("nao_existe.db")):
            with self.assertRaises(RuntimeError):
                self.db.restaurar(arquivo)
            self.assertIsNotNone(self.db.brinco(CHIP))
        self.assertFalse(os.path.exists(self.caminho("nao_existe.db")))

    def test_banco_de_versao_mais_nova_nao_abre_nem_restaura(self):
        novo, _ = self.db.backup(self.caminho("bk"))
        con = sqlite3.connect(novo)
        con.execute("PRAGMA user_version=9999")
        con.close()
        with self.assertRaisesRegex(RuntimeError, "mais nova"):
            Banco(novo)
        with self.assertRaisesRegex(RuntimeError, "mais nova"):
            self.db.restaurar(novo)

    def test_o_proprio_banco_nao_serve_de_backup(self):
        self.db.salvar_brinco(CHIP)
        self.db.fechar()
        atalho = self.caminho("atalho.db")
        os.symlink(self.db.caminho, atalho)
        for origem in (self.db.caminho, atalho):
            with self.assertRaises(RuntimeError):
                substituir_por_backup(self.db.caminho, origem)
        self.db = Banco(self.db.caminho)
        self.assertIsNotNone(self.db.brinco(CHIP))

    def test_troca_que_falha_no_meio_deixa_o_banco_no_lugar(self):
        self.db.salvar_brinco(CHIP)
        bom, _ = self.db.backup(self.caminho("bk"))
        self.db.fechar()
        with mock.patch("inventario.armazenamento.banco._copiar_banco", side_effect=sqlite3.OperationalError("disk full")):
            with self.assertRaises(sqlite3.OperationalError):
                substituir_por_backup(self.db.caminho, bom)
        self.db = Banco(self.db.caminho)
        self.assertIsNotNone(self.db.brinco(CHIP))

    def test_backup_que_falha_no_meio_nao_deixa_arquivo(self):
        with mock.patch("inventario.armazenamento.banco._copiar_banco", side_effect=sqlite3.OperationalError("disk full")):
            with self.assertRaises(sqlite3.OperationalError):
                self.db.backup(self.caminho("bk"))
        self.assertEqual(os.listdir(self.caminho("bk")), [])

    def test_backup_abre_em_pasta_so_de_leitura(self):
        """O backup não pode sair em modo WAL: num pen drive protegido ele não abriria."""
        copia, _ = self.db.backup(self.caminho("bk"))
        with open(copia, "rb") as f:
            self.assertEqual(f.read(20)[18:20], b"\x01\x01")

    @unittest.skipIf(sys.platform == "win32", "o Windows não tem permissões 0600: lá vale a pasta do usuário")
    def test_banco_e_backup_so_para_o_dono(self):
        copia, _ = self.db.backup(self.caminho("bk"))
        for arquivo in (self.db.caminho, copia):
            self.assertEqual(stat.S_IMODE(os.stat(arquivo).st_mode), 0o600)

    def test_gravacao_que_falha_no_fim_e_desfeita(self):
        class Conexao:
            def __init__(self, con):
                self.con = con

            def __getattr__(self, nome):
                return getattr(self.con, nome)

            def commit(self):
                raise sqlite3.OperationalError("database or disk is full")
        real = self.db.con
        for gravar in (lambda: self.db.salvar_brinco(CHIP), lambda: E.processar_leitura(self.db, None, CHIP, "entrada")):
            self.db.con = Conexao(real)
            with self.assertRaises(sqlite3.OperationalError):
                gravar()
            self.db.con = real
            self.assertFalse(real.in_transaction)
            self.assertIsNone(self.db.brinco(CHIP))


class TestRestaurarNaTela(ComPrograma):
    def test_banco_com_defeito_restaura_e_guarda_os_arquivos(self):
        self.db.salvar_brinco(CHIP)
        self.db.inserir_temperatura(CHIP, 38.5)
        pasta = os.path.dirname(self.db.caminho)
        bom, _ = self.db.backup(os.path.join(pasta, "bk"))
        self.db.selar()
        raiz = self.db.con.execute("SELECT rootpage FROM sqlite_master WHERE name='temperaturas'").fetchone()[0]
        self.db.fechar()
        with open(self.db.caminho, "r+b") as f:
            f.seek((raiz - 1) * 4096)
            f.write(b"\xff" * 4096)
        self.app.db = Banco(self.db.caminho)
        self.addCleanup(self.app.db.fechar)
        self.assertTrue(self.app.db.verificar_integridade()["estrutura"])
        self.pedir("app.abrir_backup")
        self.na_janela("restaurar", caminho=bom)
        self.assertTrue(self.app.db.verificar_integridade()["ok"])
        self.assertEqual(self.app.db.ultima_temperatura(CHIP)[0], 38.5)
        self.assertTrue(os.listdir(os.path.join(pasta, "antes_de_restaurar")))

    def test_so_o_aparelho_do_bastao_conecta_sozinho(self):
        self.app.fila.put(("dispositivos", [("X", "iPhone de Heidi", -40, True)]))
        self.app.processar_fila()
        self.assertIsNone(self.app.config.get("endereco"))
        self.assertEqual(self.janela()["tipo"], "bastao")


class TestEstoque(ComBanco):
    def test_reler_na_sessao_reaberta_volta_a_ter_efeito(self):
        s = self.db.nova_sessao("e", modo="entrada")
        self.assertEqual(E.processar_leitura(self.db, s, CHIP, "entrada")[0], E.ADICIONADO)
        self.assertEqual(E.processar_leitura(self.db, s, CHIP, "entrada")[0], E.JA_LIDO)
        self.db.salvar_brinco(CHIP, status="vendido")
        resultado, brinco = E.processar_leitura(self.db, s, CHIP, "entrada")
        self.assertEqual((resultado, brinco["status"]), (E.READICIONADO, "ativo"))
        self.db.excluir_brinco(CHIP)
        self.assertEqual(E.processar_leitura(self.db, s, CHIP, "entrada")[0], E.ADICIONADO)
        self.assertEqual(E.processar_leitura(self.db, s, CHIP, "entrada")[0], E.JA_LIDO)
        self.assertEqual(self.db.leituras_sessao(s)[0]["resultado"], E.ADICIONADO)

    def test_busca_com_espaco_e_com_porcentagem(self):
        self.db.salvar_brinco(CHIP, descricao="Vaca Mimosa", lote="Lote 1")
        self.db.salvar_brinco(OUTRO, descricao="100% nelore")
        for texto, n in (("Lote 1", 1), ("vaca mimosa", 1), ("901 0250", 2), ("%", 1), ("_", 0)):
            self.assertEqual(len(self.db.listar_brincos(texto)), n, texto)

    def test_a_ultima_leitura_usa_indice(self):
        plano = " ".join(r[3] for r in self.db.con.execute("EXPLAIN QUERY PLAN SELECT MAX(lido_em) FROM leituras WHERE tag=?", (CHIP,)))
        self.assertIn("INDEX", plano)

    def test_brinco_de_animal_nao_e_excluido_sozinho(self):
        f = R.salvar_fazenda(self.db, "Boa Vista")
        R.identificar_animal(self.db, f, chip=CHIP)
        self.assertEqual(self.db.excluir_brincos([CHIP]), 0)
        with self.assertRaises(ValueError):
            self.db.excluir_brinco(CHIP)
        self.assertIsNotNone(self.db.brinco(CHIP))

    def test_apagar_leitura_nao_deixa_brinco_aplicado_sem_animal(self):
        f = R.salvar_fazenda(self.db, "Boa Vista")
        feito = R.identificar_animal(self.db, f, chip=CHIP)
        retrato = dict(self.db.brinco(CHIP))
        R.desfazer_identificacao(self.db, feito)
        self.db.salvar_brinco(CHIP)
        self.db.desfazer_leituras([], CHIP, retrato)
        self.assertTrue(self.db.verificar_integridade()["ok"])


class TestContagemERebanho(ComBanco):
    def setUp(self):
        super().setUp()
        self.fazenda = R.salvar_fazenda(self.db, "São José")

    def test_chip_identificado_durante_a_contagem_conta(self):
        for reler in (False, True):
            chip = OUTRO if reler else CHIP
            c = C.iniciar(self.db, self.fazenda)
            self.assertEqual(C.registrar_chip(self.db, c, chip)[0], C.SEM_ANIMAL)
            R.identificar_animal(self.db, self.fazenda, chip=chip)
            if reler:
                C.registrar_chip(self.db, c, chip)
            r = C.finalizar(self.db, c)
            self.assertEqual((r["contados"], r["sem_animal"]), (1, 0))
            self.assertEqual(r["contados"] + r["faltando"], r["esperados"])
        self.assertTrue(self.db.verificar_integridade()["ok"])

    def test_totais_fecham_se_o_animal_muda_com_a_contagem_aberta(self):
        a = R.identificar_animal(self.db, self.fazenda, chip=CHIP, lote="L2")["animal_id"]
        c = C.iniciar(self.db, self.fazenda, lote="L1")
        self.assertEqual(C.registrar_chip(self.db, c, CHIP)[0], C.OUTRO_LOTE)
        R.corrigir_animal(self.db, a, lote="L1")
        self.assertEqual(C.finalizar(self.db, c), {"esperados": 1, "contados": 1, "faltando": 0, "de_fora": 0, "sem_animal": 0})

    def test_animal_que_faltou_numa_contagem_nao_pode_ser_apagado(self):
        feito = R.identificar_animal(self.db, self.fazenda, chip=CHIP)
        c = C.iniciar(self.db, self.fazenda)
        C.finalizar(self.db, c)
        with self.assertRaises(R.ErroRebanho):
            R.desfazer_identificacao(self.db, feito)
        self.assertEqual(len(C.faltando(self.db, c)), 1)

    def test_desfazer_duas_vezes_e_recusado(self):
        feito = R.identificar_animal(self.db, self.fazenda, chip=CHIP)
        R.desfazer_identificacao(self.db, feito)
        with self.assertRaises(R.ErroRebanho):
            R.desfazer_identificacao(self.db, feito)

    def test_item_de_animal_inexistente_e_acusado(self):
        c = C.iniciar(self.db, self.fazenda)
        self.db.con.execute("INSERT INTO contagem_itens (contagem_id, animal_id, lido_em, resultado) VALUES (?, 99, 'x', 'contado')", (c,))
        self.assertFalse(self.db.verificar_integridade()["ok"])

    def test_marca_de_fogo_como_foi_escrita(self):
        for marca in ("JB 12", "J-7", "Çz 9"):
            R.identificar_animal(self.db, self.fazenda, marca_fogo=marca)
            for digitado in (marca, marca.lower(), marca.replace(" ", "")):
                self.assertEqual([a["marca_fogo"] for a in R.achar_animais(self.db, digitado)], [marca], digitado)
        R.identificar_animal(self.db, self.fazenda, visual="V-AMARELO-123")
        self.assertEqual(R.achar_animais(self.db, "%"), [])
        self.assertEqual(R.buscar_animais(self.db, "%"), [])

    def test_fazenda_repetida_com_acento(self):
        with self.assertRaises(R.ErroRebanho):
            R.salvar_fazenda(self.db, "SÃO JOSÉ")

    def test_relogio_que_volta_nao_vira_inconsistencia(self):
        outra = R.salvar_fazenda(self.db, "Outra")
        self.horario("2026-12-22 10:00:00")
        a = R.identificar_animal(self.db, self.fazenda, chip=CHIP)["animal_id"]
        self.horario("2026-12-22 09:30:00")
        e = R.transferir(self.db, a, outra)
        self.assertTrue(self.db.verificar_integridade()["ok"])
        self.assertEqual(R.fazendas_por_onde_passou(self.db, a)[0]["fazenda"], "Outra")
        R.desfazer_transferencia(self.db, e)
        self.assertEqual(R.animal(self.db, a)["fazenda_id"], self.fazenda)


class TestPlanilha(ComBanco):
    def arquivo(self, texto, codificacao="utf-8"):
        with open(self.caminho("p.csv"), "wb") as f:
            f.write(texto.encode(codificacao))
        return self.caminho("p.csv")

    def test_acentos_do_excel(self):
        regs, _ = ler_cadastro_csv(self.arquivo(f"Chip;Número;Lote\n{CHIP};7;Março\n", "cp1252"))
        self.assertEqual(regs, [(CHIP, {"numero_visual": "7", "lote": "Março"})])

    def test_celula_vazia_nao_apaga(self):
        self.db.salvar_brinco(CHIP, descricao="Mimosa", local="Curral")
        importar_cadastro(self.db, self.arquivo(f"Chip;Lote;Descrição;Local\n{CHIP};L2;;\n"))
        b = self.db.brinco(CHIP)
        self.assertEqual((b["lote"], b["descricao"], b["local"]), ("L2", "Mimosa", "Curral"))

    def test_ida_e_volta_nao_muda_o_texto(self):
        exportar_csv(self.caminho("p.csv"), ["tag", "observacao"], [(CHIP, "-5 kg")])
        self.assertEqual(ler_cadastro_csv(self.caminho("p.csv"))[0], [(CHIP, {"observacao": "-5 kg"})])

    def test_brinco_de_animal_nao_entra_no_estoque(self):
        self.assertEqual(importar_cadastro(self.db, self.arquivo(f"tag;status\n{CHIP};aplicado\n{OUTRO};ativo\n")), (1, 1))
        self.assertIsNone(self.db.brinco(CHIP))
        self.assertEqual(self.db.em_estoque(), 1)

    def test_so_brincos_numerados(self):
        for cabecalho in ("Número;Cor", "Número do brinco;Cor", "Brinco;Cor"):
            regs, ignorados = ler_cadastro_csv(self.arquivo(f"{cabecalho}\n0123;Amarelo\n7;azul\n"))
            self.assertEqual(([t for t, _ in regs], ignorados), (["V-AMARELO-0123", "V-AZUL-7"], 0), cabecalho)

    def test_algarismos_de_outro_alfabeto_nao_sao_chip(self):
        self.assertIsNone(extrair_tag("٩٠١٠٢٥٠٠٠٠٠٠٠٠١"))


class TestCelular(ComBanco):
    def importar(self, sessoes):
        with open(self.caminho("c.json"), "w", encoding="utf-8") as f:
            json.dump(celular.embalar(celular.FORMATO_VOLTA, {"sessoes": sessoes, "cadastros": [], "contagens": []}), f)
        return celular.importar(self.db, self.caminho("c.json"))

    def test_editar_a_descricao_aqui_nao_anula_a_saida_do_campo(self):
        self.horario("2026-12-22 08:00:00")
        self.db.salvar_brinco(CHIP)
        self.horario("2026-12-22 15:00:00")
        self.db.salvar_brinco(CHIP, descricao="corrigida depois")
        self.horario("2026-12-22 16:00:00")
        saida = {"modo": "saida", "nome": "", "inicio": "2026-12-22 14:00:00", "fim": "2026-12-22 14:10:00",
                 "leituras": [{"tag": CHIP, "lido_em": "2026-12-22 14:00:00", "motivo": "vendido"}]}
        self.assertEqual(self.importar([saida])["sem_efeito"], 0)
        self.assertEqual(self.db.brinco(CHIP)["status"], "vendido")

    def test_mudanca_de_situacao_aqui_continua_valendo(self):
        self.horario("2026-12-22 08:00:00")
        self.db.salvar_brinco(CHIP, status="vendido")
        self.horario("2026-12-22 15:00:00")
        self.db.salvar_brinco(CHIP, status="ativo")
        self.horario("2026-12-22 16:00:00")
        saida = {"modo": "saida", "nome": "", "inicio": "2026-12-22 14:00:00", "fim": "2026-12-22 14:10:00",
                 "leituras": [{"tag": CHIP, "lido_em": "2026-12-22 14:00:00", "motivo": "vendido"}]}
        self.assertEqual(self.importar([saida])["divergencias"], 1)
        self.assertEqual(self.db.brinco(CHIP)["status"], "ativo")

    def test_arquivo_enorme_e_recusado_sem_ser_lido(self):
        with open(self.caminho("g.json"), "wb") as f:
            f.truncate(celular.LIMITE + 1)
        with self.assertRaisesRegex(celular.ErroCelular, "grande demais"):
            celular.importar(self.db, self.caminho("g.json"))


class TestBastao(unittest.TestCase):
    def test_aparelho_que_nunca_termina_a_linha_nao_enche_a_memoria(self):
        m = MontadorDeLinhas()
        for _ in range(100):
            m.receber(b"x" * 1000)
        self.assertLessEqual(len(m.resto), 1024)
        self.assertEqual(m.receber(b"\rUFDXB\r")[-1], "UFDXB")

    def test_desconectar_na_espera_entre_tentativas_avisa_a_tela(self):
        fila = queue.Queue()

        async def falha(*_a, **_k):
            raise OSError("Bluetooth desligado")
        with mock.patch.object(conexao_ble.BleakScanner, "find_device_by_address", falha):
            leitor = conexao_ble.LeitorBLE(fila)
            self.addCleanup(leitor.encerrar)
            leitor.conectar("AA")
            while fila.get(timeout=5)[1] != "erro":
                pass
            leitor.desconectar()
            self.assertEqual(fila.get(timeout=1.5)[:2], ("status", "desconectado"))


class TestRelatorio(unittest.TestCase):
    def test_dois_no_mesmo_segundo_nao_se_sobrescrevem(self):
        pasta = tempfile.mkdtemp()
        self.assertEqual(len({relatorios.salvar(str(i), pasta, "r") for i in range(3)}), 3)
        self.assertEqual(len(os.listdir(pasta)), 3)


if __name__ == "__main__":
    unittest.main()
