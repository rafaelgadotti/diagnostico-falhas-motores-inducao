"""Compara os vetores CLIP gerados por ml.inferencia com os salvos em features_v2/clip.npz
(10 fotos de treino, sorteio com semente fixa; fora as de etiqueta e as dos casos de demo).
Rodar de dentro de backend/: python -m ml.testar_inferencia_consistencia
"""

import csv
import subprocess
import time
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps

from ml import inferencia

RAIZ = Path(__file__).resolve().parents[2]
FEATURES = Path("D:/diagnostico-motores-dados/features_v2")


def main() -> None:
    with open(RAIZ / "dados" / "casos_demo_excluir_do_treino.csv", encoding="utf-8", newline="") as f:
        demo = {r["rat"] for r in csv.DictReader(f)}
    with open(RAIZ / "dados" / "modelos_v2" / "fotos_etiqueta.csv", encoding="utf-8", newline="") as f:
        etiquetas = {r["caminho"] for r in csv.DictReader(f)}
    with open(RAIZ / "dados" / "dataset_v2.csv", encoding="utf-8", newline="") as f:
        candidatas = [
            c for r in csv.DictReader(f) if r["rat"] not in demo for c in r["fotos"].split("|") if c and c not in etiquetas
        ]
    with open(FEATURES / "indice.csv", encoding="utf-8", newline="") as f:
        legiveis = [r["caminho"] for r in csv.DictReader(f) if r["legivel"] == "1"]
    posicao = {c: i for i, c in enumerate(legiveis)}
    salvos = np.load(FEATURES / "clip.npz", allow_pickle=False)["features"].astype(np.float64)
    escolhidas = [candidatas[i] for i in np.random.default_rng(0).choice(len(candidatas), 10, replace=False)]

    imagens = []
    for c in escolhidas:
        p = Path(c) if Path(c).is_absolute() else RAIZ / c
        with Image.open(p) as a:
            imagens.append(ImageOps.exif_transpose(a).convert("RGB"))

    t0 = time.perf_counter()
    inferencia.carregar()
    print(f"tempo de carga: {time.perf_counter() - t0:.1f} s (interno: {inferencia._estado['tempo_carga_s']:.1f} s)")
    novos = inferencia.vetores_clip(imagens).astype(np.float64)
    pior_cos, pior_dif = 1.0, 0.0
    for c, v in zip(escolhidas, novos):
        s = salvos[posicao[c]]
        cos = float(v @ s / (np.linalg.norm(v) * np.linalg.norm(s)))
        dif = float(np.abs(v - s).max())
        pior_cos, pior_dif = min(pior_cos, cos), max(pior_dif, dif)
        print(f"  {Path(c).parent.name}/{Path(c).name}: cosseno {cos:.6f}, dif. máx. {dif:.5f}")
    print(f"PIOR cosseno {pior_cos:.6f} | MAIOR diferença máxima {pior_dif:.5f} | {'OK' if pior_cos >= 0.999 else 'ABAIXO DE 0,999'}")
    e = inferencia._estado
    print("dispositivo:", e["dispositivo"])
    if e["dispositivo"].type == "cuda":
        print(f"torch alocado: {e['torch'].cuda.memory_allocated() / 2**20:.0f} MiB; reservado: {e['torch'].cuda.memory_reserved() / 2**20:.0f} MiB")
        print(subprocess.run(["nvidia-smi", "--query-gpu=memory.used,memory.total", "--format=csv"], capture_output=True, text=True).stdout)


if __name__ == "__main__":
    main()
