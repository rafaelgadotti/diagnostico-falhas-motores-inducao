"""
Triagem dos Laudos Tecnicos (RATs) da Famac Motobombas.

Le cada PDF em dados/rats_brutos/, extrai numero da RAT, relato, fotos e
decisao de garantia, classifica em um bucket (ACEITO/REVISAR/ESCANEADO/
REJEITADO) e gera dados/manifest.csv com o resumo.

Uso:
    backend/.venv/Scripts/python.exe triagem_pdfs.py
"""

import csv
import json
import re
from pathlib import Path

import fitz  # pymupdf

RAIZ = Path(__file__).parent
PDFS_DIR = RAIZ / "dados" / "rats_brutos"
FOTOS_DIR = RAIZ / "dados" / "fotos_brutas"
MANIFEST_PATH = RAIZ / "dados" / "manifest.csv"
LEXICO_PATH = RAIZ / "lexico_motores.json"

MIN_CHARS_TEXTO = 30  # abaixo disso, consideramos que o PDF nao tem camada de texto (escaneado)
JANELA_NEGACAO_CHARS = 20  # quantos caracteres antes de uma frase positiva de garantia procuramos uma negacao


def carregar_lexico() -> dict:
    with open(LEXICO_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def extrair_texto(doc: fitz.Document) -> str:
    return "".join(page.get_text() for page in doc)


def extrair_rat_numero(nome_arquivo: str, texto: str, lexico: dict) -> tuple[str | None, str | None]:
    m_nome = re.search(lexico["identificacao_rat"]["regex_nome_arquivo"], nome_arquivo)
    m_conteudo = re.search(lexico["identificacao_rat"]["regex_conteudo"], texto)
    rat_nome = m_nome.group(1) if m_nome else None
    rat_conteudo = m_conteudo.group(1) if m_conteudo else None
    return rat_nome, rat_conteudo


def _primeiro_indice(texto: str, marcadores: list[str]) -> int | None:
    indices = [texto.find(m) for m in marcadores if texto.find(m) != -1]
    return min(indices) if indices else None


def extrair_relato(texto: str, lexico: dict) -> str:
    secoes = lexico["secoes"]
    fim_marcadores = secoes["analise_produto"] + secoes["imagens"] + secoes["conclusao"]

    idx_defeito = _primeiro_indice(texto, secoes["defeito_reclamado"])
    if idx_defeito is not None:
        inicio = idx_defeito + len(next(m for m in secoes["defeito_reclamado"] if texto.find(m) == idx_defeito))
        fim = _primeiro_indice(texto[inicio:], secoes["analise_produto"])
        trecho = texto[inicio: inicio + fim] if fim is not None else texto[inicio: inicio + 500]
        return trecho.strip()

    idx_analise = _primeiro_indice(texto, secoes["analise_produto"])
    if idx_analise is not None:
        marcador = next(m for m in secoes["analise_produto"] if texto.find(m) == idx_analise)
        inicio = idx_analise + len(marcador)
        fim = _primeiro_indice(texto[inicio:], secoes["imagens"] + secoes["conclusao"])
        trecho = texto[inicio: inicio + fim] if fim is not None else texto[inicio: inicio + 800]
        return trecho.strip()

    return ""


def normalizar_texto(texto: str) -> str:
    """Remove quebras de linha (inclusive hifenizacao de fim de linha) para permitir
    busca de frases que o PyMuPDF extrai quebradas em varias linhas."""
    sem_hifen = re.sub(r"-\s*\n\s*", "", texto)
    return re.sub(r"\s+", " ", sem_hifen).lower()


def _esta_negada(texto_normalizado: str, inicio_frase: int, negacoes: list[str]) -> bool:
    janela = texto_normalizado[max(0, inicio_frase - JANELA_NEGACAO_CHARS): inicio_frase]
    return any(re.search(rf"\b{re.escape(negacao)}\b", janela) for negacao in negacoes)


def extrair_garantia(texto: str, lexico: dict) -> str:
    texto_normalizado = normalizar_texto(texto)
    if any(frase in texto_normalizado for frase in lexico["garantia"]["negativo"]):
        return "Não"

    # Uma frase positiva so vale como "Sim" se nao vier logo depois de uma negacao
    # ("nao se caracteriza garantia", "nao sera coberto pela garantia").
    negacoes = lexico["garantia"]["negacoes"]
    achou_negada = False
    for frase in lexico["garantia"]["positivo"]:
        for m in re.finditer(re.escape(frase), texto_normalizado):
            if not _esta_negada(texto_normalizado, m.start(), negacoes):
                return "Sim"
            achou_negada = True

    return "Não" if achou_negada else "Não identificado"


def eh_relacionado_a_motor(texto: str, lexico: dict) -> bool:
    texto_normalizado = normalizar_texto(texto)
    return any(termo in texto_normalizado for termo in lexico["termos_motor"])


def extrair_fotos(doc: fitz.Document, rat_numero: str, lexico: dict) -> int:
    dimensoes_letterhead = {tuple(d) for d in lexico["letterhead_imagens"]["dimensoes_conhecidas"]}

    xref_paginas: dict[int, set[int]] = {}
    xref_dims: dict[int, tuple[int, int]] = {}
    for num_pagina, page in enumerate(doc):
        for img in page.get_images(full=True):
            xref = img[0]
            xref_dims[xref] = (img[2], img[3])
            xref_paginas.setdefault(xref, set()).add(num_pagina)

    xrefs_fotos = [
        xref
        for xref, paginas in xref_paginas.items()
        if len(paginas) == 1 and xref_dims[xref] not in dimensoes_letterhead
    ]

    if not xrefs_fotos:
        return 0

    pasta_rat = FOTOS_DIR / f"RAT_{rat_numero}"
    pasta_rat.mkdir(parents=True, exist_ok=True)

    qtd = 0
    for xref in sorted(xrefs_fotos):
        qtd += 1
        dados_img = doc.extract_image(xref)
        ext = dados_img["ext"]
        destino = pasta_rat / f"foto_{qtd:02d}.{ext}"
        destino.write_bytes(dados_img["image"])
    return qtd


def classificar(
    tem_texto: bool,
    motor_relacionado: bool,
    rat_nome: str | None,
    rat_conteudo: str | None,
    qtd_fotos: int,
    garantia: str,
) -> tuple[str, str]:
    if not tem_texto:
        return "ESCANEADO", "PDF sem camada de texto extraível"

    if not motor_relacionado:
        return "REJEITADO", "RAT não trata de falha em motor/motobomba"

    if rat_conteudo is None:
        return "REVISAR", "Número da RAT não encontrado no conteúdo do PDF"

    if rat_nome is not None and rat_nome != rat_conteudo:
        return "REVISAR", f"Número da RAT diverge entre nome do arquivo ({rat_nome}) e conteúdo ({rat_conteudo})"

    if qtd_fotos == 0:
        return "REVISAR", "Nenhuma foto extraída do PDF"

    if garantia == "Não identificado":
        return "REVISAR", "Decisão de garantia não identificada no texto"

    return "ACEITO", "Estrutura reconhecida; RAT, relato, fotos e decisão de garantia extraídos com sucesso"


def processar_pdf(caminho_pdf: Path, lexico: dict) -> dict:
    doc = fitz.open(caminho_pdf)
    texto = extrair_texto(doc)
    tem_texto = len(texto.strip()) >= MIN_CHARS_TEXTO

    rat_nome, rat_conteudo = extrair_rat_numero(caminho_pdf.name, texto, lexico)
    rat_numero = rat_conteudo or rat_nome

    motor_relacionado = eh_relacionado_a_motor(texto, lexico) if tem_texto else False
    relato = extrair_relato(texto, lexico) if tem_texto else ""
    garantia = extrair_garantia(texto, lexico) if tem_texto else "Não identificado"

    qtd_fotos = 0
    if rat_numero is not None:
        qtd_fotos = extrair_fotos(doc, rat_numero, lexico)

    doc.close()

    bucket, motivo = classificar(tem_texto, motor_relacionado, rat_nome, rat_conteudo, qtd_fotos, garantia)

    return {
        "rat_numero": rat_numero or "",
        "arquivo": caminho_pdf.name,
        "bucket": bucket,
        "tem_camada_de_texto": tem_texto,
        "qtd_fotos_extraidas": qtd_fotos,
        "garantia_procedente": garantia,
        "motivo_bucket": motivo,
        "_relato": relato,  # não vai pro manifest; util para inspecao manual
    }


def main() -> None:
    lexico = carregar_lexico()
    FOTOS_DIR.mkdir(parents=True, exist_ok=True)

    pdfs = sorted(PDFS_DIR.glob("*.pdf"))
    linhas = [processar_pdf(pdf, lexico) for pdf in pdfs]

    colunas = [
        "rat_numero",
        "arquivo",
        "bucket",
        "tem_camada_de_texto",
        "qtd_fotos_extraidas",
        "garantia_procedente",
        "motivo_bucket",
    ]
    with open(MANIFEST_PATH, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=colunas, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(linhas)

    resumo: dict[str, int] = {}
    for linha in linhas:
        resumo[linha["bucket"]] = resumo.get(linha["bucket"], 0) + 1

    print(f"Total de PDFs processados: {len(linhas)}")
    for bucket in ("ACEITO", "REVISAR", "ESCANEADO", "REJEITADO"):
        print(f"  {bucket}: {resumo.get(bucket, 0)}")
    print(f"Manifest gerado em: {MANIFEST_PATH}")


if __name__ == "__main__":
    main()
