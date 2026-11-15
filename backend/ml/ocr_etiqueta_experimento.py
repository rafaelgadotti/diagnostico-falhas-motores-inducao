import argparse
import csv
import os
import re
import sys
import time
from pathlib import Path

DIR_DADOS_D = Path(r"D:\diagnostico-motores-dados")
CACHE_OCR = DIR_DADOS_D / "cache_ocr"
CACHE_OCR.mkdir(parents=True, exist_ok=True)
os.environ.setdefault("TORCH_HOME", str(CACHE_OCR))
os.environ.setdefault("EASYOCR_MODULE_PATH", str(CACHE_OCR))
os.environ.setdefault("HF_HOME", str(CACHE_OCR / "hf"))

import numpy as np  # noqa: E402
from PIL import Image, ImageOps  # noqa: E402

RAIZ = Path(__file__).resolve().parents[2]
DATASET = RAIZ / "dados" / "dataset_v2.csv"
SAIDA_PADRAO = DIR_DADOS_D / "ocr_etiqueta" / "resultados.csv"

COLUNAS = ["rat", "lote", "caminho", "codigos", "ops", "texto_bruto", "rotacao", "tempo_s", "erro"]

LADO_MAX_AMPLIADA = 3200

RE_CODIGO_SEP = re.compile(r"(?<!\d)(\d{4})\s?[.,]\s?(\d{4})(?!\d)")
RE_CODIGO_8 = re.compile(r"(?<!\d)(\d{8})(?!\d)")
RE_OP = re.compile(r"(?<![A-Za-z0-9])OP\s*[:.\-]?\s*(\d{4,10})(?!\d)", re.IGNORECASE)


def extrair_codigos(texto: str) -> list[str]:
    achados: list[str] = []
    for m in RE_CODIGO_SEP.finditer(texto):
        achados.append(f"{m.group(1)}.{m.group(2)}")
    for m in RE_CODIGO_8.finditer(texto):
        achados.append(f"{m.group(1)[:4]}.{m.group(1)[4:]}")
    return list(dict.fromkeys(achados))


def extrair_ops(texto: str) -> list[str]:
    return list(dict.fromkeys(m.group(1) for m in RE_OP.finditer(texto)))


def carregar_imagem(caminho: Path) -> Image.Image:
    img = Image.open(caminho)
    img = ImageOps.exif_transpose(img)
    return img.convert("RGB")


def ler_texto(reader, img: Image.Image) -> str:
    partes = reader.readtext(np.asarray(img), detail=0, paragraph=False)
    return " ".join(str(p) for p in partes)


def processar_foto(reader, caminho: Path):
    img = carregar_imagem(caminho)
    texto_primeiro = ler_texto(reader, img)
    codigos = extrair_codigos(texto_primeiro)
    if codigos:
        return codigos, extrair_ops(texto_primeiro), texto_primeiro, "0"

    w, h = img.size
    escala = min(2.0, LADO_MAX_AMPLIADA / max(w, h))
    if escala > 1.0:
        grande = img.resize((int(w * escala), int(h * escala)), Image.LANCZOS)
        t = ler_texto(reader, grande)
        codigos = extrair_codigos(t)
        if codigos:
            return codigos, extrair_ops(t), t, "0+2x"

    for graus in (90, 180, 270):
        t = ler_texto(reader, img.rotate(graus, expand=True))
        codigos = extrair_codigos(t)
        if codigos:
            return codigos, extrair_ops(t), t, str(graus)

    return [], extrair_ops(texto_primeiro), texto_primeiro, "nenhuma"


def resolver_caminho(bruto: str) -> Path:
    p = Path(bruto)
    return p if p.is_absolute() else RAIZ / p


def listar_fotos() -> list[tuple[str, str, str]]:
    itens = []
    with open(DATASET, encoding="utf-8", newline="") as f:
        for linha in csv.DictReader(f):
            for caminho in linha["fotos"].split("|"):
                if caminho.strip():
                    itens.append((linha["rat"], linha["lote"], caminho.strip()))
    return itens


def ja_processadas(saida: Path) -> set[str]:
    if not saida.exists():
        return set()
    with open(saida, encoding="utf-8", newline="") as f:
        return {linha["caminho"] for linha in csv.DictReader(f)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limite", type=int, default=None, help="processa so N fotos (teste)")
    ap.add_argument("--saida", type=Path, default=SAIDA_PADRAO)
    args = ap.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    import torch

    usar_gpu = torch.cuda.is_available()
    print(f"torch {torch.__version__} | cuda={usar_gpu}", flush=True)

    import easyocr

    reader = easyocr.Reader(
        ["pt", "en"], gpu=usar_gpu, model_storage_directory=str(CACHE_OCR / "model"),
        user_network_directory=str(CACHE_OCR / "user_network"), verbose=False,
    )

    fotos = listar_fotos()
    args.saida.parent.mkdir(parents=True, exist_ok=True)
    feitas = ja_processadas(args.saida)
    pendentes = [f for f in fotos if f[2] not in feitas]
    if args.limite:
        pendentes = pendentes[: args.limite]
    print(f"fotos no dataset: {len(fotos)} | ja processadas: {len(feitas)} | a processar: {len(pendentes)}", flush=True)

    novo = not args.saida.exists()
    t_ini = time.time()
    with open(args.saida, "a", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLUNAS)
        if novo:
            w.writeheader()
        for i, (rat, lote, bruto) in enumerate(pendentes, 1):
            t0 = time.time()
            linha = {"rat": rat, "lote": lote, "caminho": bruto, "codigos": "", "ops": "",
                     "texto_bruto": "", "rotacao": "", "tempo_s": "", "erro": ""}
            try:
                caminho = resolver_caminho(bruto)
                if not caminho.exists():
                    raise FileNotFoundError("arquivo nao encontrado")
                codigos, ops, texto, rot = processar_foto(reader, caminho)
                linha.update(codigos=";".join(codigos), ops=";".join(ops),
                             texto_bruto=texto.replace("\r", " ").replace("\n", " "), rotacao=rot)
            except Exception as e:
                linha["erro"] = f"{type(e).__name__}: {e}"[:300]
                if "CUDA out of memory" in str(e):
                    torch.cuda.empty_cache()
            linha["tempo_s"] = f"{time.time() - t0:.2f}"
            w.writerow(linha)
            f.flush()
            if i % 25 == 0 or i == len(pendentes):
                dec = time.time() - t_ini
                eta = dec / i * (len(pendentes) - i)
                print(f"[{i}/{len(pendentes)}] {dec/60:.1f} min decorridos | ETA {eta/60:.1f} min", flush=True)

    print(f"concluido em {(time.time() - t_ini)/60:.1f} min", flush=True)


if __name__ == "__main__":
    main()
