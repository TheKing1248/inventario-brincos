"""Os pontos marcados com o GPS do celular: a chegada, o mapa, a ficha e o que volta para o celular.

As coordenadas são inventadas, em volta da Praça dos Três Poderes, em Brasília: o repositório é público."""

import csv
import json
import os
import sqlite3
import tempfile
import unittest
from unittest import mock
from xml.dom import minidom

from inventario import pontos as P
from inventario import rebanho as R
from inventario.armazenamento import celular
from inventario.armazenamento.banco import Banco
from inventario.interface import textos
from inventario.interface.acoes import Recado
from testes.test_celular import gravar
from testes.test_interface import ComPrograma

LAT, LON = -15.8005, -47.8612


def ponto(n, tipo="Porteira", **mudancas):
    return {"chave": f"{n:032x}", "tipo": tipo, "observacao": "", "fazenda": "", "latitude": LAT + n / 1000, "longitude": LON,
            "precisao": 4.2, "marcado_em": f"2026-12-20 08:{n:02d}:00", **mudancas}


class TestPontos(ComPrograma):
    def setUp(self):
        super().setUp()
        self.pasta = tempfile.mkdtemp()
        self.fazenda = R.salvar_fazenda(self.db, "Modelo")

    def chegar(self, *pontos, **mudancas):
        r = celular.importar(self.db, gravar(os.path.join(self.pasta, "volta.json"), extra={"pontos": list(pontos)}, **mudancas))
        self.assertTrue(self.db.verificar_integridade()["ok"])
        self.app.mudou()
        return r

    def ida(self):
        caminho = os.path.join(self.pasta, "ida.json")
        celular.exportar_rebanho(self.db, caminho)
        with open(caminho, encoding="utf-8") as f:
            return json.loads(json.load(f)["conteudo"])

    # ------------------------- a troca -------------------------
    def test_o_ponto_chega_uma_vez_so(self):
        p = ponto(1, "Cocho de água", observacao="  perto da  grota ", fazenda="modelo")
        self.assertEqual((self.chegar(p)["pontos"], self.chegar(p)["pontos"]), (1, 0))
        g, = P.listar(self.db)
        self.assertEqual((g["tipo"], g["observacao"], g["fazenda"], g["latitude"], g["longitude"], g["precisao"], g["marcado_em"]),
                         ("Cocho de água", "perto da grota", "Modelo", p["latitude"], LON, 4.2, "2026-12-20 08:01:00"))
        volta, = self.ida()["pontos"]
        self.assertEqual({k: volta[k] for k in p}, {**p, "observacao": "perto da grota", "fazenda": "Modelo"})

    def test_fazenda_do_ponto(self):
        self.chegar(ponto(1, fazenda="Nova", fazenda_nova=True), ponto(2, fazenda="nova", fazenda_nova=True), ponto(3, fazenda="Outra"))
        self.assertEqual([p["fazenda"] for p in P.listar(self.db)], ["", "Nova", "Nova"], "sem a fazenda, o ponto não se perde")
        self.assertEqual(len(R.listar_fazendas(self.db)), 2)

    def test_ponto_com_erro_fica_de_fora_e_os_outros_entram(self):
        ruins = [ponto(1, latitude=91), ponto(2, longitude=-181), ponto(3, latitude=float("nan")), ponto(4, latitude="-15.8"),
                 ponto(5, longitude=None), ponto(6, precisao=-1), ponto(7, tipo=" "), ponto(8, chave="X"), ponto(9, chave=5),
                 ponto(10, marcado_em="ontem"), ponto(11, marcado_em=None), ponto(12, latitude=True), ponto(13, latitude=10 ** 400), "nada", None]
        r = self.chegar(*(({**r, "fazenda": "Fantasma", "fazenda_nova": True}) if isinstance(r, dict) else r for r in ruins), ponto(20))
        self.assertEqual((r["pontos"], r["ignoradas"]), (1, len(ruins)))
        self.assertEqual(len(R.listar_fazendas(self.db)), 1, "ponto recusado não cadastra fazenda")

    def test_apagado_aqui_nao_volta_e_o_celular_fica_sabendo(self):
        self.chegar(ponto(1), ponto(2, fazenda="Nova", fazenda_nova=True))
        P.apagar(self.db, [P.listar(self.db)[0]["id"]])
        self.assertEqual(self.chegar(ponto(1), ponto(2))["pontos"], 0)
        ida = self.ida()
        self.assertEqual(([p["chave"] for p in ida["pontos"]], ida["pontos_apagados"]), ([ponto(1)["chave"]], [ponto(2)["chave"]]))

    def test_o_que_foi_corrigido_aqui_fica(self):
        self.chegar(ponto(1))
        P.salvar(self.db, P.listar(self.db)[0]["id"], " Mata-burro ", "novo", self.fazenda)
        self.chegar(ponto(1))
        volta, = self.ida()["pontos"]
        self.assertEqual((volta["tipo"], volta["observacao"], volta["fazenda"]), ("Mata-burro", "novo", "Modelo"))

    def test_relogio_adiantado(self):
        self.chegar(ponto(1, marcado_em="2099-01-01 00:00:00"))
        self.assertLess(P.listar(self.db)[0]["marcado_em"], "2099")

    def test_aplicativo_anterior_continua_entrando(self):
        texto = json.dumps({"sessoes": [], "cadastros": [], "contagens": []})
        self.assertEqual(self.chegar(versao=6, conteudo=texto, sha256=celular.verificacao(celular.FORMATO_VOLTA, 6, texto))["pontos"], 0)

    def test_banco_do_esquema_anterior_ganha_a_tabela(self):
        caminho = os.path.join(self.pasta, "antigo.db")
        Banco(caminho).fechar()
        con = sqlite3.connect(caminho)
        con.executescript("DROP TABLE pontos; PRAGMA user_version=4;")
        con.close()
        banco = Banco(caminho)
        self.addCleanup(banco.fechar)
        self.assertEqual(P.contar(banco), 0)
        self.assertTrue(banco.verificar_integridade()["ok"])

    # ------------------------- a tela -------------------------
    def test_inicio_celular_e_mapa(self):
        self.pedir("app.abrir", pagina="celular")
        self.pedir("app.trazer_do_celular", caminho=gravar(os.path.join(self.pasta, "v.json"), extra={
            "pontos": [ponto(1), ponto(2), ponto(3, "Cocho de ração"), ponto(4, "Pedra grande")]}))
        self.assertEqual((self.pagina()["resposta"]["titulo"], self.pagina()["pontos"]), ("4 pontos", True))
        self.pedir("app.abrir", pagina="inicio")
        self.assertEqual(self.pagina()["modos"][2]["total"], "4 pontos")
        self.pedir("app.escolher_modo", modo="campo")
        d = self.pagina()
        self.assertEqual((self.tela()["pagina"], self.tela()["modo"], d["vista"], d["total"]), ("pontos", "campo", "mapa", 4))
        self.assertEqual([(t["tipo"], t["total"]) for t in d["tipos"]], [("Cocho de ração", 1), ("Porteira", 2), ("Pedra grande", 1)])
        self.pedir("pagina.filtrar", tipo="Porteira")
        self.assertEqual((self.pagina()["total"], len(self.pagina()["pontos"])), (2, 2))
        self.pedir("pagina.apagar", ids=self.ids())
        self.assertEqual((self.pagina()["tipo"], self.pagina()["total"]), ("", 2), "o filtro do tipo que acabou sai sozinho")

    def test_ficha_do_ponto(self):
        self.chegar(ponto(1))
        self.pedir("app.abrir", pagina="pontos")
        self.pedir("pagina.abrir", ponto_id=self.ids()[0])
        d = self.janela()["dados"]
        self.assertEqual(d["coordenadas"], "15,7995000° S  47,8612000° O")
        self.assertIn("precisão de 4 m", d["marcado"])
        self.assertIn("Mata-burro", d["tipos"])
        with mock.patch("inventario.interface.util.webbrowser.open") as navegador:
            self.na_janela("ver_no_mapa")
        navegador.assert_called_once_with("https://www.google.com/maps/search/?api=1&query=-15.7995000,-47.8612000")
        for ruim in ("", "x" * 41):
            with self.assertRaises(P.ErroPonto):
                self.na_janela("salvar", tipo=ruim)
        self.na_janela("salvar", tipo="Cerca", observacao="caída", fazenda_id=str(self.fazenda))
        self.assertIsNone(self.janela())
        self.assertEqual(self.pagina()["tabela"]["linhas"][0]["valores"][:3], ["Cerca", "caída", "Modelo"])
        self.pedir("pagina.abrir", ponto_id=self.ids()[0])
        self.na_janela("apagar")
        self.assertEqual((self.pagina()["total"], self.janela()), (0, None))

    def test_bastao_na_tela_dos_pontos_so_consulta(self):
        self.pedir("app.abrir", pagina="pontos")
        self.bastao("901025000000001")
        self.assertEqual((self.tela()["pagina"], self.db.contagens()[1]), ("pontos", 0), "fica na tela em que estava")
        self.assertIn("Nada foi gravado", self.app.aviso["texto"])

    # ------------------------- exportar -------------------------
    def test_exportar(self):
        self.pedir("app.abrir", pagina="pontos")
        kml, planilha = os.path.join(self.pasta, "p.kml"), os.path.join(self.pasta, "p.csv")
        with self.assertRaises(Recado):
            self.pedir("pagina.exportar_kml", caminho=kml)
        self.chegar(ponto(1, "Cocho <1> & cia", observacao="=1+1\x01"), ponto(2))
        self.pedir("pagina.exportar_kml", caminho=kml)
        lugares = minidom.parse(kml).getElementsByTagName("Placemark")
        texto = lambda l, t: l.getElementsByTagName(t)[0].firstChild.data
        self.assertEqual(texto(lugares[1], "name"), "Cocho <1> & cia")
        self.assertEqual(texto(lugares[1], "coordinates"), "-47.8612000,-15.7995000", "no KML a longitude vem antes")
        self.pedir("pagina.exportar", caminho=planilha)
        with open(planilha, encoding="utf-8-sig", newline="") as f:
            linhas = list(csv.DictReader(f, delimiter=";"))
        self.assertEqual((linhas[1]["latitude"], linhas[1]["longitude"], linhas[1]["observacao"][:2]), ("15,7995000° S", "47,8612000° O", "'="))
        self.assertEqual(self.app.aviso["texto"], "2 pontos exportados")
        self.assertEqual(textos.precisao(0.3), "1 m")


if __name__ == "__main__":
    unittest.main()
