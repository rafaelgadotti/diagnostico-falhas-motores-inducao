"""
Monta o conjunto de treino unificado (lote 1 + lote 2) com rotulos
multi-rotulo de Bobinagem/Estator e Rolamento. Nao treina nada.

Fontes:
- lote 1: os 200 RATs de dados/manifest_categorias.csv (PDFs em
  dados/rats_brutos/, fotos em dados/fotos_brutas/);
- lote 2: os RATs aceitos em dados/manifest_lote2.csv que nao estao no
  lote 1 (PDFs e fotos em D:/diagnostico-motores-dados/).
Cada numero de RAT entra uma vez so.

Regras:
- A categoria vem de categorizar_rats.py (regras de lexico_categorias.json),
  para os dois lotes.
- Fica so o RAT dentro do escopo cujas categorias detectadas estejam todas em
  {Bobinagem/Estator, Rolamento} (inclui "Múltiplas" formadas so por essas
  duas). Saem fora_de_escopo_bomba, Ambígua, Não identificada, Outra e
  qualquer RAT com Rotor ou Carcaça.
- Do lote 1 saem tambem os RATs marcados a mao em manifest_categorias.csv com
  fora_de_escopo_bomba = "sim" ou motor_nao_aberto = "sim".
- relato_bruto e a queixa inicial ("Defeito reclamado"), extraida como em
  preparar_texto.py; texto_constatacao e a analise do analista (so a clausula
  "Evidencias:" quando existe). constatacao_especifica = 1 quando veio dessa
  clausula e 0 quando e o texto padrao da analise.
- Fotos repetidas (mesmo SHA-256) entram uma vez so no dataset inteiro: fica
  a primeira ocorrencia.
- origem_da_categoria diz de onde saem as palavras do rotulo: "constatação"
  (laudo sem relato), "ambos" (a constatacao sozinha daria os mesmos rotulos)
  ou "relato" (so o relato sustenta o rotulo). Serve para evitar
  circularidade ao usar o relato como entrada de um classificador de texto.

Saida: dados/dataset_v2.csv, uma linha por RAT (rat, lote,
tem_bobinagem_estator, tem_rolamento, relato_bruto, texto_constatacao,
constatacao_especifica, origem_da_categoria, qtd_fotos, fotos). "fotos" lista os caminhos separados
por "|": relativos a raiz do projeto no lote 1, absolutos no lote 2.

Uso:
    backend/.venv/Scripts/python.exe backend/ml/montar_dataset_v2.py
"""

import csv
import hashlib
import re
import sys
from pathlib import Path

import fitz  # pymupdf

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ))  # categorizar_rats.py e triagem_*.py ficam na raiz do projeto

from categorizar_rats import (  # noqa: E402
    CATEGORIAS_LOTE1_PATH,
    MANIFEST_LOTE2_PATH,
    PDFS_LOTE1_DIR,
    PDFS_LOTE2_DIR,
    carregar_regras,
    categorizar,
    clausula_evidencias,
    ler_csv,
    rats_novas_aceitas,
)
from preparar_texto import extrair_defeito_reclamado, normalizar_layout  # noqa: E402
from triagem_lote2 import FOTOS_DIR as FOTOS_LOTE2_DIR  # noqa: E402
from triagem_pdfs import carregar_lexico, extrair_relato, extrair_texto  # noqa: E402

FOTOS_LOTE1_DIR = RAIZ / "dados" / "fotos_brutas"
SAIDA = RAIZ / "dados" / "dataset_v2.csv"

BOBINAGEM_ESTATOR = "Bobinagem/Estator"
ROLAMENTO = "Rolamento"
CATEGORIAS_DO_DATASET = {BOBINAGEM_ESTATOR, ROLAMENTO}
SEPARADOR_FOTOS = "|"
MARCACOES_MANUAIS_QUE_EXCLUEM = ("fora_de_escopo_bomba", "motor_nao_aberto")  # colunas de manifest_categorias.csv

COMBINACOES = ("só Bobinagem/Estator", "só Rolamento", "ambos")


def extrair_constatacao(texto: str, lexico_motores: dict) -> str:
    """Analise do analista, sem a queixa inicial: do marcador "Analise do Produto"
    ate "Imagens"/"Conclusao"."""
    inicios = [texto.find(m) for m in lexico_motores["secoes"]["analise_produto"] if m in texto]
    if not inicios:
        return ""
    # a partir da analise nao ha mais "Defeito reclamado", entao extrair_relato devolve a analise
    return extrair_relato(texto[min(inicios):], lexico_motores)


def uma_linha(texto: str) -> str:
    return re.sub(r"\s+", " ", texto).strip()


def fotos_lote1(rat: str) -> list[str]:
    pasta = FOTOS_LOTE1_DIR / f"RAT_{rat}"
    return [f.relative_to(RAIZ).as_posix() for f in sorted(pasta.glob("*")) if f.is_file()]


def pastas_fotos_lote2() -> dict[str, list[str]]:
    """Pastas de fotos de cada RAT aceita no lote 2 (RAT_123, RAT_123__2, ...)."""
    pastas: dict[str, list[str]] = {}
    for linha in sorted(ler_csv(MANIFEST_LOTE2_PATH), key=lambda l: l["arquivo"]):
        if linha["bucket"] == "ACEITO" and linha["pasta_fotos"]:
            pastas.setdefault(linha["rat_numero"], []).append(linha["pasta_fotos"])
    return pastas


def fotos_lote2(rat: str, pastas: dict[str, list[str]]) -> list[str]:
    fotos = []
    for nome_pasta in pastas.get(rat, []):
        pasta = FOTOS_LOTE2_DIR / nome_pasta
        fotos += [f.as_posix() for f in sorted(pasta.glob("*")) if f.is_file()]
    return fotos


def montar_linha(rat: str, lote: int, caminho_pdf: Path, regras: dict, lexico_motores: dict) -> dict | None:
    with fitz.open(caminho_pdf) as doc:
        texto = extrair_texto(doc)

    resultado = categorizar(extrair_relato(texto, lexico_motores), regras, lexico_motores)
    detectadas = set(filter(None, resultado["categorias_detectadas"].split("|")))
    if resultado["fora_de_escopo_bomba"] != "não" or not detectadas or not detectadas <= CATEGORIAS_DO_DATASET:
        return None

    relato_bruto = uma_linha(extrair_defeito_reclamado(normalizar_layout(texto)) or "")
    constatacao = extrair_constatacao(texto, lexico_motores)

    if not relato_bruto:
        origem = "constatação"
    else:
        pela_constatacao = categorizar(constatacao, regras, lexico_motores)["categorias_detectadas"].split("|")
        origem = "ambos" if detectadas <= set(pela_constatacao) else "relato"

    return {
        "rat": rat,
        "lote": lote,
        "tem_bobinagem_estator": int(BOBINAGEM_ESTATOR in detectadas),
        "tem_rolamento": int(ROLAMENTO in detectadas),
        "relato_bruto": relato_bruto,
        "texto_constatacao": uma_linha(clausula_evidencias(constatacao, lexico_motores)),
        "constatacao_especifica": int(any(m in constatacao for m in lexico_motores["secoes"]["evidencias"])),
        "origem_da_categoria": origem,
    }


def caminho_no_disco(caminho: str) -> Path:
    return Path(caminho) if Path(caminho).is_absolute() else RAIZ / caminho


def deduplicar_fotos(linhas: list[dict]) -> int:
    """Tira as fotos repetidas (mesmo SHA-256), mantendo a primeira ocorrencia no
    dataset inteiro. Devolve quantas foram removidas."""
    vistos: set[str] = set()
    removidas = 0
    for linha in linhas:
        unicas = []
        for caminho in linha["fotos"]:
            sha = hashlib.sha256(caminho_no_disco(caminho).read_bytes()).hexdigest()
            if sha in vistos:
                removidas += 1
                continue
            vistos.add(sha)
            unicas.append(caminho)
        linha["fotos"] = unicas
    return removidas


def montar_dataset() -> list[dict]:
    regras = carregar_regras()
    lexico_motores = carregar_lexico()
    fitz.TOOLS.mupdf_display_errors(False)

    lote1 = ler_csv(CATEGORIAS_LOTE1_PATH)
    marcadas = {
        str(int(l["rat_numero"])): [c for c in MARCACOES_MANUAIS_QUE_EXCLUEM if l[c] == "sim"]
        for l in lote1
        if any(l[c] == "sim" for c in MARCACOES_MANUAIS_QUE_EXCLUEM)
    }
    candidatos = [(str(int(l["rat_numero"])), 1, PDFS_LOTE1_DIR / l["arquivo"]) for l in lote1]
    candidatos += [(l["rat_numero"], 2, PDFS_LOTE2_DIR / l["arquivo"]) for l in rats_novas_aceitas()]

    pastas_lote2 = pastas_fotos_lote2()
    vistos: set[str] = set()
    linhas = []
    for rat, lote, caminho_pdf in candidatos:
        if rat in vistos:  # cada numero de RAT entra uma vez so (o lote 1 tem prioridade)
            continue
        vistos.add(rat)
        linha = montar_linha(rat, lote, caminho_pdf, regras, lexico_motores)
        if linha is None:
            continue
        if lote == 1 and rat in marcadas:
            print(f"  RAT {rat} removida por marcação manual: {', '.join(marcadas[rat])} = sim")
            continue
        linha["fotos"] = fotos_lote1(rat) if lote == 1 else fotos_lote2(rat, pastas_lote2)
        linhas.append(linha)

    removidas = deduplicar_fotos(linhas)
    for linha in linhas:
        linha["qtd_fotos"] = len(linha["fotos"])
        linha["fotos"] = SEPARADOR_FOTOS.join(linha["fotos"])

    print(f"RATs candidatas: {len(vistos)} | no dataset: {len(linhas)}")
    print(f"RATs do lote 1 com marcação manual: {len(marcadas)} ({', '.join(sorted(marcadas))})")
    print(f"Fotos repetidas removidas (SHA-256): {removidas}")
    return linhas


def combinacao(linha: dict) -> str:
    bobinagem, rolamento = int(linha["tem_bobinagem_estator"]), int(linha["tem_rolamento"])
    if bobinagem and rolamento:
        return "ambos"
    return "só Bobinagem/Estator" if bobinagem else "só Rolamento"


def conferir_fotos(linhas: list[dict]) -> tuple[int, int, int]:
    """Confere no disco cada caminho gravado no CSV. Devolve (caminhos, inexistentes, RATs sem foto)."""
    total = inexistentes = sem_foto = 0
    for linha in linhas:
        caminhos = [c for c in linha["fotos"].split(SEPARADOR_FOTOS) if c]
        sem_foto += not caminhos
        for caminho in caminhos:
            total += 1
            inexistentes += not caminho_no_disco(caminho).is_file()
    return total, inexistentes, sem_foto


def imprimir_resumo(linhas: list[dict]) -> None:
    def soma(lote: int | None, combo: str, campo: str | None = None, so_com_relato: bool = False) -> int:
        total = 0
        for l in linhas:
            if combinacao(l) != combo or (lote is not None and int(l["lote"]) != lote):
                continue
            if so_com_relato and not l["relato_bruto"]:
                continue
            total += int(l[campo]) if campo else 1
        return total

    print("\n| Combinação | Lote 1 RATs | Lote 1 fotos | Lote 2 RATs | Lote 2 fotos | Total RATs | Total fotos |")
    print("|---|---|---|---|---|---|---|")
    totais = [0] * 6
    for combo in COMBINACOES:
        valores = [soma(lote, combo, campo) for lote in (1, 2, None) for campo in (None, "qtd_fotos")]
        totais = [a + b for a, b in zip(totais, valores)]
        print(f"| {combo} | " + " | ".join(str(v) for v in valores) + " |")
    print("| TOTAL | " + " | ".join(str(v) for v in totais) + " |")

    print("\n| Combinação | RATs | com relato_bruto | origem: relato | origem: ambos | origem: constatação |")
    print("|---|---|---|---|---|---|")
    for combo in COMBINACOES:
        do_combo = [l for l in linhas if combinacao(l) == combo]
        origens = [sum(l["origem_da_categoria"] == o for l in do_combo) for o in ("relato", "ambos", "constatação")]
        print(
            f"| {combo} | {len(do_combo)} | {soma(None, combo, so_com_relato=True)} | "
            + " | ".join(str(o) for o in origens) + " |"
        )


def main() -> None:
    linhas = montar_dataset()

    colunas = [
        "rat",
        "lote",
        "tem_bobinagem_estator",
        "tem_rolamento",
        "relato_bruto",
        "texto_constatacao",
        "constatacao_especifica",
        "origem_da_categoria",
        "qtd_fotos",
        "fotos",
    ]
    with open(SAIDA, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=colunas)
        writer.writeheader()
        writer.writerows(linhas)

    gravadas = ler_csv(SAIDA)  # confere o que ficou gravado, nao o que esta em memoria
    imprimir_resumo(gravadas)

    total, inexistentes, sem_foto = conferir_fotos(gravadas)
    print(f"\nCaminhos de foto listados: {total} | inexistentes: {inexistentes} | RATs sem nenhuma foto: {sem_foto}")
    print(f"Tabela salva em: {SAIDA}")


if __name__ == "__main__":
    main()
