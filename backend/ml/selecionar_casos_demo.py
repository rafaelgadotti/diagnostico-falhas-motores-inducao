"""Seleciona RATs candidatas a casos de demonstracao. SOMENTE LEITURA.

Nao grava nada no banco nem altera dados existentes; so cria, em dados/:
  - casos_demo_candidatos.csv
  - casos_demo_excluir_do_treino.csv (so a coluna rat; criado vazio, nao sobrescreve)

Reaproveita as regras de categorizar_rats.py e a montagem de montar_dataset_v2.py
(importadas, nao alteradas). Os resultados do OCR vem de
D:\\diagnostico-motores-dados\\ocr_etiqueta\\resultados.csv.

Uso (de dentro de backend/): python ml/selecionar_casos_demo.py
"""

import csv
import random
import re
import sys
from pathlib import Path

import fitz  # pymupdf

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from categorizar_rats import (  # noqa: E402
    CATEGORIAS_LOTE1_PATH,
    PDFS_LOTE1_DIR,
    PDFS_LOTE2_DIR,
    SEPARADOR_FRASE,
    carregar_regras,
    categorizar,
    clausula_evidencias,
    ler_csv,
    rats_novas_aceitas,
    sem_acento,
)
from montar_dataset_v2 import (  # noqa: E402
    SAIDA as DATASET,
)
from montar_dataset_v2 import (
    extrair_constatacao,  # noqa: F401  (mantido por clareza da origem das regras)
    fotos_lote1,
    fotos_lote2,
    pastas_fotos_lote2,
    uma_linha,
)
from preparar_texto import extrair_defeito_reclamado, normalizar_layout  # noqa: E402
from triagem_pdfs import carregar_lexico, extrair_relato, extrair_texto  # noqa: E402

RESULTADOS_OCR = Path(r"D:\diagnostico-motores-dados\ocr_etiqueta\resultados.csv")
SAIDA_CANDIDATOS = RAIZ / "dados" / "casos_demo_candidatos.csv"
SAIDA_EXCLUIR = RAIZ / "dados" / "casos_demo_excluir_do_treino.csv"

SEMENTE = 42
MIN_RELATO = 30
MIN_OUTRAS_FOTOS = 2
ALVO = {"Bobinagem/Estator": 7, "Rolamento": 7, "Rotor": 3, "Carcaça": 3}
CATEGORIAS = tuple(ALVO)
MARCACOES_MANUAIS = ("fora_de_escopo_bomba", "motor_nao_aberto")

ETIQUETA_OCR = "OCR validado"
ETIQUETA_MAO = "etiqueta não identificada: escolher à mão"

RE_CODIGO = re.compile(r"(?<!\d)(\d{4})\.(\d{4})(?!\d)")
RE_CLIENTE = re.compile(r"O cliente\s+(.{1,120}?)\s+alega")
RE_OP_LABEL = re.compile(r"N[º°o.]?\s*da\s*OP\b[\s:.\-]*(\d{4,10})(?!\d)", re.IGNORECASE)
RE_OP_GENERICO = re.compile(r"(?<![A-Za-z0-9])OP\s*[:.\-]?\s*(\d{4,10})(?!\d)", re.IGNORECASE)

MARCADORES_HIPOTESE = None  # carregado no main


def marcadores_hipotese() -> re.Pattern:
    import json

    with open(RAIZ / "lexico_hipoteticas.json", encoding="utf-8") as f:
        lista = json.load(f)["marcadores"]
    return re.compile(r"\b(?:" + "|".join(re.escape(m) for m in lista) + r")\b")


def frases(texto: str) -> list[str]:
    limites = [0] + [m.end() for m in SEPARADOR_FRASE.finditer(texto)] + [len(texto)]
    return [texto[a:b].strip() for a, b in zip(limites, limites[1:]) if texto[a:b].strip()]


def categorias(texto: str, regras: dict, lexico: dict) -> set[str]:
    return set(filter(None, categorizar(texto, regras, lexico)["categorias_detectadas"].split("|")))


def analisar_pdf(rat: str, lote: int, caminho: Path, regras: dict, lexico: dict, hip: re.Pattern) -> dict:
    with fitz.open(caminho) as doc:
        texto = extrair_texto(doc)
    relato_extraido = extrair_relato(texto, lexico)
    res = categorizar(relato_extraido, regras, lexico)
    detectadas = set(filter(None, res["categorias_detectadas"].split("|")))

    # frase hipotetica: se o rotulo muda ao descartar as frases com marcador de hipotese
    base = re.sub(r"\s+", " ", clausula_evidencias(relato_extraido, lexico)).strip()
    todas = frases(base)
    hipoteticas = [f for f in todas if hip.search(sem_acento(f.lower()))]
    hipotetica = False
    if hipoteticas:
        sem_hip = " ".join(f for f in todas if f not in hipoteticas)
        hipotetica = categorias(sem_hip, regras, lexico) != detectadas

    plano = re.sub(r"\s+", " ", texto)
    cliente = RE_CLIENTE.search(plano)
    op_pdf = RE_OP_LABEL.search(plano) or RE_OP_GENERICO.search(plano)
    return {
        "rat": rat,
        "lote": lote,
        "pdf": caminho,
        "detectadas": detectadas,
        "categoria_unica": res["categoria_unica"],
        "fora_de_escopo": res["fora_de_escopo_bomba"],
        "hipotetica": hipotetica,
        "relato_bruto": uma_linha(extrair_defeito_reclamado(normalizar_layout(texto)) or ""),
        "codigos_pdf": {f"{m.group(1)}.{m.group(2)}" for m in RE_CODIGO.finditer(texto)},
        "cliente": cliente.group(1).strip() if cliente else "",
        "op_pdf": op_pdf.group(1) if op_pdf else "",
    }


def caminho_no_disco(c: str) -> Path:
    p = Path(c)
    return p if p.is_absolute() else RAIZ / p


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    fitz.TOOLS.mupdf_display_errors(False)
    regras, lexico, hip = carregar_regras(), carregar_lexico(), marcadores_hipotese()

    # --- universo: RATs aceitas (mesma lista de montar_dataset_v2)
    lote1 = ler_csv(CATEGORIAS_LOTE1_PATH)
    manual = {
        str(int(l["rat_numero"])): [c for c in MARCACOES_MANUAIS if l[c] == "sim"]
        for l in lote1
        if any(l[c] == "sim" for c in MARCACOES_MANUAIS)
    }
    candidatos = [(str(int(l["rat_numero"])), 1, PDFS_LOTE1_DIR / l["arquivo"]) for l in lote1]
    candidatos += [(l["rat_numero"], 2, PDFS_LOTE2_DIR / l["arquivo"]) for l in rats_novas_aceitas()]

    dataset = {r["rat"]: r for r in ler_csv(DATASET)}  # os 758 (fotos ja sem repeticao)
    pastas2 = pastas_fotos_lote2()

    vistos, infos = set(), {}
    for rat, lote, pdf in candidatos:
        if rat in vistos:
            continue
        vistos.add(rat)
        try:
            infos[rat] = analisar_pdf(rat, lote, pdf, regras, lexico, hip)
        except Exception as e:  # PDF que nao abre: registra e segue
            print(f"  RAT {rat}: PDF nao analisado ({type(e).__name__})")
    print(f"RATs aceitas analisadas: {len(infos)} | RATs do dataset: {len(dataset)}")

    # --- OCR por RAT
    ocr_por_foto = {}
    if RESULTADOS_OCR.exists():
        for l in ler_csv(RESULTADOS_OCR):
            ocr_por_foto[l["caminho"]] = l
    else:
        print("AVISO: resultados.csv do OCR nao encontrado; nenhuma etiqueta sera validada.")

    def fotos_da_rat(info: dict) -> list[str]:
        rat = info["rat"]
        if rat in dataset:
            return [c for c in dataset[rat]["fotos"].split("|") if c]
        return fotos_lote1(rat) if info["lote"] == 1 else fotos_lote2(rat, pastas2)

    def etiqueta_validada(info: dict, fotos: list[str]):
        for caminho in fotos:
            l = ocr_por_foto.get(caminho)
            if not l or l["erro"]:
                continue
            lidos = [c for c in l["codigos"].split(";") if c]
            ops = [o for o in l["ops"].split(";") if o]
            iguais = [c for c in lidos if c in info["codigos_pdf"]]
            if iguais and ops:
                return caminho, iguais[0], ops[0]
        return None

    # --- elegiveis
    elegiveis: dict[str, list[dict]] = {c: [] for c in CATEGORIAS}
    motivos = {"fora de escopo/ambígua": 0, "marcação manual": 0, "hipotética": 0,
               "relato curto": 0, "categoria não clara": 0, "poucas fotos": 0}
    for rat, info in infos.items():
        if rat in manual and info["lote"] == 1:
            motivos["marcação manual"] += 1
            continue
        if info["fora_de_escopo"] != "não":
            motivos["fora de escopo/ambígua"] += 1
            continue
        det = info["detectadas"]
        if len(det) != 1 or next(iter(det)) not in CATEGORIAS:
            motivos["categoria não clara"] += 1
            continue
        categoria = next(iter(det))
        if info["hipotetica"]:
            motivos["hipotética"] += 1
            continue
        if len(info["relato_bruto"]) < MIN_RELATO:
            motivos["relato curto"] += 1
            continue
        fotos = fotos_da_rat(info)
        fotos = [f for f in fotos if caminho_no_disco(f).is_file()]
        validada = etiqueta_validada(info, fotos)
        if validada:
            etiqueta, codigo, op = validada
            outras = [f for f in fotos if f != etiqueta]
            if len(outras) < MIN_OUTRAS_FOTOS:
                motivos["poucas fotos"] += 1
                continue
            origem = ETIQUETA_OCR
        else:
            if len(fotos) < MIN_OUTRAS_FOTOS + 1:  # etiqueta a identificar + 2 outras
                motivos["poucas fotos"] += 1
                continue
            etiqueta, codigo, op, outras, origem = "", "", "", fotos, ETIQUETA_MAO
        elegiveis[categoria].append({
            "rat": rat, "lote": info["lote"], "categoria": categoria, "cliente": info["cliente"],
            "relato_bruto": info["relato_bruto"], "codigo": codigo, "op": op,
            "foto_etiqueta": etiqueta, "outras_fotos": " | ".join(outras),
            "caminho_pdf_original": str(info["pdf"]), "origem_do_codigo": origem,
            "qtd_fotos": len(outras) + (1 if etiqueta else 0),
        })

    print("\nElegíveis por categoria (total | com etiqueta validada pelo OCR):")
    for c in CATEGORIAS:
        print(f"  {c}: {len(elegiveis[c])} | {sum(x['origem_do_codigo'] == ETIQUETA_OCR for x in elegiveis[c])}")
    print("Descartadas por critério:", motivos)

    # --- selecao: validadas primeiro; sorteio com semente fixa
    rng = random.Random(SEMENTE)
    escolhidas = []
    for c in CATEGORIAS:
        validadas = [x for x in elegiveis[c] if x["origem_do_codigo"] == ETIQUETA_OCR]
        resto = [x for x in elegiveis[c] if x["origem_do_codigo"] != ETIQUETA_OCR]
        rng.shuffle(validadas)
        rng.shuffle(resto)
        escolhidas += (validadas + resto)[: ALVO[c]]

    colunas = ["rat", "lote", "categoria", "cliente", "relato_bruto", "codigo", "op",
               "foto_etiqueta", "outras_fotos", "caminho_pdf_original", "origem_do_codigo", "qtd_fotos"]
    with open(SAIDA_CANDIDATOS, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=colunas)
        w.writeheader()
        w.writerows(escolhidas)

    if not SAIDA_EXCLUIR.exists():  # nao sobrescreve o que o usuario preencher
        with open(SAIDA_EXCLUIR, "w", encoding="utf-8", newline="") as f:
            csv.writer(f).writerow(["rat"])

    print(f"\nCandidatas gravadas: {len(escolhidas)} em {SAIDA_CANDIDATOS}")
    print("\n| rat | categoria | fotos | código | OP | origem | relato (150 car.) |")
    print("|---|---|---|---|---|---|---|")
    for x in escolhidas:
        origem = "OCR" if x["origem_do_codigo"] == ETIQUETA_OCR else "à mão"
        print(f"| {x['rat']} | {x['categoria']} | {x['qtd_fotos']} | {x['codigo'] or '—'} | "
              f"{x['op'] or '—'} | {origem} | {x['relato_bruto'][:150]} |")

    # --- contagens para a ideia futura (sobre as RATs do dataset)
    com_cliente = 0
    pdf_com_op = comparaveis = bate = 0
    sem_info = 0
    for rat in dataset:
        info = infos.get(rat)
        if not info:
            sem_info += 1
            continue
        com_cliente += bool(info["cliente"])
        if info["op_pdf"]:
            pdf_com_op += 1
            ops_ocr = set()
            for caminho in dataset[rat]["fotos"].split("|"):
                l = ocr_por_foto.get(caminho)
                if l and not l["erro"]:
                    ops_ocr.update(o for o in l["ops"].split(";") if o)
            if ops_ocr:
                comparaveis += 1
                bate += info["op_pdf"] in ops_ocr
    print("\nCONTAGENS (sobre as RATs do dataset):")
    print(f"  RATs do dataset: {len(dataset)} (sem PDF analisado: {sem_info})")
    print(f"  (i)  com o padrão 'O cliente <NOME> alega' no texto do PDF: {com_cliente}")
    print(f"  (ii) PDF traz o número da OP: {pdf_com_op}; "
          f"dessas, o OCR leu alguma OP: {comparaveis}; a OP do PDF bate com a lida: {bate}")


if __name__ == "__main__":
    main()
