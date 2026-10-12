"""
Categorizacao por tipo de falha dos RATs aceitos na triagem.

Sugere uma categoria (Bobinagem, Rolamento, Rotor, Estator, Carcaça, Outra ou
Não identificada) para cada RAT a partir do relato, usando as palavras-chave
de lexico_categorias.json. O relato e o mesmo de triagem_pdfs.py ("Defeito
reclamado" ou, na falta dele, a analise); quando vem da analise, so a
clausula "Evidencias:" e considerada, porque "Causas provaveis" e texto padrao.

Faz duas coisas:
  1. Lote 1: categoriza os 200 RATs de dados/rats_brutos/ e lista as
     divergencias em relacao a dados/manifest_categorias.csv (nao sobrescreve).
  2. Lote 2: categoriza os RATs aceitos em dados/manifest_lote2.csv que nao
     estao no lote 1 e grava dados/manifest_categorias_lote2.csv.

Nao separa falha de motor de falha de bomba: so categoriza.

Uso:
    backend/.venv/Scripts/python.exe categorizar_rats.py
"""

import csv
import json
import random
import re
import unicodedata
from pathlib import Path

import fitz  # pymupdf

from triagem_lote2 import MANIFEST_PATH as MANIFEST_LOTE2_PATH
from triagem_lote2 import PDFS_DIR as PDFS_LOTE2_DIR
from triagem_pdfs import MANIFEST_PATH as MANIFEST_LOTE1_PATH
from triagem_pdfs import PDFS_DIR as PDFS_LOTE1_DIR
from triagem_pdfs import carregar_lexico, extrair_relato, extrair_texto

RAIZ = Path(__file__).parent
LEXICO_CATEGORIAS_PATH = RAIZ / "lexico_categorias.json"
CATEGORIAS_LOTE1_PATH = RAIZ / "dados" / "manifest_categorias.csv"
CATEGORIAS_LOTE2_PATH = RAIZ / "dados" / "manifest_categorias_lote2.csv"

TAMANHO_TRECHO = 200  # caracteres do trecho de evidencia gravado no manifest
AMOSTRAS_POR_CATEGORIA = 8
CATEGORIAS_AMOSTRADAS = ("Rolamento", "Rotor", "Carcaça", "Outra")
SEMENTE_AMOSTRA = 20261012  # fixa, para a amostra ser reproduzivel

ORDEM_TABELA = ("Bobinagem", "Rolamento", "Rotor", "Estator", "Carcaça", "Outra", "Não identificada")


def carregar_regras() -> tuple[list[tuple[str, re.Pattern]], str]:
    with open(LEXICO_CATEGORIAS_PATH, "r", encoding="utf-8") as f:
        lexico = json.load(f)
    regras = [
        (categoria["nome"], re.compile(r"\b(?:" + "|".join(categoria["termos"]) + r")\b"))
        for categoria in lexico["categorias"]
    ]
    return regras, lexico["categoria_sem_termo"]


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


def categorizar(relato: str, regras: list, sem_termo: str, lexico_motores: dict) -> dict:
    texto = re.sub(r"\s+", " ", clausula_evidencias(relato, lexico_motores)).strip()
    busca = sem_acento(texto.lower())
    exibicao = texto if len(texto) == len(busca) else busca

    achados = [(nome, m) for nome, padrao in regras if (m := padrao.search(busca))]
    if not achados:
        return {
            "categoria_sugerida": sem_termo,
            "termo_encontrado": "",
            "tambem_menciona": "",
            "trecho_evidencia": exibicao[:TAMANHO_TRECHO],
        }

    categoria, m = achados[0]
    inicio = max(0, min(m.start() - TAMANHO_TRECHO // 3, len(exibicao) - TAMANHO_TRECHO))
    return {
        "categoria_sugerida": categoria,
        "termo_encontrado": m.group(0),
        "tambem_menciona": "; ".join(nome for nome, _ in achados[1:]),
        "trecho_evidencia": exibicao[inicio: inicio + TAMANHO_TRECHO],
    }


def categorizar_pdf(caminho_pdf: Path, regras: list, sem_termo: str, lexico_motores: dict) -> dict:
    with fitz.open(caminho_pdf) as doc:
        texto = extrair_texto(doc)
    tem_defeito = any(m in texto for m in lexico_motores["secoes"]["defeito_reclamado"])
    resultado = categorizar(extrair_relato(texto, lexico_motores), regras, sem_termo, lexico_motores)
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


def rodar_lote1(regras: list, sem_termo: str, lexico_motores: dict) -> list[dict]:
    linhas = []
    for antiga in ler_csv(CATEGORIAS_LOTE1_PATH):
        nova = categorizar_pdf(PDFS_LOTE1_DIR / antiga["arquivo"], regras, sem_termo, lexico_motores)
        nova["rat_numero"] = antiga["rat_numero"]
        nova["categoria_antiga"] = antiga["categoria_final"]
        linhas.append(nova)

    divergencias = [l for l in linhas if l["categoria_sugerida"] != l["categoria_antiga"]]
    print(f"Lote 1: {len(linhas)} RATs, {len(divergencias)} divergência(s) em relação a {CATEGORIAS_LOTE1_PATH.name}")
    for l in divergencias:
        print(f"  RAT {l['rat_numero']}: {l['categoria_antiga']} -> {l['categoria_sugerida']} | {l['trecho_evidencia']}")
    return linhas


def rats_novas_aceitas() -> list[dict]:
    """RATs aceitas no lote 2 que nao estao no lote 1; se a mesma RAT aparece em
    mais de um PDF, fica o primeiro em ordem de caminho."""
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


def rodar_lote2(regras: list, sem_termo: str, lexico_motores: dict) -> list[dict]:
    linhas = []
    for triagem in rats_novas_aceitas():
        linha = categorizar_pdf(PDFS_LOTE2_DIR / triagem["arquivo"], regras, sem_termo, lexico_motores)
        linha["rat_numero"] = triagem["rat_numero"]
        linha["arquivo"] = triagem["arquivo"]
        linha["garantia_procedente"] = triagem["garantia_procedente"]
        linha["qtd_fotos"] = triagem["qtd_fotos_extraidas"]
        linhas.append(linha)

    colunas = [
        "rat_numero",
        "arquivo",
        "categoria_sugerida",
        "termo_encontrado",
        "tambem_menciona",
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
    for categoria in CATEGORIAS_AMOSTRADAS:
        candidatas = [l for l in lote2 if l["categoria_sugerida"] == categoria]
        print(f"\nAmostra de {categoria} ({len(candidatas)} RATs no lote 2):")
        for linha in sorteio.sample(candidatas, min(AMOSTRAS_POR_CATEGORIA, len(candidatas))):
            print(f"  RAT {linha['rat_numero']}: {linha['trecho_evidencia']}")


def main() -> None:
    regras, sem_termo = carregar_regras()
    lexico_motores = carregar_lexico()
    fitz.TOOLS.mupdf_display_errors(False)

    lote1 = rodar_lote1(regras, sem_termo, lexico_motores)
    lote2 = rodar_lote2(regras, sem_termo, lexico_motores)
    imprimir_tabela(lote1, lote2)
    imprimir_amostras(lote2)


if __name__ == "__main__":
    main()
