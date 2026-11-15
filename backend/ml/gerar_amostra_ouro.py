"""
Gera a planilha de referencia para rotulagem manual ("amostra ouro").

Sorteia, com semente fixa, RATs aceitas (lotes 1 e 2) que tem relato_bruto
separavel, em 3 estratos de mesmo tamanho:
  E1: rotulo de dados/dataset_v2.csv inclui Rolamento;
  E2: rotulo do dataset e so Bobinagem/Estator, e as regras aplicadas so ao
      relato detectam a categoria;
  E3: as regras aplicadas so ao relato NAO detectam categoria do motor.

Saidas (em dados/, fora do git):
- amostra_ouro.xlsx: aba "Instruções" e aba "Rotulagem", com as RATs em ordem
  embaralhada e SEM o rotulo automatico nem o estrato, para nao influenciar
  quem rotula. Colunas a preencher: bobinagem_estator (S/N), rolamento (S/N),
  sem_falha_de_motor (bomba / motor ok / sem como saber) e observacao.
- amostra_ouro_estratos.csv: estrato e rotulo automatico de cada RAT.

Se a planilha ja existe, o script nao sobrescreve (ela pode ja estar
preenchida); use --forcar para gerar de novo.

Uso:
    backend/.venv/Scripts/python.exe backend/ml/gerar_amostra_ouro.py
"""

import argparse
import csv
import random
import sys
from pathlib import Path

import fitz  # pymupdf
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ))  # categorizar_rats.py e triagem_*.py ficam na raiz do projeto

from categorizar_rats import (  # noqa: E402
    CATEGORIAS_LOTE1_PATH,
    PDFS_LOTE1_DIR,
    PDFS_LOTE2_DIR,
    carregar_regras,
    categorizar,
    ler_csv,
    rats_novas_aceitas,
)
from montar_dataset_v2 import (  # noqa: E402
    FOTOS_LOTE1_DIR,
    FOTOS_LOTE2_DIR,
    extrair_constatacao,
    pastas_fotos_lote2,
    uma_linha,
)
from montar_dataset_v2 import (
    SAIDA as DATASET_PATH,
)
from preparar_texto import extrair_defeito_reclamado, normalizar_layout  # noqa: E402
from triagem_pdfs import carregar_lexico, extrair_texto  # noqa: E402

PLANILHA_PATH = RAIZ / "dados" / "amostra_ouro.xlsx"
ESTRATOS_PATH = RAIZ / "dados" / "amostra_ouro_estratos.csv"

TAMANHO_ESTRATO = 50
SEMENTE = 42
TAMANHO_CONSTATACAO = 800

ABA_INSTRUCOES = "Instruções"
ABA_ROTULAGEM = "Rotulagem"
INSTRUCOES = (
    "Marque S só para o que o laudo diz que foi ENCONTRADO no motor. Ignore frases hipotéticas "
    "('podendo', 'em alguns casos', 'pode ocorrer'). Bobinagem/Estator = bobina queimada, curto entre "
    "espiras, estator danificado. Rolamento = rolamento danificado, travado ou com folga. Pode marcar os "
    "dois. Se não houver falha no motor, deixe os dois em branco e escolha o motivo. Em dúvida, abra o "
    "PDF ou as fotos."
)

# (nome da coluna, largura, lista de opcoes ou None)
COLUNAS_VISIVEIS = (("rat", 9), ("relato_bruto", 50), ("constatacao", 80), ("caminho_pdf", 40), ("pasta_fotos", 40))
COLUNAS_A_PREENCHER = (
    ("bobinagem_estator", 18, ("S", "N")),
    ("rolamento", 12, ("S", "N")),
    ("sem_falha_de_motor", 20, ("bomba", "motor ok", "sem como saber")),
    ("observacao", 40, None),
)


def carregar_candidatas(regras: dict, lexico_motores: dict) -> list[dict]:
    """RATs aceitas dos dois lotes que tem relato_bruto, com o que as regras veem no relato."""
    pastas_lote2 = pastas_fotos_lote2()
    aceitas = [
        (str(int(l["rat_numero"])), 1, PDFS_LOTE1_DIR / l["arquivo"]) for l in ler_csv(CATEGORIAS_LOTE1_PATH)
    ]
    aceitas += [(l["rat_numero"], 2, PDFS_LOTE2_DIR / l["arquivo"]) for l in rats_novas_aceitas()]

    candidatas = []
    for rat, lote, caminho_pdf in aceitas:
        with fitz.open(caminho_pdf) as doc:
            texto = extrair_texto(doc)
        relato = uma_linha(extrair_defeito_reclamado(normalizar_layout(texto)) or "")
        if not relato:
            continue
        pasta = FOTOS_LOTE1_DIR / f"RAT_{rat}" if lote == 1 else FOTOS_LOTE2_DIR / pastas_lote2[rat][0]
        candidatas.append({
            "rat": rat,
            "lote": lote,
            "relato_bruto": relato,
            "constatacao": uma_linha(extrair_constatacao(texto, lexico_motores))[:TAMANHO_CONSTATACAO],
            "caminho_pdf": str(caminho_pdf),
            "pasta_fotos": str(pasta),
            "regras_no_relato": categorizar(relato, regras, lexico_motores),
        })
    return candidatas


def definir_estrato(candidata: dict, dataset: dict[str, dict]) -> str | None:
    no_dataset = dataset.get(candidata["rat"])
    if no_dataset and no_dataset["tem_rolamento"] == "1":
        return "E1"
    if no_dataset and candidata["regras_no_relato"]["categorias_detectadas"]:
        return "E2"
    if not candidata["regras_no_relato"]["categorias_detectadas"]:
        return "E3"
    return None  # as regras detectam Rotor ou Carcaça no relato: fora dos tres estratos


def sortear(candidatas: list[dict], dataset: dict[str, dict]) -> list[dict]:
    por_estrato: dict[str, list[dict]] = {"E1": [], "E2": [], "E3": []}
    for candidata in candidatas:
        estrato = definir_estrato(candidata, dataset)
        if estrato:
            candidata["estrato"] = estrato
            por_estrato[estrato].append(candidata)

    sorteio = random.Random(SEMENTE)
    amostra = []
    for estrato, grupo in por_estrato.items():
        print(f"  {estrato}: {len(grupo)} candidatas, {min(TAMANHO_ESTRATO, len(grupo))} sorteadas")
        amostra += sorteio.sample(sorted(grupo, key=lambda c: int(c["rat"])), min(TAMANHO_ESTRATO, len(grupo)))
    sorteio.shuffle(amostra)  # a ordem da planilha nao pode revelar o estrato
    return amostra


def gravar_planilha(amostra: list[dict]) -> None:
    livro = Workbook()
    instrucoes = livro.active
    instrucoes.title = ABA_INSTRUCOES
    instrucoes["A1"] = "Como rotular"
    instrucoes["A1"].font = Font(bold=True, size=14)
    instrucoes["A3"] = INSTRUCOES
    instrucoes["A3"].alignment = Alignment(wrap_text=True, vertical="top")
    instrucoes.column_dimensions["A"].width = 110
    instrucoes.row_dimensions[3].height = 110

    aba = livro.create_sheet(ABA_ROTULAGEM)
    colunas = list(COLUNAS_VISIVEIS) + [(nome, largura) for nome, largura, _ in COLUNAS_A_PREENCHER]
    aba.append([nome for nome, _ in colunas])
    for indice, (nome, largura) in enumerate(colunas, start=1):
        celula = aba.cell(row=1, column=indice)
        celula.font = Font(bold=True)
        celula.fill = PatternFill("solid", start_color="DDDDDD")
        aba.column_dimensions[celula.column_letter].width = largura
    aba.freeze_panes = "B2"

    for linha in amostra:
        aba.append([linha[nome] for nome, _ in COLUNAS_VISIVEIS])
        numero = aba.max_row
        for indice, (nome, _) in enumerate(COLUNAS_VISIVEIS, start=1):
            celula = aba.cell(row=numero, column=indice)
            celula.alignment = Alignment(wrap_text=True, vertical="top")
            if nome in ("caminho_pdf", "pasta_fotos"):
                celula.hyperlink = Path(linha[nome]).as_uri()
                celula.font = Font(color="0563C1", underline="single")

    ultima = aba.max_row
    for deslocamento, (_, _, opcoes) in enumerate(COLUNAS_A_PREENCHER):
        if not opcoes:
            continue
        letra = aba.cell(row=1, column=len(COLUNAS_VISIVEIS) + 1 + deslocamento).column_letter
        validacao = DataValidation(type="list", formula1='"' + ",".join(opcoes) + '"', allow_blank=True)
        validacao.error = "Escolha uma das opções da lista."
        aba.add_data_validation(validacao)
        validacao.add(f"{letra}2:{letra}{ultima}")

    livro.save(PLANILHA_PATH)


def gravar_estratos(amostra: list[dict], dataset: dict[str, dict]) -> None:
    colunas = ["rat", "estrato", "lote", "no_dataset", "tem_bobinagem_estator", "tem_rolamento", "regras_no_relato"]
    with open(ESTRATOS_PATH, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=colunas)
        writer.writeheader()
        for linha in sorted(amostra, key=lambda l: (l["estrato"], int(l["rat"]))):
            no_dataset = dataset.get(linha["rat"])
            writer.writerow({
                "rat": linha["rat"],
                "estrato": linha["estrato"],
                "lote": linha["lote"],
                "no_dataset": int(no_dataset is not None),
                "tem_bobinagem_estator": no_dataset["tem_bobinagem_estator"] if no_dataset else "",
                "tem_rolamento": no_dataset["tem_rolamento"] if no_dataset else "",
                "regras_no_relato": linha["regras_no_relato"]["categoria_sugerida"],
            })


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--forcar", action="store_true", help="sobrescreve a planilha se ela ja existir")
    args = parser.parse_args()

    if PLANILHA_PATH.exists() and not args.forcar:
        sys.exit(f"{PLANILHA_PATH} já existe e pode estar preenchida. Use --forcar para gerar de novo.")

    regras, lexico_motores = carregar_regras(), carregar_lexico()
    fitz.TOOLS.mupdf_display_errors(False)
    dataset = {l["rat"]: l for l in ler_csv(DATASET_PATH)}

    candidatas = carregar_candidatas(regras, lexico_motores)
    print(f"RATs aceitas com relato_bruto: {len(candidatas)}")
    amostra = sortear(candidatas, dataset)

    gravar_planilha(amostra)
    gravar_estratos(amostra, dataset)

    sem_pdf = sum(not Path(l["caminho_pdf"]).is_file() for l in amostra)
    sem_pasta = sum(not Path(l["pasta_fotos"]).is_dir() for l in amostra)
    print(f"RATs na planilha: {len(amostra)} | PDFs inexistentes: {sem_pdf} | pastas de fotos inexistentes: {sem_pasta}")
    print(f"Planilha salva em: {PLANILHA_PATH}")
    print(f"Estratos salvos em: {ESTRATOS_PATH}")


if __name__ == "__main__":
    main()
