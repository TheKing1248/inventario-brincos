import json
import os
import sys
import tempfile
import unittest
from unittest import mock

import testes  # noqa: F401  (pasta de dados temporária)
from inventario import contagem as C
from inventario import rebanho as R
from inventario.armazenamento import celular
from inventario.armazenamento.banco import Banco
from inventario.armazenamento.planilhas import importar_cadastro
from inventario.bastao.protocolo import calcular_codigo
from testes.test_interface import ComPrograma


def linha(tag, hora="08:00:00", bruto=None, **extra):
    """Uma leitura, como o aplicativo manda."""
    if bruto is None and not tag.startswith("V-"):
        texto = f"UFDXB    {tag[:3]} {tag[3:]}*"
        bruto = texto + calcular_codigo(texto)
    return {"tag": tag, "lido_em": f"2026-12-20 {hora}" if len(hora) == 8 else hora, "tipo_chip": "FDXB",
            "linha_do_bastao": bruto or "", **extra}


def sessao(modo, *leituras, inicio="2026-12-20 08:00:00", **extra):
    return {"modo": modo, "inicio": inicio, "fim": "2026-12-20 12:00:00", "leituras": list(leituras), **extra}


def cadastro(tag, alterado="2026-12-20 09:00:00", **campos):
    return {"tag": tag, "alterado_em": alterado, **campos}


def gravar(caminho, contagens=(), sessoes=(), cadastros=(), extra=None, **mudancas):
    """Um arquivo como o do aplicativo. `mudancas` troca campos do envelope depois da conta."""
    envelope = celular.embalar(celular.FORMATO_VOLTA, {
        "sessoes": list(sessoes), "cadastros": list(cadastros), "contagens": list(contagens), **(extra or {})})
    with open(caminho, "w", encoding="utf-8") as f:
        json.dump({**envelope, **mudancas}, f, ensure_ascii=False)
    return caminho


class TestSessoesDoCelular(unittest.TestCase):
    """O celular manda o que leu; quem decide o que muda no estoque é este banco."""
    A, B, NUMERADO = "901025000111111", "901025000222222", "V-AMARELO-0123"
    ANTES, DEPOIS = "2026-12-19 08:00:00", "2026-12-21 08:00:00"

    def setUp(self):
        self.pasta = tempfile.mkdtemp()
        self.db = Banco(os.path.join(self.pasta, "c.db"))

    def importar(self, *sessoes, cadastros=()):
        r = celular.importar(self.db, gravar(os.path.join(self.pasta, "bastao.json"), sessoes=sessoes, cadastros=cadastros))
        self.assertTrue(self.db.verificar_integridade()["ok"])
        return r

    def no_estoque(self, tag, status, quando, **campos):
        self.db.salvar_brinco(tag, status=status, **campos)
        self.db.con.execute("UPDATE brincos SET atualizado_em=? WHERE tag=?", (quando, tag))
        self.db.con.commit()

    def status(self, tag):
        b = self.db.brinco(tag)
        return b and b["status"]

    def resultados(self):
        return [l["resultado"] for l in self.db.con.execute("SELECT resultado FROM leituras ORDER BY id")]

    def test_entrada(self):
        self.no_estoque(self.B, "removido", self.ANTES)
        r = self.importar(sessao("entrada", linha(self.A, lote="L1", local="Curral"), linha(self.B, "08:05:00"),
                                 linha(self.NUMERADO, "08:06:00"), nome="Compra"))
        self.assertEqual(r, {"brincos": 3, "sessoes": 1, "contagens": 0, "animais": 0, "manejos": 0,
                             "perfis": 0, "pontos": 0, "vendas": 0, "pesagens": 0, "sem_efeito": 0, "divergencias": 0, "ignoradas": 0})
        self.assertEqual(self.resultados(), ["adicionado", "readicionado", "adicionado"])
        a = self.db.brinco(self.A)
        self.assertEqual((a["status"], a["lote"], a["local"], a["atualizado_em"]), ("ativo", "L1", "Curral", "2026-12-20 08:00:00"))
        self.assertEqual(self.db.brinco(self.NUMERADO)["cor"], "Amarelo")
        s, = self.db.listar_sessoes()
        self.assertEqual((s["nome"], s["modo"], s["inicio"], s["fim"]),
                         ("Celular: Compra", "entrada", "2026-12-20 08:00:00", "2026-12-20 12:00:00"))

    def test_saida(self):
        self.no_estoque(self.A, "ativo", self.ANTES)
        r = self.importar(sessao("saida", linha(self.A, motivo="vendido"), linha(self.B, "08:01:00", motivo="vendido")))
        self.assertEqual((self.status(self.A), self.status(self.B)), ("vendido", None))
        self.assertEqual((self.resultados(), r["sem_efeito"]), (["removido", "nao_cadastrado"], 1))
        self.assertEqual(self.db.listar_sessoes()[0]["nome"], "Celular: Saída")

    def test_conferencia_nao_muda_nada(self):
        self.no_estoque(self.A, "vendido", self.ANTES)
        r = self.importar(sessao("conferencia", linha(self.A), linha(self.B)))
        self.assertEqual((self.resultados(), self.status(self.A), self.status(self.B), r["sem_efeito"]),
                         (["inativo", "nao_cadastrado"], "vendido", None, 0))

    def test_o_que_mudou_aqui_depois_da_leitura_espera_a_escolha(self):
        self.no_estoque(self.A, "vendido", self.DEPOIS)
        self.no_estoque(self.B, "ativo", self.DEPOIS)
        r = self.importar(sessao("entrada", linha(self.A)), sessao("saida", linha(self.B)))
        self.assertEqual((self.status(self.A), self.status(self.B), r["sem_efeito"], r["divergencias"]), ("vendido", "ativo", 0, 2))

    def test_leituras_de_sessoes_diferentes_na_ordem_do_campo(self):
        """Entrou às 8h, saiu às 9h e voltou às 10h, com as sessões fora de ordem no arquivo."""
        self.importar(sessao("saida", linha(self.A, "09:00:00", motivo="perdido"), inicio="2026-12-20 09:00:00"),
                      sessao("entrada", linha(self.A, "08:00:00")),
                      sessao("entrada", linha(self.A, "10:00:00"), inicio="2026-12-20 10:00:00"))
        self.assertEqual(self.resultados(), ["adicionado", "removido", "readicionado"])

    def test_dois_arquivos_seguidos(self):
        """A data gravada é a do campo: a saída que chegou no segundo arquivo não parece antiga."""
        self.importar(sessao("entrada", linha(self.A)))
        self.importar(sessao("entrada", linha(self.A)),
                      sessao("saida", linha(self.A, "08:30:00"), inicio="2026-12-20 08:30:00"))
        self.assertEqual((self.status(self.A), self.resultados()), ("removido", ["adicionado", "removido"]))

    def test_importar_de_novo_nao_muda_nada(self):
        s = sessao("entrada", linha(self.A))
        self.importar(s)
        self.no_estoque(self.A, "vendido", self.DEPOIS)
        self.assertEqual(self.importar(s)["sessoes"], 0)
        self.assertEqual((self.status(self.A), len(self.resultados())), ("vendido", 1))

    def test_brinco_num_animal_nao_sai_do_estoque(self):
        R.identificar_animal(self.db, R.salvar_fazenda(self.db, "Boa Vista"), chip=self.A)
        r = self.importar(sessao("saida", linha(self.A, "2099-01-01 08:00:00", motivo="vendido")))
        self.assertEqual((self.status(self.A), self.resultados(), r["sem_efeito"]), ("aplicado", ["no_animal"], 1))

    def test_relogio_do_celular_adiantado(self):
        self.importar(sessao("entrada", linha(self.A, "2099-01-01 08:00:00")))
        self.assertLess(self.db.brinco(self.A)["atualizado_em"], "2099")

    def test_sessao_aberta_continua_aberta(self):
        for modo in ("entrada", "saida", "conferencia"):
            with self.subTest(modo):
                aberta = self.db.nova_sessao("Daqui", modo=modo)
                self.importar(sessao(modo, linha(self.A)))
                self.assertEqual(self.db.sessao_aberta()["id"], aberta)
                self.assertEqual(self.db.leituras_sessao(aberta), [])
                self.db.fechar_sessao(aberta)

    def test_linhas_ruins_sao_ignoradas(self):
        r = self.importar(sessao(
            "entrada",
            linha(self.A, bruto="UFDXB    901 025000111111*0000"),        # código não confere
            linha(self.A, bruto="901 025000222222"),                      # número diferente do da linha
            linha(self.A, "22/12/2026"),
            linha(self.A, motivo="comido"),
            linha("123", bruto=""), linha("V-BEGE-1"),
            linha(self.B, bruto=""), linha(self.B)))                      # digitado, sem código; e repetido
        self.assertEqual((r["brincos"], r["ignoradas"]), (1, 7))
        self.assertIsNone(self.db.brinco(self.A))

    def test_sessao_sem_data_recusa_tudo(self):
        with self.assertRaisesRegex(celular.ErroCelular, "sem data"):
            self.importar(sessao("entrada", linha(self.A)), sessao("entrada", inicio=""))
        self.assertIsNone(self.db.brinco(self.A))

    def test_falha_no_meio_nao_muda_nada_e_ha_copia(self):
        self.no_estoque(self.B, "ativo", self.ANTES)
        with mock.patch.object(celular, "_importar_cadastros", side_effect=OSError("disco cheio")), self.assertRaises(OSError):
            self.importar(sessao("entrada", linha(self.A)), sessao("saida", linha(self.B)))
        self.assertEqual((self.status(self.A), self.status(self.B), self.db.listar_sessoes()), (None, "ativo", []))
        copia, = os.listdir(os.path.join(self.pasta, celular.PASTA_DAS_COPIAS))
        copiado = Banco(os.path.join(self.pasta, celular.PASTA_DAS_COPIAS, copia))
        self.assertEqual(copiado.brinco(self.B)["status"], "ativo")
        copiado.fechar()

    def test_cadastro_editado_no_celular(self):
        self.no_estoque(self.A, "ativo", self.ANTES, descricao="Mimosa", local="Sede")
        self.importar(cadastros=[cadastro(self.A, numero_visual="12", local="Pasto 2", antes={"numero_visual": "", "local": "Sede"}), cadastro(self.B, descricao="nova")])
        a = self.db.brinco(self.A)
        self.assertEqual((a["descricao"], a["numero_visual"], a["local"], a["atualizado_em"]),
                         ("Mimosa", "12", "Pasto 2", "2026-12-20 09:00:00"))      # o vazio não apaga
        self.assertIsNone(self.db.brinco(self.B))                                # só completa quem existe

    def test_no_cadastro_o_que_esta_aqui_vale_ate_a_escolha(self):
        self.no_estoque(self.A, "ativo", self.DEPOIS, descricao="do computador")
        self.importar(cadastros=[cadastro(self.A, descricao="do celular", numero_visual="7")])
        a = self.db.brinco(self.A)
        self.assertEqual((a["descricao"], a["numero_visual"], a["atualizado_em"]), ("do computador", "7", self.DEPOIS))

    def test_numero_do_brinco_numerado_nao_muda(self):
        self.no_estoque(self.NUMERADO, "ativo", self.ANTES)
        self.importar(cadastros=[cadastro(self.NUMERADO, numero_visual="999", observacao="riscado")])
        b = self.db.brinco(self.NUMERADO)
        self.assertEqual((b["numero_visual"], b["observacao"]), ("0123", "riscado"))

    def test_o_celular_fica_sabendo_o_que_chegou(self):
        self.db.nova_sessao("Daqui", modo="entrada")
        self.importar(sessao("entrada", linha(self.A)))
        ida = os.path.join(self.pasta, "ida.json")
        self.assertEqual(celular.exportar_rebanho(self.db, ida), (0, 1))
        with open(ida, encoding="utf-8") as f:
            d = json.loads(json.load(f)["conteudo"])
        self.assertEqual(d["sessoes_recebidas"], [{"modo": "entrada", "inicio": "2026-12-20 08:00:00"}])
        self.assertEqual((d["brincos"][0]["tag"], d["brincos"][0]["status"], d["brincos"][0]["atualizado_em"]),
                         (self.A, "ativo", "2026-12-20 08:00:00"))

    def test_planilha_do_celular_e_recusada(self):
        """Ela é só para o Excel: não tem verificação."""
        self.db.salvar_brinco(self.A, descricao="Mimosa")
        caminho = os.path.join(self.pasta, "bastao.csv")
        with open(caminho, "w", encoding="utf-8-sig") as f:
            f.write(f"chip;descricao;lido_em;alterado_em;linha_do_bastao\n{self.A};;2026-12-22 08:00:00;2026-12-22 08:00:00;\n")
        with self.assertRaisesRegex(ValueError, "só para o Excel"):
            importar_cadastro(self.db, caminho)
        with self.assertRaisesRegex(ValueError, "versão antiga"):
            celular.importar(self.db, caminho)
        self.assertEqual(self.db.brinco(self.A)["descricao"], "Mimosa")


class TestVerificacao(unittest.TestCase):
    """O mesmo vetor está nos testes do aplicativo: se um dos lados mudar a conta, o teste dele falha."""
    A = "901025000111111"

    def setUp(self):
        self.pasta = tempfile.mkdtemp()
        self.db = Banco(os.path.join(self.pasta, "c.db"))
        self.caminho = gravar(os.path.join(self.pasta, "a.json"), sessoes=[sessao("entrada", linha(self.A, lote="São João"))])

    def test_conta_igual_a_do_aplicativo(self):
        self.assertEqual(celular.verificacao("teste", 2, '{"nome":"São João"}'), "0eda766d4c5dc8d2ce0b37d520dc82d2820b419c65c1559107637ba0842a7fff")

    def test_qualquer_byte_trocado_e_recusado(self):
        with open(self.caminho, "rb") as f:
            original = f.read()
        for i in range(len(original)):
            with open(self.caminho, "wb") as f:
                f.write(original[:i] + bytes([original[i] ^ 1]) + original[i + 1:])
            with self.subTest(posicao=i), self.assertRaises(celular.ErroCelular):
                celular.importar(self.db, self.caminho)
        for corte in range(0, len(original), 7):
            with open(self.caminho, "wb") as f:
                f.write(original[:corte])
            with self.subTest(corte=corte), self.assertRaisesRegex(celular.ErroCelular, "corrompido"):
                celular.importar(self.db, self.caminho)
        self.assertIsNone(self.db.brinco(self.A))

    def test_regravado_por_outro_programa_continua_valendo(self):
        """Espaços, BOM e \\u00e3 no lugar de ã não mudam o conteúdo."""
        with open(self.caminho, encoding="utf-8") as f:
            envelope = json.load(f)
        with open(self.caminho, "w", encoding="utf-8-sig") as f:
            json.dump(envelope, f, indent=4, ensure_ascii=True)
        self.assertEqual(celular.importar(self.db, self.caminho)["brincos"], 1)
        self.assertEqual(self.db.brinco(self.A)["lote"], "São João")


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

    def arquivo(self, *contagens, **outros):
        return gravar(os.path.join(self.pasta, "volta.json"), contagens, **outros)

    def contagem(self, *itens, **outros):
        return {"nome": "Balanço 2026", "fazenda": "boa vista", "lote": "L1", "responsavel": "Zé", "observacao": "chuva",
                "inicio": "2026-12-20 07:50:00", "fim": "2026-12-20 09:00:00", "itens": list(itens), **outros}

    def trazer(self, *contagens, **outros):
        return self.pedir("app.trazer_do_celular", caminho=self.arquivo(*contagens, **outros))

    def test_levar_o_rebanho(self):
        caminho = os.path.join(self.pasta, "ida.json")
        self.pedir("app.abrir", pagina="celular")
        self.pedir("app.levar_para_o_celular", caminho=caminho)
        self.assertEqual((self.pagina()["resposta"]["cor"], self.pagina()["resposta"]["titulo"]), ("ok", "4 animais"))
        self.pedir("pagina.mostrar_arquivo")
        comando = self.abriu.call_args[0][0]        # no Windows é um texto só; nos outros, uma lista
        self.assertIn(self.pasta if sys.platform == "linux" else caminho,
                      comando if isinstance(comando, str) else " ".join(comando))
        with open(caminho, encoding="utf-8") as f:
            envelope = json.load(f)
        self.assertEqual(envelope["sha256"], celular.verificacao(envelope["formato"], envelope["versao"], envelope["conteudo"]))
        d = json.loads(envelope["conteudo"])
        self.assertEqual([f["nome"] for f in d["fazendas"]], ["Boa Vista", "Santa Rita"])
        a = next(a for a in d["animais"] if a["chip"] == self.A)
        self.assertEqual((a["visual"], a["fazenda_id"], a["lote"], a["situacao"]), ("V-AMARELO-0123", self.boa_vista, "L1", "rebanho"))

    def test_trazer_uma_contagem(self):
        r = self.trazer(self.contagem(
            item(C.CONTADO, self.A), item(C.OUTRA_FAZENDA, self.C_, "08:01:00", detalhe="consta em Santa Rita"),
            item(C.SEM_ANIMAL, self.SOLTO, "08:02:00"), item(C.CONTADO, marca_fogo="j7", hora="08:03:00"),
            item(C.FALTANDO, self.B, "09:00:00")))
        self.assertEqual((r["contagens"], r["animais"], r["ignoradas"]), (1, 0, 0))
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
            self.trazer(self.contagem(item(C.CONTADO, self.A)), self.contagem(fazenda="Outra", inicio="2026-12-20 10:00:00"),
                        sessoes=[sessao("entrada", linha(self.SOLTO))])
        self.assertEqual(C.listar(self.db), [])
        self.assertIsNone(self.db.brinco(self.SOLTO))

    def test_itens_ruins_sao_ignorados(self):
        ruim = {**item(C.CONTADO, self.B), "linha_do_bastao": "UFDXB    901 025000000002*0000"}
        r = self.trazer(self.contagem(item(C.CONTADO, self.A), item(C.CONTADO, self.A), ruim, item("inventado", self.B),
                                      item(C.CONTADO, marca_fogo="NAO EXISTE")))
        self.assertEqual(r["ignoradas"], 4)
        self.assertEqual(C.resumo(self.db, 1)["contados"], 1)
        self.assertEqual(self.app.paginas["celular"].dados()["resposta"]["cor"], "repetido")

    def test_animal_de_outro_computador_vira_chip_sem_animal(self):
        self.trazer(self.contagem(item(C.CONTADO, self.SOLTO, animal=1)))
        i, = C.itens(self.db, 1)
        self.assertEqual((i["animal_id"], i["resultado"]), (None, C.SEM_ANIMAL))

    def test_contagem_feita_sem_ter_o_rebanho(self):
        """O primeiro balanço, no campo: a fazenda e os animais nascem aqui na importação."""
        c = self.contagem(item(C.CONTADO, self.SOLTO, novo=True), item(C.CONTADO, self.A, novo=True),
                          item(C.CONTADO, visual="V-AZUL-7", novo=True), item(C.CONTADO, marca_fogo="K9", novo=True),
                          fazenda="Nova", fazenda_nova=True, lote="Bezerros")
        r = self.trazer(c)
        self.assertEqual((r["contagens"], r["animais"], r["ignoradas"]), (1, 3, 0))    # o chip A já era de um animal
        a = R.animal_do_brinco(self.db, self.SOLTO)
        self.assertEqual((a["fazenda"], a["lote"], a["criado_em"]), ("Nova", "Bezerros", "2026-12-20 08:00:00"))
        self.assertEqual([e["tipo"] for e in R.linha_do_tempo(self.db, a["id"])][::-1], [R.ENTRADA, R.IDENTIFICACAO, R.CONTAGEM])
        self.assertEqual(self.db.brinco(self.SOLTO)["status"], "aplicado")
        self.assertIn("3 animais cadastrados agora", self.app.paginas["celular"].dados()["resposta"]["detalhe"])
        R.salvar_fazenda(self.db, "Outro nome", fazenda_id=a["fazenda_id"])
        self.assertEqual(self.trazer(c)["animais"], 0)                                # mesmo renomeada, não repete
        self.assertEqual(len(R.listar_fazendas(self.db)), 3)
        self.assertTrue(self.db.verificar_integridade()["ok"])

    def test_brinco_vendido_nao_vira_animal_novo(self):
        self.db.salvar_brinco(self.SOLTO, status="vendido")
        r = self.trazer(self.contagem(item(C.CONTADO, self.SOLTO, novo=True)))
        i, = C.itens(self.db, 1)
        self.assertEqual((r["animais"], r["sem_efeito"], i["resultado"]), (0, 1, C.SEM_ANIMAL))
        self.assertIn("vendido", i["detalhe"])
        self.assertEqual(self.app.paginas["celular"].dados()["resposta"]["cor"], "repetido")

    def test_arquivos_errados(self):
        ida = os.path.join(self.pasta, "ida.json")
        celular.exportar_rebanho(self.db, ida)
        cortado = os.path.join(self.pasta, "cortado.json")
        with open(cortado, "w", encoding="utf-8") as f:
            f.write('{"formato": "cel')
        for caminho, frase in ((ida, "vai para o celular"), (cortado, "incompleto")):
            with self.subTest(frase), self.assertRaisesRegex(ValueError, frase):
                self.pedir("app.trazer_do_celular", caminho=caminho)
        for versao, frase in ((celular.ACEITAS[0] - 1, "versão antiga"), (celular.VERSAO + 1, "mais novo")):
            with self.subTest(frase), self.assertRaisesRegex(ValueError, frase):
                self.trazer(versao=versao)

    def test_tela_do_arquivo_corrompido(self):
        """A recusa toma a tela, nada é gravado, e o próximo arquivo bom limpa a recusa."""
        self.pedir("app.abrir", pagina="celular")
        bom = self.arquivo(self.contagem(item(C.CONTADO, self.A)))
        with open(bom, encoding="utf-8") as f:
            texto = f.read()
        ruim = os.path.join(self.pasta, "ruim.json")
        with open(ruim, "w", encoding="utf-8") as f:
            f.write(texto.replace("Boa Vista", "Boa Vistq").replace("boa vista", "boa vistq"))
        with self.assertRaisesRegex(ValueError, "corrompido"):
            self.pedir("app.trazer_do_celular", caminho=ruim)
        d = self.pagina()
        self.assertEqual((d["resposta"]["cor"], d["resposta"]["titulo"], d["contagens"]), ("erro", "Corrompido", False))
        self.assertEqual(C.listar(self.db), [])
        self.pedir("app.trazer_do_celular", caminho=bom)
        d = self.pagina()
        self.assertEqual((d["resposta"]["cor"], d["resposta"]["titulo"], d["contagens"]), ("ok", "1 contagem", True))

    def test_falha_ao_gravar_o_arquivo_para_o_celular(self):
        self.pedir("app.abrir", pagina="celular")
        with self.assertRaisesRegex(ValueError, "outra pasta"):
            self.pedir("app.levar_para_o_celular", caminho=os.path.join(self.pasta, "nao", "existe", "x.json"))
        self.assertEqual((self.pagina()["resposta"]["cor"], self.pagina()["arquivo"]), ("erro", False))


if __name__ == "__main__":
    unittest.main()
