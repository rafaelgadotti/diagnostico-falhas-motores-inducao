"""Relatorio do experimento de OCR da etiqueta (le resultados.csv; nao roda OCR).

Gera dados/relatorio_ocr_etiqueta.md e as montagens em dados/ocr_amostra/.
Uso (de dentro de backend/): python ml/ocr_etiqueta_relatorio.py
"""

import csv
import random
import re
import sys
from collections import defaultdict
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

RAIZ = Path(__file__).resolve().parents[2]
DADOS = RAIZ / "dados"
DIR_D = Path(r"D:\diagnostico-motores-dados")
RESULTADOS = DIR_D / "ocr_etiqueta" / "resultados.csv"
DATASET = DADOS / "dataset_v2.csv"
MANIFESTS = {"1": DADOS / "manifest.csv", "2": DADOS / "manifest_lote2.csv"}
BASE_PDF = {"1": DADOS / "rats_brutos", "2": DIR_D / "lote2_bruto"}
RELATORIO = DADOS / "relatorio_ocr_etiqueta.md"
AMOSTRA = DADOS / "ocr_amostra"
SEMENTE = 42

RE_CODIGO_PDF = re.compile(r"(?<!\d)(\d{4})\.(\d{4})(?!\d)")


def resolver(bruto: str) -> Path:
    p = Path(bruto)
    return p if p.is_absolute() else RAIZ / p


def separar(valor: str) -> list[str]:
    return [v for v in valor.split(";") if v]


def codigos_do_pdf(rat: str, lote: str, arquivos_manifest: dict[str, str]) -> set[str] | None:
    """Codigos NNNN.NNNN no texto do PDF; None se o PDF nao existe/nao abre."""
    import fitz  # pymupdf

    base = BASE_PDF[lote]
    candidatos = []
    if rat in arquivos_manifest:
        candidatos.append(base / arquivos_manifest[rat])
    achado = None
    for c in candidatos:
        if c.exists():
            achado = c
            break
    if achado is None and base.exists():
        for c in base.rglob(f"*RAT {rat}*.pdf"):
            achado = c
            break
    if achado is None:
        return None
    try:
        with fitz.open(achado) as doc:
            texto = "\n".join(p.get_text() for p in doc)
    except Exception:
        return None
    return {f"{m.group(1)}.{m.group(2)}" for m in RE_CODIGO_PDF.finditer(texto)}


def fonte(tamanho: int):
    for nome in ("arial.ttf", "segoeui.ttf", "DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(nome, tamanho)
        except OSError:
            continue
    return ImageFont.load_default()


def montagem(itens, destino: Path, titulo: str):
    """itens: lista de dicts (caminho, rat, codigos, ops, rotacao). 4 colunas x 3 linhas."""
    LARG, ALT, FAIXA, COLS = 480, 360, 78, 4
    linhas = (len(itens) + COLS - 1) // COLS
    tela = Image.new("RGB", (COLS * LARG, 48 + linhas * (ALT + FAIXA)), (24, 24, 24))
    d = ImageDraw.Draw(tela)
    d.text((10, 10), titulo, fill=(255, 255, 255), font=fonte(26))
    f = fonte(18)
    for i, it in enumerate(itens):
        x, y = (i % COLS) * LARG, 48 + (i // COLS) * (ALT + FAIXA)
        try:
            img = ImageOps.exif_transpose(Image.open(resolver(it["caminho"]))).convert("RGB")
            img.thumbnail((LARG, ALT))
            tela.paste(img, (x + (LARG - img.width) // 2, y + (ALT - img.height) // 2))
        except Exception:
            d.text((x + 10, y + 10), "(foto nao abriu)", fill=(255, 120, 120), font=f)
        cod = it["codigos"] or "-"
        op = it["ops"] or "-"
        d.rectangle([x, y + ALT, x + LARG - 1, y + ALT + FAIXA - 1], fill=(0, 0, 0))
        d.text((x + 8, y + ALT + 6), f"RAT {it['rat']}  rot {it['rotacao']}", fill=(180, 180, 180), font=f)
        d.text((x + 8, y + ALT + 28), f"codigo: {cod}", fill=(120, 255, 160) if it["codigos"] else (255, 170, 80), font=f)
        d.text((x + 8, y + ALT + 50), f"OP: {op}", fill=(120, 255, 160) if it["ops"] else (255, 170, 80), font=f)
    destino.parent.mkdir(parents=True, exist_ok=True)
    tela.save(destino)


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    with open(DATASET, encoding="utf-8", newline="") as f:
        rats = {r["rat"]: r["lote"] for r in csv.DictReader(f)}
    with open(RESULTADOS, encoding="utf-8", newline="") as f:
        linhas = list(csv.DictReader(f))

    # a. fotos, falhas e tempo
    falhas = [l for l in linhas if l["erro"]]
    tempos = [float(l["tempo_s"]) for l in linhas if l["tempo_s"]]
    tempo_medio = sum(tempos) / len(tempos) if tempos else 0.0
    tempo_total = sum(tempos)

    # b. fotos legiveis (codigo E OP na mesma foto)
    def ok_foto(l):  # sem erro
        return not l["erro"]

    legiveis = [l for l in linhas if ok_foto(l) and l["codigos"] and l["ops"]]
    so_um = [l for l in linhas if ok_foto(l) and bool(l["codigos"]) != bool(l["ops"])]
    nenhum = [l for l in linhas if ok_foto(l) and not l["codigos"] and not l["ops"]]
    com_codigo = [l for l in linhas if ok_foto(l) and l["codigos"]]

    por_rat = defaultdict(list)
    for l in linhas:
        por_rat[l["rat"]].append(l)

    # c. por RAT (exclusivo): A = >=1 foto legivel; B = sem legivel, mas algum codigo; C = nenhum codigo
    cat_a, cat_b, cat_c, sem_foto_processada = [], [], [], []
    for rat in rats:
        fs = por_rat.get(rat, [])
        if not fs:
            sem_foto_processada.append(rat)
            cat_c.append(rat)
        elif any(ok_foto(l) and l["codigos"] and l["ops"] for l in fs):
            cat_a.append(rat)
        elif any(ok_foto(l) and l["codigos"] for l in fs):
            cat_b.append(rat)
        else:
            cat_c.append(rat)
    # variante frouxa: codigo numa foto e OP em outra
    frouxo = [
        r for r in rats
        if any(l["codigos"] for l in por_rat.get(r, [])) and any(l["ops"] for l in por_rat.get(r, []))
    ]

    # d. conflitos entre fotos da mesma RAT
    conflitos, conflitos_op = [], []
    codigos_por_rat: dict[str, set[str]] = {}
    for rat, fs in por_rat.items():
        cods = set()
        ops = set()
        for l in fs:
            cods.update(separar(l["codigos"]))
            ops.update(separar(l["ops"]))
        codigos_por_rat[rat] = cods
        if len(cods) > 1:
            conflitos.append((rat, sorted(cods)))
        if len(ops) > 1:
            conflitos_op.append((rat, sorted(ops)))

    # e. verdade aproximada (texto do PDF)
    arquivos = {}
    for lote, caminho in MANIFESTS.items():
        arquivos[lote] = {}
        if caminho.exists():
            with open(caminho, encoding="utf-8", newline="") as f:
                for r in csv.DictReader(f):
                    arquivos[lote][r["rat_numero"]] = r["arquivo"]
    pdf_sem_arquivo, pdf_sem_codigo = [], []
    comparaveis, concordam, discordam = 0, 0, []
    for rat, lote in rats.items():
        verdade = codigos_do_pdf(rat, lote, arquivos.get(lote, {}))
        if verdade is None:
            pdf_sem_arquivo.append(rat)
            continue
        if not verdade:
            pdf_sem_codigo.append(rat)
            continue
        lidos = codigos_por_rat.get(rat, set())
        if not lidos:
            continue  # OCR nao leu: nao entra na concordancia
        comparaveis += 1
        if lidos & verdade:
            concordam += 1
        else:
            discordam.append((rat, sorted(lidos), sorted(verdade)))
    concordancia = (100.0 * concordam / comparaveis) if comparaveis else None

    # f. veredito calculado
    total_rats = len(rats)
    pct = 100.0 * len(cat_a) / total_rats if total_rats else 0.0
    if pct >= 80 and concordancia is not None and concordancia >= 95:
        veredito, motivo = "vale", ""
    elif pct >= 80:
        veredito = "ajuda"
        motivo = " (leitura >= 80%, mas a concordancia ficou abaixo de 95% ou nao pode ser calculada; regra conservadora do script)"
    elif pct >= 50:
        veredito, motivo = "ajuda", ""
    else:
        veredito, motivo = "não vale", ""

    # g. montagens
    rng = random.Random(SEMENTE)
    amostra_ok = rng.sample(legiveis, min(12, len(legiveis)))
    metade = 6
    amostra_ruim = rng.sample(so_um, min(metade, len(so_um)))
    amostra_ruim += rng.sample(nenhum, min(12 - len(amostra_ruim), len(nenhum)))
    montagem(amostra_ok, AMOSTRA / "montagem_leu_codigo_e_op.png", "OCR leu codigo E OP (12 sorteadas, semente 42)")
    montagem(amostra_ruim, AMOSTRA / "montagem_leu_parcial_ou_nada.png",
             "OCR leu so um dos dois ou nenhum (12 sorteadas, semente 42)")

    # --- relatorio
    def lista(itens, formato, limite=60):
        if not itens:
            return "_nenhum_\n"
        s = "".join(f"- {formato(i)}\n" for i in itens[:limite])
        if len(itens) > limite:
            s += f"- ... e mais {len(itens) - limite}\n"
        return s

    rot = defaultdict(int)
    for l in com_codigo:
        rot[l["rotacao"]] += 1

    md = f"""# Relatório do experimento: OCR da etiqueta

Gerado por `backend/ml/ocr_etiqueta_relatorio.py` a partir de `{RESULTADOS}`.
OCR local (EasyOCR, pt + en); nenhuma foto saiu da máquina.

## VEREDITO (calculado pelo script)

**{veredito}**{motivo}

- RATs com código e OP lidos na mesma foto: **{len(cat_a)} de {total_rats} ({pct:.1f}%)**
- Concordância com o código do laudo (PDF): **{f"{concordancia:.1f}% ({concordam}/{comparaveis})" if concordancia is not None else "não calculável"}**
- Regra: "vale" >= 80% e concordância >= 95%; "ajuda" entre 50% e 80%; "não vale" < 50%.

## a. Fotos processadas

- Fotos processadas: {len(linhas)}
- Falhas (arquivo ausente/ilegível): {len(falhas)}
- Tempo médio por foto: {tempo_medio:.2f} s (soma dos tempos: {tempo_total/60:.1f} min)
- RATs do dataset sem nenhuma foto processada: {len(sem_foto_processada)}

## b. Fotos legíveis (código E OP na mesma foto)

- Legíveis: **{len(legiveis)}** de {len(linhas)} ({100*len(legiveis)/max(len(linhas),1):.1f}%)
- Só um dos dois: {len(so_um)} (com código sem OP: {sum(1 for l in so_um if l['codigos'])}; com OP sem código: {sum(1 for l in so_um if l['ops'])})
- Nenhum dos dois: {len(nenhum)}
- Fotos em que o código foi achado, por tentativa: {dict(rot)}

## c. RATs (de {total_rats})

- Com pelo menos uma foto com código **e** OP: **{len(cat_a)}** ({pct:.1f}%)
- Só com o código (nenhuma foto com os dois): **{len(cat_b)}** ({100*len(cat_b)/total_rats:.1f}%)
- Com nenhum código: **{len(cat_c)}** ({100*len(cat_c)/total_rats:.1f}%)
- Para comparação, versão frouxa (código numa foto e OP em outra): {len(frouxo)} ({100*len(frouxo)/total_rats:.1f}%)

## d. Conflitos entre fotos da mesma RAT

Códigos diferentes: **{len(conflitos)}** RATs

{lista(conflitos, lambda c: f"RAT {c[0]}: {', '.join(c[1])}")}
OPs diferentes (informativo): {len(conflitos_op)} RATs

{lista(conflitos_op, lambda c: f"RAT {c[0]}: {', '.join(c[1])}", 30)}
## e. Verdade aproximada (texto do PDF do laudo)

- RATs cujo PDF não foi localizado/aberto: {len(pdf_sem_arquivo)}
- RATs cujo PDF **não traz** padrão NNNN.NNNN (sem verdade): {len(pdf_sem_codigo)}
- RATs comparáveis (OCR leu código e o PDF traz código): {comparaveis}
- Concordam (algum código lido consta no PDF): {concordam}
- **Concordância: {f"{concordancia:.1f}%" if concordancia is not None else "não calculável"}**

Discordâncias:

{lista(discordam, lambda d: f"RAT {d[0]}: OCR {', '.join(d[1])} | PDF {', '.join(d[2][:6])}", 60)}
## g. Montagens para inspeção visual

- `{AMOSTRA / "montagem_leu_codigo_e_op.png"}`
- `{AMOSTRA / "montagem_leu_parcial_ou_nada.png"}`

Sorteio com semente fixa ({SEMENTE}).

## h. Limitações conhecidas

- As fotos dos PDFs vêm reduzidas; o resultado pode ser pior que o de fotos novas tiradas no celular.
- A verdade aproximada só existe quando o texto do laudo traz o código NNNN.NNNN; RATs sem isso não entram na concordância.
- A concordância usa "algum código lido consta no PDF"; um PDF com vários padrões NNNN.NNNN pode concordar por acaso.
- Um código só com 8 dígitos sem separador é aceito se estiver isolado; outro número de 8 dígitos isolado na foto vira falso positivo (a concordância mede isso).
- A OP é lida só quando aparece depois de "OP" (4 a 10 dígitos); "O.P.", "0P" ou OP sem o rótulo não são reconhecidos.
- Muitas fotos dos RATs são do motor e não da etiqueta; isso reduz o percentual por RAT mesmo com OCR perfeito.
- Ampliação 2x limitada a 3200 px no lado maior; sem outros pré-processamentos.
"""
    RELATORIO.write_text(md, encoding="utf-8")
    print(f"relatorio: {RELATORIO}")
    print(f"veredito={veredito} pct={pct:.1f} concordancia={concordancia}")


if __name__ == "__main__":
    main()
