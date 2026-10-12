"""
Triagem do lote 2 de Laudos Tecnicos (RATs) da Famac Motobombas.

Versao adaptada de triagem_pdfs.py para o lote completo, que fica fora do
projeto (em D:) por causa do tamanho. Diferencas em relacao ao original:
  - varre a pasta de entrada recursivamente (subpastas de ano/mes);
  - compara o numero da RAT (nome x conteudo) como inteiro, ignorando zeros
    a esquerda;
  - reconhece "RAT" no nome do arquivo sem diferenciar maiusculas/minusculas,
    incluindo as variacoes "RAT-e 123" e "RAT. 123";
  - PDF corrompido/ilegivel vira uma linha com bucket ERRO no manifest, em
    vez de abortar a execucao;
  - a coluna "arquivo" guarda o caminho relativo a pasta de entrada;
  - as fotos vao para uma pasta propria do lote 2, tambem em D:.

Uso:
    backend/.venv/Scripts/python.exe triagem_lote2.py
"""

import csv
import re
import time
from pathlib import Path

import fitz  # pymupdf

from triagem_pdfs import (
    MIN_CHARS_TEXTO,
    carregar_lexico,
    classificar,
    eh_relacionado_a_motor,
    extrair_garantia,
    extrair_relato,
    extrair_texto,
)

RAIZ = Path(__file__).parent
DADOS_LOTE2 = Path("D:/diagnostico-motores-dados")
PDFS_DIR = DADOS_LOTE2 / "lote2_bruto"
FOTOS_DIR = DADOS_LOTE2 / "fotos_lote2"
MANIFEST_PATH = RAIZ / "dados" / "manifest_lote2.csv"

REGEX_RAT_NOME = re.compile(r"\bRAT(?:-e)?\.?\s*(\d{3,7})", re.IGNORECASE)


def normalizar_rat(numero: str | None) -> str | None:
    """'04353' e '4353' sao a mesma RAT."""
    return str(int(numero)) if numero is not None else None


def extrair_rat_numero(nome_arquivo: str, texto: str, lexico: dict) -> tuple[str | None, str | None]:
    m_nome = REGEX_RAT_NOME.search(nome_arquivo)
    m_conteudo = re.search(lexico["identificacao_rat"]["regex_conteudo"], texto)
    rat_nome = normalizar_rat(m_nome.group(1)) if m_nome else None
    rat_conteudo = normalizar_rat(m_conteudo.group(1)) if m_conteudo else None
    return rat_nome, rat_conteudo


def extrair_fotos(doc: fitz.Document, pasta_rat: Path, lexico: dict) -> int:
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

    pasta_rat.mkdir(parents=True, exist_ok=True)

    qtd = 0
    for xref in sorted(xrefs_fotos):
        qtd += 1
        dados_img = doc.extract_image(xref)
        ext = dados_img["ext"]
        destino = pasta_rat / f"foto_{qtd:02d}.{ext}"
        destino.write_bytes(dados_img["image"])
    return qtd


def pasta_de_fotos(rat_numero: str, pastas_usadas: dict[str, int]) -> Path:
    """Mais de um PDF pode trazer a mesma RAT; do segundo em diante a pasta
    ganha sufixo (RAT_123__2) para nao sobrescrever as fotos do primeiro."""
    ordem = pastas_usadas.get(rat_numero, 0) + 1
    sufixo = "" if ordem == 1 else f"__{ordem}"
    return FOTOS_DIR / f"RAT_{rat_numero}{sufixo}"


def processar_pdf(caminho_pdf: Path, lexico: dict, pastas_usadas: dict[str, int]) -> dict:
    with fitz.open(caminho_pdf) as doc:
        texto = extrair_texto(doc)
        tem_texto = len(texto.strip()) >= MIN_CHARS_TEXTO

        rat_nome, rat_conteudo = extrair_rat_numero(caminho_pdf.name, texto, lexico)
        rat_numero = rat_conteudo or rat_nome

        motor_relacionado = eh_relacionado_a_motor(texto, lexico) if tem_texto else False
        relato = extrair_relato(texto, lexico) if tem_texto else ""
        garantia = extrair_garantia(texto, lexico) if tem_texto else "Não identificado"

        qtd_fotos = 0
        pasta_fotos = ""
        if rat_numero is not None:
            pasta_rat = pasta_de_fotos(rat_numero, pastas_usadas)
            qtd_fotos = extrair_fotos(doc, pasta_rat, lexico)
            if qtd_fotos:
                pastas_usadas[rat_numero] = pastas_usadas.get(rat_numero, 0) + 1
                pasta_fotos = pasta_rat.name

    bucket, motivo = classificar(tem_texto, motor_relacionado, rat_nome, rat_conteudo, qtd_fotos, garantia)

    return {
        "rat_numero": rat_numero or "",
        "bucket": bucket,
        "tem_camada_de_texto": tem_texto,
        "qtd_fotos_extraidas": qtd_fotos,
        "pasta_fotos": pasta_fotos,
        "garantia_procedente": garantia,
        "motivo_bucket": motivo,
        "_relato": relato,  # não vai pro manifest; util para inspecao manual
    }


def linha_de_erro(erro: Exception) -> dict:
    return {
        "rat_numero": "",
        "bucket": "ERRO",
        "tem_camada_de_texto": "",
        "qtd_fotos_extraidas": 0,
        "pasta_fotos": "",
        "garantia_procedente": "",
        "motivo_bucket": f"Erro ao ler o PDF: {type(erro).__name__}: {erro}",
    }


def main() -> None:
    inicio = time.perf_counter()
    lexico = carregar_lexico()
    FOTOS_DIR.mkdir(parents=True, exist_ok=True)
    fitz.TOOLS.mupdf_display_errors(False)  # os erros ja vao para o manifest

    arquivos = sorted(p for p in PDFS_DIR.rglob("*") if p.is_file())
    pdfs = [p for p in arquivos if p.suffix.lower() == ".pdf"]
    ignorados: dict[str, int] = {}
    for p in arquivos:
        if p.suffix.lower() != ".pdf":
            ext = p.suffix.lower() or "(sem extensão)"
            ignorados[ext] = ignorados.get(ext, 0) + 1

    pastas_usadas: dict[str, int] = {}
    linhas = []
    for i, pdf in enumerate(pdfs, start=1):
        try:
            linha = processar_pdf(pdf, lexico, pastas_usadas)
        except Exception as erro:
            linha = linha_de_erro(erro)
        linha["arquivo"] = pdf.relative_to(PDFS_DIR).as_posix()
        linhas.append(linha)
        if i % 500 == 0:
            print(f"  ... {i}/{len(pdfs)} PDFs", flush=True)

    colunas = [
        "rat_numero",
        "arquivo",
        "bucket",
        "tem_camada_de_texto",
        "qtd_fotos_extraidas",
        "pasta_fotos",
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
    for bucket in ("ACEITO", "REVISAR", "ESCANEADO", "REJEITADO", "ERRO"):
        print(f"  {bucket}: {resumo.get(bucket, 0)}")
    print(f"Arquivos não-PDF ignorados: {sum(ignorados.values())}")
    for ext, qtd in sorted(ignorados.items(), key=lambda item: -item[1]):
        print(f"  {ext}: {qtd}")
    print(f"Tempo total: {time.perf_counter() - inicio:.1f} s")
    print(f"Manifest gerado em: {MANIFEST_PATH}")


if __name__ == "__main__":
    main()
