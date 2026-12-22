"""Planilhas CSV: importar cadastro e exportar relatórios (abrem direto no Excel em português)."""

import csv
import logging

from inventario import identificacao
from inventario.armazenamento import celular
from inventario.bastao.protocolo import extrair_tag
from inventario.estoque import STATUS

log = logging.getLogger("inventario.app")

# palavras que identificam cada coluna no cabeçalho da planilha
COLUNAS = {
    "tag": ("tag", "chip", "eletr", "rfid", "eid", "brinco"),
    "numero_visual": ("visual", "manejo", "numero", "número"),
    "descricao": ("descri", "nome", "animal"),
    "lote": ("lote",),
    "local": ("local", "pasto", "piquete"),
    "status": ("status", "situa"),
    "observacao": ("obs",),
    "cor": ("cor",),
    "tipo": ("tipo",),
}


def _sem_formula(valor):
    """Evita que um texto como =HYPERLINK(...) vire fórmula ao abrir a planilha no Excel."""
    if isinstance(valor, str) and valor[:1] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + valor
    return valor


def exportar_csv(caminho, cabecalho, linhas):
    """CSV separado por ; e com BOM, que o Excel em português abre corretamente."""
    with open(caminho, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(cabecalho)
        w.writerows([_sem_formula(v) for v in linha] for linha in linhas)
    log.info("Planilha exportada: %s", caminho)


def ler_cadastro_csv(caminho):
    """Lê uma planilha de cadastro. Devolve ([(tag, campos), ...], linhas_ignoradas).

    Aceita ; , ou tab como separador e reconhece os cabeçalhos pelos nomes em COLUNAS.
    Sem cabeçalho reconhecível, a primeira coluna é considerada o número do brinco.
    Linha sem chip válido, mas com número visual e cor da lista, vira um brinco visual.
    """
    with open(caminho, encoding="utf-8-sig", errors="replace", newline="") as f:
        amostra = f.read(4096)
        f.seek(0)
        try:
            dialeto = csv.Sniffer().sniff(amostra, delimiters=";,\t")
        except csv.Error:
            dialeto = csv.excel
        linhas = list(csv.reader(f, dialeto))
    if not linhas:
        return [], 0
    cabecalho = [c.strip().lower() for c in linhas[0]]
    mapa, usadas = {}, set()
    for campo, palavras in COLUNAS.items():
        for i, c in enumerate(cabecalho):
            if i not in usadas and any(p in c for p in palavras):
                mapa[campo] = i
                usadas.add(i)
                break
    inicio = 1
    if "tag" not in mapa:
        mapa, inicio = {"tag": 0}, 0
    registros, ignorados = [], 0
    for linha in linhas[inicio:]:
        if len(linha) <= mapa["tag"] or not any(c.strip() for c in linha):
            continue
        campos = {k: linha[i] for k, i in mapa.items() if k != "tag" and i < len(linha)}
        tag = extrair_tag(linha[mapa["tag"]])
        if not tag:
            tag = identificacao.chave_visual(campos.get("cor"), campos.get("numero_visual"))
        if not tag:
            ignorados += 1
            continue
        campos.pop("tipo", None)          # o tipo sai da chave
        if identificacao.e_visual(tag):
            campos.update(identificacao.campos_do_tipo(tag))
        else:
            campos.pop("cor", None)
        status = campos.get("status", "").strip().lower()
        if status in STATUS:
            campos["status"] = status          # "Ativo" na planilha vira "ativo" no banco
        else:
            campos.pop("status", None)
        registros.append((tag, campos))
    return registros, ignorados


def importar_cadastro(banco, caminho):
    """Importa a planilha para o cadastro. Devolve (importados, ignorados).

    A planilha do aplicativo do celular é recusada: ela não tem verificação, e um campo vazio apagaria o cadastro."""
    with open(caminho, encoding="utf-8-sig", errors="replace", newline="") as f:
        cabecalho = f.readline().strip().split(";")
    if celular.e_do_celular(cabecalho):
        raise celular.ErroCelular("Esta planilha é do aplicativo do celular e serve só para o Excel. No celular, use "
                                  "“Enviar ao computador”; aqui, “Trazer do celular”.")
    registros, ignorados = ler_cadastro_csv(caminho)
    with banco.transacao():                   # tudo ou nada: importação interrompida não fica pela metade
        for tag, campos in registros:
            banco.salvar_brinco(tag, **campos)
    log.info("Importado %s: %d brinco(s), %d linha(s) ignorada(s)", caminho, len(registros), ignorados)
    return len(registros), ignorados
