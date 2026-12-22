"""O celular e o computador dizem coisas diferentes: o que é perguntado, o que não é, e o que cada escolha faz."""

import json
import os
import tempfile

import testes  # noqa: F401
from inventario import rebanho as R
from inventario.armazenamento import celular
from inventario.armazenamento import divergencias as D
from testes.test_celular import cadastro, gravar, linha, sessao
from testes.test_interface import ComPrograma

A, B, NOVO = "901025000111111", "901025000222222", "901025000333333"
ANTES, DEPOIS = "2026-12-19 08:00:00", "2026-12-21 08:00:00"
K1, K2, K3 = (c * 32 for c in "123")


class ComDiferencas(ComPrograma):
    def setUp(self):
        super().setUp()
        self.pasta = tempfile.mkdtemp()

    def trazer(self, *sessoes, cadastros=(), perfis=(), manejos=()):
        caminho = gravar(os.path.join(self.pasta, "v.json"), sessoes=sessoes, cadastros=cadastros,
                         extra={"perfis": list(perfis), "manejos": list(manejos)})
        r = self.pedir("app.trazer_do_celular", caminho=caminho)
        self.assertTrue(self.db.verificar_integridade()["ok"])
        return r

    def levar(self):
        caminho = os.path.join(self.pasta, "ida.json")
        celular.exportar_rebanho(self.db, caminho)
        with open(caminho, encoding="utf-8") as f:
            return json.loads(json.load(f)["conteudo"])

    def brinco(self, tag, status="ativo", quando=DEPOIS, **campos):
        self.db.salvar_brinco(tag, status=status, **campos)
        self.db.con.execute("UPDATE brincos SET atualizado_em=?, situacao_em=? WHERE tag=?", (quando, quando, tag))
        self.db.con.commit()

    def pergunta(self):
        if self.app.pagina != "diferencas":
            self.pedir("app.abrir", pagina="diferencas")
        return self.pagina()["pergunta"]

    def valores(self):
        return [l["valor"] for l in self.pergunta()["lados"]]

    def manter(self, lado):
        self.pedir("pagina.manter", id=self.pergunta()["id"], lado=lado)
        self.assertTrue(self.db.verificar_integridade()["ok"])


class TestSituacao(ComDiferencas):
    def test_a_pergunta_vem_com_tudo(self):
        self.brinco(A, "vendido")
        self.pedir("app.abrir", pagina="celular")
        self.trazer(sessao("entrada", linha(A), nome="Curral"))
        d = self.pagina()
        self.assertEqual((d["diferencas"], d["resposta"]["cor"], d["resposta"]["frase"]),
                         (1, "repetido", "Falta escolher 1 diferença"))
        p = self.pergunta()
        self.assertEqual((p["numero"], p["campo"], p["vez"], p["total"]), ("111111", "Situação do brinco", 1, 1))
        self.assertEqual([(l["lado"], l["valor"], l["quando"]) for l in p["lados"]],
                         [("computador", "Vendido", "última mudança em 21/12/2026 08:00"),
                          ("celular", "Em estoque", "lido em 20/12/2026 08:00, em “Curral”")])

    def test_manter_o_do_celular(self):
        self.brinco(A, "vendido")
        self.brinco(B)
        self.trazer(sessao("entrada", linha(A)), sessao("saida", linha(B, motivo="morto")))
        self.manter("celular")
        self.assertEqual((self.pergunta()["vez"], self.pergunta()["total"]), (2, 2))
        self.manter("celular")
        self.assertEqual((self.db.brinco(A)["status"], self.db.brinco(B)["status"]), ("ativo", "morto"))
        self.assertEqual((self.app.pagina, self.pagina()["resposta"]["cor"], self.pagina()["resposta"]["titulo"]), ("celular", "ok", "2 escolhas"))

    def test_manter_o_do_computador(self):
        self.brinco(A, "vendido")
        s = sessao("entrada", linha(A))
        self.trazer(s)
        self.manter("computador")
        self.assertEqual((self.db.brinco(A)["status"], self.db.brinco(A)["atualizado_em"]), ("vendido", DEPOIS))
        self.assertEqual(self.trazer(s)["divergencias"], 0)
        self.assertEqual(D.pendentes(self.db), [], "não pergunta de novo")

    def test_o_motivo_da_saida_tambem_e_perguntado(self):
        self.brinco(A, "vendido", ANTES)
        self.brinco(B, "vendido", ANTES)
        r = self.trazer(sessao("saida", linha(A, motivo="morto"), linha(B)))
        self.assertEqual((r["divergencias"], self.valores()), (1, ["Vendido", "Morto"]), "“removido” não diz nada de novo")

    def test_so_a_ultima_leitura_do_brinco_importa(self):
        self.brinco(A, "vendido")
        r = self.trazer(sessao("entrada", linha(A)), sessao("saida", linha(A, "09:00:00", motivo="vendido"), inicio="2026-12-20 09:00:00"))
        self.assertEqual((r["divergencias"], D.pendentes(self.db)), (0, []))

    def test_brinco_que_foi_para_um_animal_deixa_de_ser_pergunta(self):
        self.brinco(A)
        self.trazer(sessao("saida", linha(A, motivo="perdido")))
        self.assertEqual(self.levar()["divergencias"], 1)
        R.identificar_animal(self.db, R.salvar_fazenda(self.db, "Boa Vista"), chip=A)
        self.assertEqual((self.levar()["divergencias"], self.pergunta()), (0, None))

    def test_mudou_aqui_depois_da_troca(self):
        self.brinco(A)
        self.trazer(sessao("saida", linha(A, motivo="perdido")))
        self.db.salvar_brinco(A, status="morto")
        self.assertEqual(self.valores(), ["Morto", "Perdido"])


class TestInformacoes(ComDiferencas):
    def setUp(self):
        super().setUp()
        self.brinco(A, descricao="Mimosa", local="Sede")

    def campos(self, *nomes):
        b = self.db.brinco(A)
        return tuple(b[n] for n in nomes)

    def test_so_pergunta_o_que_mudou_dos_dois_lados(self):
        self.db.salvar_brinco(A, local="Pasto 1")
        r = self.trazer(cadastros=[cadastro(A, chave=K1, descricao="Estrela", local="Pasto 2", antes={"descricao": "Mimosa", "local": "Sede"})])
        self.assertEqual((r["divergencias"], self.campos("descricao", "local")), (1, ("Estrela", "Pasto 1")))
        self.assertEqual((self.pergunta()["campo"], self.valores()), ("Local", ["Pasto 1", "Pasto 2"]))
        ida = self.levar()
        self.assertEqual((ida["edicoes_recebidas"], ida["divergencias"]), ([K1], 1))
        self.manter("celular")
        self.assertEqual((self.campos("local"), self.levar()["divergencias"]), (("Pasto 2",), 0))

    def test_a_mesma_edicao_nao_volta(self):
        c = cadastro(A, chave=K1, local="Pasto 2", antes={"local": "Outro"})
        self.trazer(cadastros=[c])
        self.manter("computador")
        self.assertEqual(self.trazer(cadastros=[c])["divergencias"], 0)
        self.assertEqual((self.campos("local"), D.pendentes(self.db)), (("Sede",), []))

    def test_edicao_nova_toma_o_lugar_da_pergunta(self):
        self.trazer(cadastros=[cadastro(A, chave=K1, local="Pasto 2", antes={"local": "Outro"})])
        self.trazer(cadastros=[cadastro(A, chave=K2, local="Pasto 3", antes={"local": "Outro"})])
        self.assertEqual((len(D.pendentes(self.db)), self.valores()), (1, ["Sede", "Pasto 3"]))

    def test_o_que_o_proprio_celular_mandou_antes_nao_e_diferenca(self):
        """O arquivo de ida não voltou ao celular, e ele editou de novo: "antes" ainda é o valor antigo."""
        self.trazer(cadastros=[cadastro(A, chave=K1, local="Pasto 2", antes={"local": "Sede"})])
        r = self.trazer(cadastros=[cadastro(A, chave=K2, local="Pasto 3", antes={"local": "Sede"})])
        self.assertEqual((r["divergencias"], self.campos("local")), (0, ("Pasto 3",)))
        self.db.salvar_brinco(A, local="Curral")
        self.assertEqual(self.trazer(cadastros=[cadastro(A, chave=K3, local="Pasto 4", antes={"local": "Sede"})])["divergencias"], 1)

    def test_o_que_este_arquivo_mudou_nao_e_diferenca(self):
        self.brinco(A, "removido", ANTES, local="Sede")
        r = self.trazer(sessao("entrada", linha(A, local="Curral"), linha(NOVO, local="Curral")),
                        cadastros=[cadastro(A, chave=K1, local="Pasto 2", antes={"local": "Sede"}),
                                   cadastro(NOVO, chave=K2, local="Pasto 2", antes={"local": ""})])
        self.assertEqual((r["divergencias"], self.campos("local"), self.db.brinco(NOVO)["local"]), (0, ("Pasto 2",), "Pasto 2"))

    def test_brinco_que_nao_existe_aqui_fica_no_celular(self):
        self.trazer(cadastros=[cadastro(NOVO, chave=K1, local="X", antes={"local": ""})])
        self.assertEqual(self.levar()["edicoes_recebidas"], [])

    def test_corrigir_so_a_maiuscula_no_celular(self):
        self.trazer(cadastros=[cadastro(A, chave=K1, descricao="MIMOSA", antes={"descricao": "Mimosa"})])
        self.assertEqual(self.campos("descricao"), ("MIMOSA",))

    def test_deixar_para_depois(self):
        self.brinco(B, local="Sede")
        self.trazer(cadastros=[cadastro(t, chave=k, local="Pasto", antes={"local": "Outro"}) for t, k in ((A, K1), (B, K2))])
        self.pedir("pagina.deixar_para_depois", id=self.pergunta()["id"])
        self.assertEqual((self.pergunta()["numero"], self.pergunta()["vez"]), ("222222", 2))
        self.manter("computador")
        d = self.pagina()
        self.assertEqual((self.app.pagina, d["diferencas"], d["resposta"]["cor"], d["resposta"]["titulo"]), ("celular", 1, "repetido", "1 diferença"))
        self.pedir("app.abrir", pagina="brincos")
        self.pedir("app.abrir", pagina="celular")
        self.assertEqual(self.pagina()["resposta"]["titulo"], "1 diferença", "continua lembrando")

    def test_clique_repetido_nao_responde_outra(self):
        self.trazer(cadastros=[cadastro(A, chave=K1, local="Pasto", descricao="Outra", antes={"local": "x", "descricao": "x"})])
        primeira = self.pergunta()["id"]
        for _ in range(2):
            self.pedir("pagina.manter", id=primeira, lado="computador")
        self.assertEqual(len(D.pendentes(self.db)), 1)


class TestPerfil(ComDiferencas):
    def setUp(self):
        super().setUp()
        self.fazenda = R.salvar_fazenda(self.db, "Boa Vista")
        self.a = R.identificar_animal(self.db, self.fazenda, chip=A, visual="V-AMARELO-0123", marca_fogo="J7", categoria="Vaca", raca="Nelore")["animal_id"]

    def perfil(self, chave=K1, **campos):
        return {"chip": A, "visual": "V-AMARELO-0123", "marca_fogo": "J7", "alterado_em": "2026-12-20 09:00:00", "chave": chave, **campos}

    def test_o_que_so_mudou_no_celular_entra(self):
        r = self.trazer(perfis=[self.perfil(raca="Angus", antes={"raca": "Nelore"})])
        self.assertEqual((r["perfis"], r["divergencias"], R.animal(self.db, self.a)["raca"]), (1, 0, "Angus"))

    def test_categoria_e_sexo_sao_uma_pergunta_so(self):
        r = self.trazer(perfis=[self.perfil(categoria="Touro", sexo="M", antes={"categoria": "Novilha", "sexo": "F"})])
        self.assertEqual((r["divergencias"], r["sem_efeito"], self.valores()), (1, 0, ["Vaca", "Touro"]))
        self.assertEqual(self.pergunta()["detalhe"], "animal nº 1, Boa Vista")
        self.manter("celular")
        a = R.animal(self.db, self.a)
        self.assertEqual((a["categoria"], a["sexo"]), ("Touro", "M"))
        self.assertIn("“Vaca” → “Touro”", R.linha_do_tempo(self.db, self.a)[0]["descricao"])

    def test_marca_de_fogo_corrigida_nos_dois_lados(self):
        R.identificar_animal(self.db, self.fazenda, marca_fogo="J9")
        self.trazer(perfis=[self.perfil(marca_fogo="J9", antes={"marca_fogo": "J1"})])
        with self.assertRaisesRegex(ValueError, "já está no animal nº 2.*Nada mudou"):
            self.manter("celular")                      # as regras daqui continuam valendo
        self.assertEqual(self.valores(), ["J7", "J9"], "a pergunta continua")
        self.manter("computador")

    def test_marca_so_corrigida_no_celular_acha_o_animal_pela_antiga(self):
        so_marca = R.identificar_animal(self.db, self.fazenda, marca_fogo="K1")["animal_id"]
        self.trazer(perfis=[{"marca_fogo": "K2", "alterado_em": DEPOIS, "chave": K1, "antes": {"marca_fogo": "K1"}}])
        self.assertEqual(R.animal(self.db, so_marca)["marca_fogo"], "K2")

    def test_numero_do_brinco(self):
        self.trazer(perfis=[self.perfil(visual="V-AMARELO-0132", antes={"visual": "V-AMARELO-0999"})])
        self.assertEqual(self.valores(), ["Amarelo nº 0123", "Amarelo nº 0132"])
        self.manter("celular")
        self.assertEqual(R.animal(self.db, self.a)["visual"], "V-AMARELO-0132")
        self.assertEqual(self.db.brinco("V-AMARELO-0123")["status"], "removido")

    def test_animal_criado_no_mesmo_arquivo_entra_sem_pergunta(self):
        vacina = {"chave": K2, "tipo": "vacina", "produto": "Raiva", "fazenda": "Boa Vista", "data": "2026-12-20", "categoria": "Novilha",
                  "inicio": "2026-12-20 07:00:00", "fim": "2026-12-20 11:00:00", "animais": [{"chip": NOVO, "feito_em": "2026-12-20 08:00:00"}]}
        r = self.trazer(manejos=[vacina], perfis=[{"chip": NOVO, "categoria": "Vaca", "alterado_em": DEPOIS, "chave": K1, "antes": {"categoria": ""}}])
        self.assertEqual((r["divergencias"], R.animal_do_brinco(self.db, NOVO)["categoria"]), (0, "Vaca"))

    def test_animal_apagado_nao_passa_a_pergunta_para_o_proximo(self):
        feito = R.identificar_animal(self.db, self.fazenda, chip=B, raca="Nelore")
        self.trazer(perfis=[{"chip": B, "raca": "Angus", "alterado_em": DEPOIS, "chave": K1, "antes": {"raca": "Gir"}}])
        self.assertEqual(len(D.pendentes(self.db)), 1)
        R.desfazer_identificacao(self.db, feito)
        self.assertEqual(R.identificar_animal(self.db, self.fazenda, chip=NOVO, raca="Gir")["animal_id"], feito["animal_id"])
        self.assertEqual(D.pendentes(self.db), [])

    def test_animal_que_trocou_de_chip_nao_trava_a_troca(self):
        """A mesma edição chega duas vezes, e entre uma e outra o chip passou para outro animal."""
        p = {"chip": A, "raca": "Angus", "alterado_em": DEPOIS, "chave": K1, "antes": {"raca": "Nelore"}}
        self.trazer(perfis=[p])
        outro = R.identificar_animal(self.db, self.fazenda, chip=B, raca="Gir")["animal_id"]
        self.db.con.execute("UPDATE animal_brincos SET animal_id=? WHERE tag=?", (outro, A))
        self.db.con.execute("UPDATE animal_brincos SET retirado_em=? WHERE tag=?", (DEPOIS, B))
        self.db.con.execute("UPDATE brincos SET status='removido' WHERE tag=?", (B,))
        self.db.con.commit()
        self.assertEqual(self.trazer(perfis=[p])["perfis"], 0)
        self.assertEqual(R.animal(self.db, outro)["raca"], "Gir")

    def test_o_que_as_regras_recusam_vira_pergunta_e_nao_se_perde(self):
        R.identificar_animal(self.db, self.fazenda, marca_fogo="J9")
        so_chip = R.identificar_animal(self.db, self.fazenda, chip=B)["animal_id"]
        r = self.trazer(perfis=[{"chip": B, "marca_fogo": "J9", "raca": "Angus", "alterado_em": DEPOIS, "chave": K1,
                                 "antes": {"marca_fogo": "", "raca": ""}}])
        self.assertEqual((r["divergencias"], r["sem_efeito"], self.valores()), (1, 0, ["Vazio", "J9"]))
        self.assertEqual(R.animal(self.db, so_chip)["raca"], "Angus", "o resto entra")
        with self.assertRaisesRegex(ValueError, "já está no animal"):
            self.manter("celular")
        self.manter("computador")
