"""Prepara a revisao dos casos de demonstracao. SOMENTE LEITURA.

Le dados/casos_demo_candidatos.csv e grava, em dados/casos_demo/:
  - revisao.csv (UTF-8 com BOM): relato com dados pessoais trocados por "[removido]"
  - revisao_etiquetas_N.png: montagens para o analista conferir codigo/OP
Consulta o banco SO PARA LEITURA (SELECT em motores) para achar colisoes.

Os RATs dos casos vêm de dados/casos_demo_rats.txt (fora do git; um por linha, linhas
iniciadas por # são ignoradas) ou de --casos na linha de comando.

Uso (de dentro de backend/): python ml/preparar_revisao_demo.py [--casos 11111,22222,...]
"""

import argparse
import csv
import re
import sys
from collections import Counter
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "backend"))

CANDIDATOS = RAIZ / "dados" / "casos_demo_candidatos.csv"
SAIDA_DIR = RAIZ / "dados" / "casos_demo"

# Lista local dos RATs escolhidos (dados de caso real: fica em dados/, fora do git).
CASOS_RATS = RAIZ / "dados" / "casos_demo_rats.txt"


def ler_casos_locais() -> list[str]:
    """RATs de dados/casos_demo_rats.txt: um por linha; linhas vazias e com # são ignoradas."""
    if not CASOS_RATS.is_file():
        return []
    linhas = CASOS_RATS.read_text(encoding="utf-8").splitlines()
    return [x.strip() for x in linhas if x.strip() and not x.strip().startswith("#")]


REMOVIDO = "[removido]"
ETIQUETA_OCR = "OCR validado"

# --- remocao de dados pessoais --------------------------------------------------
# Ordem importa: padroes especificos primeiro. "Na duvida, remove."
PADROES = [
    ("CNPJ", re.compile(r"\b\d{2}\.?\d{3}\.?\d{3}\s?/\s?\d{4}\s?-?\s?\d{2}\b")),
    ("CPF", re.compile(r"\b\d{3}\.?\d{3}\.?\d{3}\s?-\s?\d{2}\b")),
    ("e-mail", re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")),
    ("telefone", re.compile(r"(?<!\d)(?:\+?55\s?)?(?:\(?\d{2}\)?[\s.-]?)?9?\d{4}[\s.-]?\d{4}(?!\d)")),
    ("número de OS", re.compile(r"\b(?:O\.?\s?S\.?|ordem\s+de\s+servi[cç]o|pedido|NF|nota\s+fiscal)\s*(?:n[º°o.]*\s*)?[:#-]?\s*\d[\d./-]*", re.I)),
    ("endereço", re.compile(
        r"\b(?:rua|r\.|avenida|av\.|rodovia|rod\.|estrada|travessa|alameda|linha|bairro|loteamento|sítio|sitio|fazenda)\s+[^,.;\n]{1,60}(?:,?\s*(?:n[º°o.]*\s*)?\d+[^,.;\n]{0,20})?",
        re.I)),
    ("CEP", re.compile(r"\b\d{5}-?\d{3}\b")),
    # Sem re.I de proposito: "mecânica" em minúscula é palavra comum, não nome de empresa.
    ("razão social / assistência", re.compile(
        r"\b(?:AT|Assist[êe]ncia T[ée]cnica|ASSIST[ÊE]NCIA T[ÉE]CNICA|Assistente T[ée]cnico|ASSISTENTE T[ÉE]CNICO"
        r"|Auto El[ée]trica|AUTO EL[ÉE]TRICA|Oficina|OFICINA|Com[ée]rcio|COM[ÉE]RCIO)\b[\s:-]*"
        r"(?:[A-ZÀ-Ú0-9][\wÀ-ú.&-]*\s?){1,4}")),
    # Sufixos societários ("ME" sozinho fica de fora: em caixa alta é o pronome).
    ("razão social / assistência", re.compile(
        r"(?:\b[A-ZÀ-Ú0-9][\wÀ-ú.&-]*\s+){0,5}\b(?:LTDA|EIRELI|EPP|S/A|S\.A\.)(?:\s*-\s*ME)?")),
    # nomes proprios em texto de caixa mista: 2+ palavras capitalizadas em sequencia
    ("nome próprio", re.compile(
        r"\b[A-ZÀ-Ú][a-zà-ú]{2,}(?:\s+(?:d[aeo]s?|e)\s+|\s+)[A-ZÀ-Ú][a-zà-ú]{2,}(?:\s+(?:d[aeo]s?\s+)?[A-ZÀ-Ú][a-zà-ú]{2,})*")),
]

# Palavras comuns que nao devem ser tratadas como nome vindo do PDF.
PALAVRAS_COMUNS = {
    "motor", "bomba", "motobomba", "rolamento", "rolamentos", "bobina", "cliente", "famac", "ltda",
    "para", "como", "pela", "pelo", "com", "sem", "dos", "das", "uma", "por", "que", "nao", "foi",
}


def nomes_do_cliente(texto_pdf: str) -> set[str]:
    """Tokens de nomes proprios do PDF (cliente, assistente tecnico, revendedor)."""
    nomes = []
    plano = re.sub(r"\s+", " ", texto_pdf)
    for padrao in (
        r"O cliente (.{1,120}?) alega",
        r"Cliente / Consumidor final\s*Nome:\s*(.{1,120}?)\s*(?:Telefone|Munic|CPF|CNPJ|Endere)",
        r"Raz[ãa]o Social:\s*(.{1,120}?)\s*(?:C[óo]digo|Munic|UF|CNPJ)",
    ):
        for m in re.finditer(padrao, plano):
            nomes.append(m.group(1))
    tokens = set()
    for n in nomes:
        for t in re.findall(r"[A-Za-zÀ-ú]{4,}", n):
            if t.lower() not in PALAVRAS_COMUNS:
                tokens.add(t)
    return tokens


def pseudonimizar(texto: str, nomes_pdf: set[str]) -> tuple[str, Counter]:
    contagem: Counter = Counter()
    saida = texto
    for tipo, padrao in PADROES:
        saida, n = padrao.subn(REMOVIDO, saida)
        if n:
            contagem[tipo] += n
    for token in sorted(nomes_pdf, key=len, reverse=True):
        saida, n = re.subn(rf"\b{re.escape(token)}\b", REMOVIDO, saida, flags=re.I)
        if n:
            contagem["nome do cliente/assistência (do laudo)"] += n
    saida = re.sub(rf"(?:{re.escape(REMOVIDO)}[\s,;-]*){{2,}}", REMOVIDO + " ", saida).strip()
    return saida, contagem


# --- imagens -------------------------------------------------------------------


def fonte(tamanho: int):
    for nome in ("arial.ttf", "segoeui.ttf", "DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(nome, tamanho)
        except OSError:
            continue
    return ImageFont.load_default()


def abrir(caminho: str) -> Image.Image | None:
    p = Path(caminho)
    p = p if p.is_absolute() else RAIZ / p
    try:
        return ImageOps.exif_transpose(Image.open(p)).convert("RGB")
    except Exception:
        return None


def bloco_etiqueta(caso: dict, largura: int = 640) -> Image.Image:
    f_tit, f_txt = fonte(26), fonte(18)
    cabecalho = f"{caso['caso']} | {caso['codigo_ocr'] or 'digitar à mão'} | {caso['op_ocr'] or '—'}"
    img = abrir(caso["foto_etiqueta"]) if caso["foto_etiqueta"] else None
    if img is not None:
        alt = int(img.height * largura / img.width)  # sempre >= 500 px de largura (amplia se menor)
        img = img.resize((largura, alt), Image.LANCZOS)
    else:
        img = Image.new("RGB", (largura, 200), (60, 60, 60))
        ImageDraw.Draw(img).text((20, 80), "(sem foto de etiqueta)", fill=(255, 255, 255), font=f_txt)
    bloco = Image.new("RGB", (largura, img.height + 70), (20, 20, 20))
    d = ImageDraw.Draw(bloco)
    d.text((10, 8), cabecalho, fill=(255, 255, 255), font=f_tit)
    d.text((10, 42), f"RAT {caso['rat']} | {caso['categoria']}", fill=(170, 170, 170), font=f_txt)
    bloco.paste(img, (0, 70))
    return bloco


def bloco_todas_as_fotos(caso: dict, fotos: list[str], largura: int = 1280) -> Image.Image:
    f_tit, f_txt = fonte(26), fonte(22)
    colunas = 3
    miniatura = largura // colunas - 10
    itens = []
    for i, caminho in enumerate(fotos, 1):
        img = abrir(caminho)
        if img is None:
            img = Image.new("RGB", (miniatura, miniatura * 3 // 4), (60, 60, 60))
        else:
            img.thumbnail((miniatura, miniatura))
        itens.append((i, img))
    altura_linha = max((im.height for _, im in itens), default=200) + 36
    linhas = (len(itens) + colunas - 1) // colunas
    bloco = Image.new("RGB", (largura, 70 + linhas * altura_linha), (20, 20, 20))
    d = ImageDraw.Draw(bloco)
    d.text((10, 8), f"{caso['caso']} | digitar à mão | — (achar a etiqueta)", fill=(255, 255, 255), font=f_tit)
    d.text((10, 42), f"RAT {caso['rat']} | {caso['categoria']} | {len(fotos)} fotos", fill=(170, 170, 170), font=fonte(18))
    for k, (n, im) in enumerate(itens):
        x, y = (k % colunas) * (largura // colunas) + 5, 70 + (k // colunas) * altura_linha
        d.text((x, y), f"Foto {n}", fill=(120, 255, 160), font=f_txt)
        bloco.paste(im, (x, y + 30))
    return bloco


def juntar_em_colunas(blocos: list[Image.Image], colunas: int, destino: Path):
    larg = max(b.width for b in blocos)
    linhas = [blocos[i:i + colunas] for i in range(0, len(blocos), colunas)]
    alt = sum(max(b.height for b in l) + 10 for l in linhas)
    tela = Image.new("RGB", (larg * colunas + 10 * (colunas - 1), alt), (0, 0, 0))
    y = 0
    for l in linhas:
        for c, b in enumerate(l):
            tela.paste(b, (c * (larg + 10), y))
        y += max(b.height for b in l) + 10
    tela.save(destino)


# --- principal -----------------------------------------------------------------


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--casos",
        help="RATs na ordem dos casos, separados por vírgula (ex.: 11111,22222). "
        f"Sem esta opção, usa {CASOS_RATS.relative_to(RAIZ).as_posix()}.",
    )
    args = ap.parse_args()
    rats = [r.strip() for r in args.casos.split(",") if r.strip()] if args.casos else ler_casos_locais()
    if not rats:
        sys.exit(
            f"Nenhum RAT informado: use --casos 11111,22222 ou crie {CASOS_RATS} (um RAT por linha)."
        )

    with open(CANDIDATOS, encoding="utf-8", newline="") as f:
        fonte_csv = {r["rat"]: r for r in csv.DictReader(f)}
    faltam = [r for r in rats if r not in fonte_csv]
    if faltam:
        sys.exit(f"RATs nao encontradas em casos_demo_candidatos.csv: {faltam}")

    import fitz

    fitz.TOOLS.mupdf_display_errors(False)
    SAIDA_DIR.mkdir(parents=True, exist_ok=True)

    casos = []
    for i, rat in enumerate(rats, 1):
        r = fonte_csv[rat]
        try:
            with fitz.open(r["caminho_pdf_original"]) as doc:
                texto_pdf = "\n".join(p.get_text() for p in doc)
        except Exception:
            texto_pdf = ""
        nomes = nomes_do_cliente(texto_pdf)
        if r["cliente"]:
            nomes |= {t for t in re.findall(r"[A-Za-zÀ-ú]{4,}", r["cliente"]) if t.lower() not in PALAVRAS_COMUNS}
        proposto, removidos = pseudonimizar(r["relato_bruto"], nomes)

        validado = r["origem_do_codigo"] == ETIQUETA_OCR
        outras = [f.strip() for f in r["outras_fotos"].split("|") if f.strip()]
        avisos = []
        if removidos:
            avisos.append("removido: " + ", ".join(f"{t} x{n}" for t, n in removidos.items()))
        if not validado:
            avisos.append("digitar à mão")
        casos.append({
            "caso": f"Demo {i:02d}", "rat": rat, "categoria": r["categoria"],
            "codigo_ocr": r["codigo"] if validado else "", "op_ocr": r["op"] if validado else "",
            "origem_do_codigo": r["origem_do_codigo"], "relato_original": r["relato_bruto"],
            "relato_proposto": proposto, "cliente_proposto": f"Cliente Demo {i:02d}",
            "foto_etiqueta": r["foto_etiqueta"] if validado else "",
            "outras_fotos": " | ".join(outras), "caminho_pdf_original": r["caminho_pdf_original"],
            "avisos_lista": avisos, "todas_fotos": ([r["foto_etiqueta"]] if r["foto_etiqueta"] else []) + outras,
        })

    # inconsistencias de codigo/OP
    validados = [c for c in casos if c["codigo_ocr"]]
    moda = Counter(len(c["op_ocr"]) for c in validados).most_common(1)[0][0] if validados else 6
    for c in validados:
        if len(c["op_ocr"]) < 5:
            c["avisos_lista"].append(f"OP com menos de 5 dígitos ({len(c['op_ocr'])})")
        elif len(c["op_ocr"]) != moda:
            c["avisos_lista"].append(f"OP com {len(c['op_ocr'])} dígitos (a maioria tem {moda})")
        if not c["codigo_ocr"].startswith("4"):
            c["avisos_lista"].append("código fora da faixa 4xxx")

    # colisoes (pares repetidos entre os casos + existentes em motores, so leitura)
    pares = Counter((c["codigo_ocr"], c["op_ocr"]) for c in validados)
    repetidos = {p for p, n in pares.items() if n > 1}
    existentes: dict[tuple[str, str], int] = {}
    erro_db = ""
    try:
        from sqlalchemy import select

        import models
        from database import SessionLocal

        db = SessionLocal()
        try:
            for codigo, op in pares:
                m = db.scalar(select(models.Motor).where(
                    models.Motor.codigo_produto_famac == codigo, models.Motor.numero_op == op))
                if m is not None:
                    existentes[(codigo, op)] = m.id
        finally:
            db.close()
    except Exception as e:
        erro_db = f"{type(e).__name__}: {e}"
    for c in validados:
        par = (c["codigo_ocr"], c["op_ocr"])
        if par in repetidos:
            c["avisos_lista"].append("par código+OP repetido em outro caso")
        if par in existentes:
            c["avisos_lista"].append(f"par já existe em motores (id {existentes[par]})")

    # CSV (utf-8-sig)
    colunas = ["caso", "rat", "categoria", "codigo_ocr", "op_ocr", "origem_do_codigo", "relato_original",
               "relato_proposto", "cliente_proposto", "foto_etiqueta", "outras_fotos", "caminho_pdf_original", "avisos"]
    with open(SAIDA_DIR / "revisao.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=colunas)
        w.writeheader()
        for c in casos:
            linha = {k: c.get(k, "") for k in colunas}
            linha["avisos"] = "; ".join(c["avisos_lista"])
            w.writerow(linha)

    # montagens: 4 blocos por imagem (2 colunas); casos sem etiqueta mostram todas as fotos
    blocos = [bloco_etiqueta(c) if c["codigo_ocr"] else bloco_todas_as_fotos(c, c["todas_fotos"]) for c in casos]
    com_etiqueta = [(c, b) for c, b in zip(casos, blocos) if c["codigo_ocr"]]
    sem_etiqueta = [b for c, b in zip(casos, blocos) if not c["codigo_ocr"]]
    destinos = []
    lotes = [[b for _, b in com_etiqueta[i:i + 4]] for i in range(0, len(com_etiqueta), 4)]
    for n, grupo in enumerate(lotes, 1):
        destino = SAIDA_DIR / f"revisao_etiquetas_{n}.png"
        juntar_em_colunas(grupo, 2, destino)
        destinos.append(destino)
    if sem_etiqueta:
        destino = SAIDA_DIR / f"revisao_etiquetas_{len(lotes) + 1}.png"
        juntar_em_colunas(sem_etiqueta, 1, destino)
        destinos.append(destino)

    # --- saida para o chat (sem nome de cliente)
    print("| caso | rat | categoria | código | OP | fotos | avisos |")
    print("|---|---|---|---|---|---|---|")
    for c in casos:
        print(f"| {c['caso']} | {c['rat']} | {c['categoria']} | {c['codigo_ocr'] or '—'} | {c['op_ocr'] or '—'} | "
              f"{len(c['todas_fotos'])} | {'; '.join(c['avisos_lista']) or '—'} |")
    print("\nrelato_proposto:")
    for c in casos:
        print(f"  {c['caso']}: {c['relato_proposto']}")
    print(f"\nPares repetidos entre os casos: {sorted(repetidos) or 'nenhum'}")
    print(f"Pares que já existem em motores: {existentes or 'nenhum'}" + (f" (ERRO na consulta: {erro_db})" if erro_db else ""))
    print("Arquivos:", SAIDA_DIR / "revisao.csv", *destinos, sep="\n  ")


if __name__ == "__main__":
    main()
