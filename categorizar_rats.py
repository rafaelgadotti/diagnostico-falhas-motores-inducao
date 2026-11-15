import csv
import json
import random
import re
import unicodedata
from pathlib import Path

import fitz

from triagem_lote2 import MANIFEST_PATH as MANIFEST_LOTE2_PATH
from triagem_lote2 import PDFS_DIR as PDFS_LOTE2_DIR
from triagem_pdfs import MANIFEST_PATH as MANIFEST_LOTE1_PATH
from triagem_pdfs import PDFS_DIR as PDFS_LOTE1_DIR
from triagem_pdfs import carregar_lexico, extrair_relato, extrair_texto

RAIZ = Path(__file__).parent
LEXICO_CATEGORIAS_PATH = RAIZ / "lexico_categorias.json"
CATEGORIAS_LOTE1_PATH = RAIZ / "dados" / "manifest_categorias.csv"
CATEGORIAS_LOTE2_PATH = RAIZ / "dados" / "manifest_categorias_lote2.csv"

MULTIPLAS = "Múltiplas"
NAO_IDENTIFICADA = "Não identificada"
AMBIGUA = "Ambígua"
FORA_DE_ESCOPO = "fora_de_escopo_bomba"

TAMANHO_TRECHO = 200
AMOSTRAS_POR_GRUPO = 8
GRUPOS_AMOSTRADOS = ("Rolamento", MULTIPLAS, FORA_DE_ESCOPO, AMBIGUA)
SEMENTE_AMOSTRA = 20261012

ORDEM_TABELA = (
    "Bobinagem/Estator", "Rolamento", "Rotor", "Carcaça", MULTIPLAS,
    "Outra", FORA_DE_ESCOPO, AMBIGUA, NAO_IDENTIFICADA,
)

SEPARADOR_TRECHO = re.compile(r"(?<!\d),(?!\d)|[.;!?](?=\s|$)")
SEPARADOR_FRASE = re.compile(r"[.;!?](?=\s|$)")


def _padrao(termos: list[str]) -> re.Pattern:
    return re.compile(r"\b(?:" + "|".join(termos) + r")\b")


def carregar_regras() -> dict:
    with open(LEXICO_CATEGORIAS_PATH, "r", encoding="utf-8") as f:
        lexico = json.load(f)
    bomba = lexico["bomba"]
    return {
        "orcamento": re.compile("|".join(lexico["marcadores_orcamento"]["termos"])),
        "motor": [(c["nome"], _padrao(c["termos"])) for c in lexico["categorias_motor"]["lista"]],
        "agrupamentos": {
            categoria: grupo
            for grupo, categorias in lexico["agrupamentos"]["grupos"].items()
            for categoria in categorias
        },
        "outra": (lexico["outra"]["nome"], _padrao(lexico["outra"]["termos"])),
        "evidencia_motor": _padrao(lexico["evidencia_motor"]["termos"]),
        "bomba": _padrao(bomba["termos"]),
        "rotor": _padrao(bomba["rotor_sem_qualificador"]["termos"]),
        "rotor_contexto_motor": _padrao(bomba["rotor_sem_qualificador"]["contexto_motor"]),
        "categoria_rotor": "Rotor",
    }


def agrupar(categorias: list[str], agrupamentos: dict[str, str]) -> list[str]:
    agrupadas: list[str] = []
    for categoria in categorias:
        grupo = agrupamentos.get(categoria, categoria)
        if grupo not in agrupadas:
            agrupadas.append(grupo)
    return agrupadas


def sem_acento(texto: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", texto) if unicodedata.category(c) != "Mn")


def clausula_evidencias(relato: str, lexico_motores: dict) -> str:
    secoes = lexico_motores["secoes"]
    inicios = [(relato.find(m), m) for m in secoes["evidencias"] if m in relato]
    if not inicios:
        return relato
    idx, marcador = min(inicios)
    trecho = relato[idx + len(marcador):]
    fins = [trecho.find(m) for m in secoes["causas_provaveis"] if m in trecho]
    return trecho[: min(fins)] if fins else trecho


def _pedacos(texto: str, separador: re.Pattern) -> list[tuple[int, int]]:
    limites = [0] + [m.end() for m in separador.finditer(texto)] + [len(texto)]
    return [(a, b) for a, b in zip(limites, limites[1:]) if b > a]


def apagar_orcamento(busca: str, marcador: re.Pattern) -> str:
    for inicio, fim in _pedacos(busca, SEPARADOR_TRECHO):
        if marcador.search(busca, inicio, fim):
            busca = busca[:inicio] + " " * (fim - inicio) + busca[fim:]
    return busca


def _rotores(busca: str, regras: dict) -> tuple[list[re.Match], list[re.Match]]:
    da_bomba, ambiguas = [], []
    for inicio, fim in _pedacos(busca, SEPARADOR_FRASE):
        achados = list(regras["rotor"].finditer(busca, inicio, fim))
        if regras["rotor_contexto_motor"].search(busca, inicio, fim):
            ambiguas += achados
        else:
            da_bomba += achados
    return da_bomba, ambiguas


def categorizar(relato: str, regras: dict, lexico_motores: dict) -> dict:
    texto = re.sub(r"\s+", " ", clausula_evidencias(relato, lexico_motores)).strip()
    busca = sem_acento(texto.lower())
    exibicao = texto if len(texto) == len(busca) else busca
    busca = apagar_orcamento(busca, regras["orcamento"])

    detectadas = [(nome, m) for nome, padrao in regras["motor"] if (m := padrao.search(busca))]
    originais = [nome for nome, _ in detectadas]
    nomes = agrupar(originais, regras["agrupamentos"])

    if len(nomes) > 1:
        categoria_unica = MULTIPLAS
    elif nomes:
        categoria_unica = nomes[0]
    elif regras["outra"][1].search(busca):
        categoria_unica = regras["outra"][0]
    else:
        categoria_unica = NAO_IDENTIFICADA

    m_evidencia = detectadas[0][1] if detectadas else regras["evidencia_motor"].search(busca)

    bomba = list(regras["bomba"].finditer(busca))
    ambiguos: list[re.Match] = []
    if regras["categoria_rotor"] not in originais:
        rotores_bomba, ambiguos = _rotores(busca, regras)
        bomba += rotores_bomba
    bomba.sort(key=lambda m: m.start())
    termos_bomba = sorted({m.group(0) for m in bomba + ambiguos})

    if m_evidencia:
        fora, sugerida, m_trecho = "não", categoria_unica, m_evidencia
    elif bomba:
        fora, sugerida, m_trecho = "sim", FORA_DE_ESCOPO, bomba[0]
    elif ambiguos:
        fora, sugerida, m_trecho = "revisar", AMBIGUA, ambiguos[0]
    else:
        fora, sugerida, m_trecho = "não", categoria_unica, regras["outra"][1].search(busca)

    inicio = 0
    if m_trecho:
        inicio = max(0, min(m_trecho.start() - TAMANHO_TRECHO // 3, len(exibicao) - TAMANHO_TRECHO))
    return {
        "categoria_sugerida": sugerida,
        "categorias_detectadas": "|".join(nomes),
        "categorias_detectadas_originais": "|".join(originais),
        "categoria_unica": categoria_unica,
        "fora_de_escopo_bomba": fora,
        "termos_bomba": "|".join(termos_bomba),
        "trecho_evidencia": exibicao[inicio: inicio + TAMANHO_TRECHO],
    }


def categorizar_pdf(caminho_pdf: Path, regras: dict, lexico_motores: dict) -> dict:
    with fitz.open(caminho_pdf) as doc:
        texto = extrair_texto(doc)
    tem_defeito = any(m in texto for m in lexico_motores["secoes"]["defeito_reclamado"])
    resultado = categorizar(extrair_relato(texto, lexico_motores), regras, lexico_motores)
    resultado["origem_relato"] = "defeito_reclamado" if tem_defeito else "analise"
    return resultado


def ler_csv(caminho: Path) -> list[dict]:
    with open(caminho, "r", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def contar(linhas: list[dict], coluna: str) -> dict[str, int]:
    contagem: dict[str, int] = {}
    for linha in linhas:
        contagem[linha[coluna]] = contagem.get(linha[coluna], 0) + 1
    return contagem


def rodar_lote1(regras: dict, lexico_motores: dict) -> list[dict]:
    linhas = []
    for antiga in ler_csv(CATEGORIAS_LOTE1_PATH):
        nova = categorizar_pdf(PDFS_LOTE1_DIR / antiga["arquivo"], regras, lexico_motores)
        nova["rat_numero"] = antiga["rat_numero"]
        nova["categoria_antiga"] = regras["agrupamentos"].get(antiga["categoria_final"], antiga["categoria_final"])
        linhas.append(nova)

    divergencias = [l for l in linhas if l["categoria_sugerida"] != l["categoria_antiga"]]
    print(f"Lote 1: {len(linhas)} RATs, {len(divergencias)} divergência(s) em relação a {CATEGORIAS_LOTE1_PATH.name}")
    for l in divergencias:
        print(f"  RAT {l['rat_numero']}: {l['categoria_antiga']} -> {l['categoria_sugerida']} | {l['trecho_evidencia']}")
    return linhas


def rats_novas_aceitas() -> list[dict]:
    rats_lote1 = {str(int(l["rat_numero"])) for l in ler_csv(MANIFEST_LOTE1_PATH) if l["rat_numero"]}
    vistas: set[str] = set()
    novas = []
    for linha in sorted(ler_csv(MANIFEST_LOTE2_PATH), key=lambda l: l["arquivo"]):
        rat = linha["rat_numero"]
        if linha["bucket"] != "ACEITO" or rat in rats_lote1 or rat in vistas:
            continue
        vistas.add(rat)
        novas.append(linha)
    return novas


def rodar_lote2(regras: dict, lexico_motores: dict) -> list[dict]:
    linhas = []
    for triagem in rats_novas_aceitas():
        linha = categorizar_pdf(PDFS_LOTE2_DIR / triagem["arquivo"], regras, lexico_motores)
        linha["rat_numero"] = triagem["rat_numero"]
        linha["arquivo"] = triagem["arquivo"]
        linha["garantia_procedente"] = triagem["garantia_procedente"]
        linha["qtd_fotos"] = triagem["qtd_fotos_extraidas"]
        linhas.append(linha)

    colunas = [
        "rat_numero",
        "arquivo",
        "categoria_sugerida",
        "categorias_detectadas",
        "categorias_detectadas_originais",
        "categoria_unica",
        "fora_de_escopo_bomba",
        "termos_bomba",
        "origem_relato",
        "trecho_evidencia",
        "garantia_procedente",
        "qtd_fotos",
    ]
    with open(CATEGORIAS_LOTE2_PATH, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=colunas, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(linhas)
    print(f"\nLote 2: {len(linhas)} RATs novas categorizadas em {CATEGORIAS_LOTE2_PATH}")
    return linhas


def imprimir_tabela(lote1: list[dict], lote2: list[dict]) -> None:
    antigas = contar(lote1, "categoria_antiga")
    corrigidas = contar(lote1, "categoria_sugerida")
    novas = contar(lote2, "categoria_sugerida")
    fotos: dict[str, int] = {}
    for linha in lote2:
        fotos[linha["categoria_sugerida"]] = fotos.get(linha["categoria_sugerida"], 0) + int(linha["qtd_fotos"])

    print("\n| Categoria | Lote 1 original | Lote 1 corrigido | Lote 2 novas | Fotos lote 2 |")
    print("|---|---|---|---|---|")
    for categoria in ORDEM_TABELA:
        print(
            f"| {categoria} | {antigas.get(categoria, 0)} | {corrigidas.get(categoria, 0)} "
            f"| {novas.get(categoria, 0)} | {fotos.get(categoria, 0)} |"
        )


def imprimir_amostras(lote2: list[dict]) -> None:
    sorteio = random.Random(SEMENTE_AMOSTRA)
    for grupo in GRUPOS_AMOSTRADOS:
        candidatas = [l for l in lote2 if l["categoria_sugerida"] == grupo]
        print(f"\nAmostra de {grupo} ({len(candidatas)} RATs no lote 2):")
        for linha in sorteio.sample(candidatas, min(AMOSTRAS_POR_GRUPO, len(candidatas))):
            detalhe = f" [{linha['categorias_detectadas']}]" if grupo == MULTIPLAS else ""
            print(f"  RAT {linha['rat_numero']}{detalhe}: {linha['trecho_evidencia']}")


def main() -> None:
    regras = carregar_regras()
    lexico_motores = carregar_lexico()
    fitz.TOOLS.mupdf_display_errors(False)

    lote1 = rodar_lote1(regras, lexico_motores)
    lote2 = rodar_lote2(regras, lexico_motores)
    imprimir_tabela(lote1, lote2)
    imprimir_amostras(lote2)


if __name__ == "__main__":
    main()
