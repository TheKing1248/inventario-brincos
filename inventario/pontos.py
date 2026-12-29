"""Os pontos da fazenda: cochos, porteiras, cercas e o mais que foi marcado no campo, pelo GPS do celular.

Quem marca é o aplicativo Android; aqui o ponto é recebido, conferido, corrigido, apagado e exportado.

    - o tipo é um texto: a lista TIPOS só dá a ordem e a cor, e quem usa pode escrever outro;
    - as coordenadas nunca mudam aqui: para corrigir o lugar, marca-se outro ponto e apaga-se este;
    - ponto apagado continua na tabela, marcado, para não voltar quando o celular sincronizar de novo.
"""

import logging
import re
from datetime import datetime
from xml.sax.saxutils import escape

from inventario import rebanho as R
from inventario.armazenamento.banco import agora

log = logging.getLogger("inventario.app")

# Iguais às do celular (PointTypes.kt, no app-bastao). Mudou aqui, mudar lá.
TIPOS = {"Cocho de água": "#4aa8ff", "Cocho de ração": "#f4c20d", "Cocho de sal": "#ffffff", "Porteira": "#ff6b57",
         "Curral": "#c98a4b", "Represa": "#35d0c0", "Poço": "#b78cf0", "Cerca": "#f08db8"}
OUTROS = ("Bomba d'água", "Caixa d'água", "Casa", "Cerca quebrada", "Galpão", "Mata-burro", "Nascente", "Ponte")
COR_DOS_OUTROS = "#9fb0b5"
LIMITE_DO_TIPO, LIMITE_DA_OBSERVACAO = 40, 300
CHAVE = re.compile(r"[0-9a-f]{32}")


class ErroPonto(ValueError):
    """Operação recusada; a mensagem é para o usuário."""


def cor(tipo):
    return TIPOS.get(tipo, COR_DOS_OUTROS)


def _limpo(texto):
    return " ".join(str(texto or "").split())


def _numero(valor, limite):
    """O número, se for um de verdade e estiver entre -limite e limite; senão None."""
    if isinstance(valor, bool) or not isinstance(valor, (int, float)):
        return None
    return float(valor) if abs(valor) <= limite else None


def listar(banco, tipo="", fazenda_id=None):
    """Os pontos não apagados, os mais novos primeiro."""
    return banco.con.execute(
        "SELECT p.*, COALESCE(f.nome, '') AS fazenda FROM pontos p LEFT JOIN fazendas f ON f.id=p.fazenda_id "
        "WHERE NOT p.apagado AND (?='' OR p.tipo=?) AND (? IS NULL OR p.fazenda_id=?) ORDER BY p.marcado_em DESC, p.id DESC",
        (tipo, tipo, fazenda_id, fazenda_id)).fetchall()


def ponto(banco, ponto_id):
    return banco.con.execute(
        "SELECT p.*, COALESCE(f.nome, '') AS fazenda FROM pontos p LEFT JOIN fazendas f ON f.id=p.fazenda_id "
        "WHERE p.id=? AND NOT p.apagado", (ponto_id,)).fetchone()


def contar(banco):
    return banco.con.execute("SELECT COUNT(*) FROM pontos WHERE NOT apagado").fetchone()[0]


def tipos_usados(banco):
    """[(tipo, quantos)], na ordem da lista do programa; os outros, em ordem alfabética, no fim."""
    usados = dict(banco.con.execute("SELECT tipo, COUNT(*) FROM pontos WHERE NOT apagado GROUP BY tipo").fetchall())
    ordem = list(TIPOS)
    return sorted(usados.items(), key=lambda t: (ordem.index(t[0]) if t[0] in TIPOS else len(ordem), t[0].casefold()))


def confiavel(p):
    """True se o ponto que veio do celular tem tudo o que precisa, e o que tem é possível."""
    if not isinstance(p, dict) or not isinstance(p.get("chave"), str) or not CHAVE.fullmatch(p["chave"]):
        return False
    precisao = _numero(p.get("precisao"), 100_000)
    return (bool(_limpo(p.get("tipo"))) and _data_valida(p.get("marcado_em")) and precisao is not None and precisao >= 0
            and _numero(p.get("latitude"), 90) is not None and _numero(p.get("longitude"), 180) is not None)


def _data_valida(texto):
    try:
        return datetime.strptime(texto, "%Y-%m-%d %H:%M:%S").strftime("%Y-%m-%d %H:%M:%S") == texto
    except (TypeError, ValueError):
        return False


def ja_recebido(banco, chave):
    """True se ele já está aqui, mesmo que apagado."""
    return banco.con.execute("SELECT 1 FROM pontos WHERE chave=?", (chave,)).fetchone() is not None


def receber(banco, p, fazenda_id):
    """Grava um ponto que veio do celular. Devolve True se entrou, False se já estava aqui e None se ele não é confiável."""
    if not confiavel(p):
        return None
    entrou = banco.con.execute(
        "INSERT OR IGNORE INTO pontos (chave, tipo, observacao, fazenda_id, latitude, longitude, precisao, marcado_em, recebido_em) "
        "VALUES (?,?,?,?,?,?,?,?,?)",
        (p["chave"], _limpo(p["tipo"])[:LIMITE_DO_TIPO], _limpo(p.get("observacao"))[:LIMITE_DA_OBSERVACAO], fazenda_id,
         float(p["latitude"]), float(p["longitude"]), float(p["precisao"]),
         min(p["marcado_em"], agora()), agora())).rowcount
    return entrou == 1


def salvar(banco, ponto_id, tipo, observacao="", fazenda_id=None):
    tipo = _limpo(tipo)
    if not tipo:
        raise ErroPonto("Informe o que é este ponto.")
    if len(tipo) > LIMITE_DO_TIPO:
        raise ErroPonto(f"O tipo pode ter até {LIMITE_DO_TIPO} letras.")
    if fazenda_id is not None and R.fazenda(banco, fazenda_id) is None:
        raise ErroPonto("Esta fazenda não existe mais.")
    with banco.transacao():
        banco.con.execute("UPDATE pontos SET tipo=?, observacao=?, fazenda_id=?, alterado_em=? WHERE id=? AND NOT apagado",
                          (tipo, _limpo(observacao)[:LIMITE_DA_OBSERVACAO], fazenda_id, agora(), ponto_id))
    log.info("Ponto %s alterado: %s", ponto_id, tipo)


def apagar(banco, ids):
    """Tira os pontos do mapa e, na próxima troca, do celular. Devolve quantos."""
    with banco.transacao():
        n = sum(banco.con.execute("UPDATE pontos SET apagado=1, alterado_em=? WHERE id=? AND NOT apagado", (agora(), i)).rowcount
                for i in ids)
    log.info("%d ponto(s) apagado(s): %s", n, list(ids))
    return n


def para_o_celular(banco):
    """Os campos dos pontos no arquivo que vai para o celular."""
    return {"pontos": [{"chave": p["chave"], "tipo": p["tipo"], "observacao": p["observacao"], "fazenda": p["fazenda"],
                        "latitude": p["latitude"], "longitude": p["longitude"], "precisao": p["precisao"],
                        "marcado_em": p["marcado_em"]} for p in listar(banco)],
            "pontos_apagados": [r[0] for r in banco.con.execute("SELECT chave FROM pontos WHERE apagado")]}


def coordenadas(p):
    """'15,7939870° S, 47,8827810° O': para ler e para a planilha, sem sinal de menos (que o Excel leria como fórmula)."""
    def lado(valor, positivo, negativo):
        return f"{abs(valor):.7f}".replace(".", ",") + f"° {negativo if valor < 0 else positivo}"
    return lado(p["latitude"], "N", "S"), lado(p["longitude"], "L", "O")


def endereco_no_mapa(p):
    """O endereço que abre este lugar no Google Maps."""
    return f"https://www.google.com/maps/search/?api=1&query={p['latitude']:.7f},{p['longitude']:.7f}"


def exportar_kml(caminho, pontos):
    """Arquivo que o Google Earth e a maioria dos programas de mapa abrem."""
    cores = {p["tipo"]: cor(p["tipo"]) for p in pontos}
    estilos = {tipo: f"t{i}" for i, tipo in enumerate(cores)}
    partes = ['<?xml version="1.0" encoding="UTF-8"?>', '<kml xmlns="http://www.opengis.net/kml/2.2"><Document>',
              "<name>Pontos da fazenda</name>"]
    for tipo, c in cores.items():                       # no KML a cor é alfa, azul, verde e vermelho
        partes.append(f'<Style id="{estilos[tipo]}"><IconStyle><color>ff{c[5:7]}{c[3:5]}{c[1:3]}</color><Icon>'
                      "<href>http://maps.google.com/mapfiles/kml/shapes/placemark_circle.png</href></Icon></IconStyle></Style>")
    for p in pontos:
        detalhe = "\n".join(t for t in (p["observacao"], p["fazenda"], f"Marcado em {p['marcado_em']}, precisão de {p['precisao']:.0f} m") if t)
        partes.append(f"<Placemark><name>{_xml(p['tipo'])}</name><description>{_xml(detalhe)}</description>"
                      f"<styleUrl>#{estilos[p['tipo']]}</styleUrl>"
                      f"<Point><coordinates>{p['longitude']:.7f},{p['latitude']:.7f}</coordinates></Point></Placemark>")
    partes.append("</Document></kml>")
    with open(caminho, "w", encoding="utf-8") as f:
        f.write("\n".join(partes))
    log.info("%d ponto(s) gravados em %s", len(pontos), caminho)


def _xml(texto):
    """Texto pronto para o XML, sem os caracteres de controle que ele não aceita."""
    return escape("".join(c for c in texto if c >= " " or c == "\n"))
