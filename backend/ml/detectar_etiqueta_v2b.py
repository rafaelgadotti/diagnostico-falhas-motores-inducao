"""Detector visual de etiqueta (zero-shot CLIP sobre os vetores ja extraidos) + revalidacao
e retreino do modelo de foto (foto-clip-v2b). Nao roda o CLIP nas imagens; so calcula os
vetores de texto dos prompts. Sem rede (local_files_only). Nao falha em silencio: qualquer
erro interrompe o script.
"""

import csv
import json
import os
import re
import sys
import time
from collections import defaultdict
from datetime import datetime
from pathlib import Path

EXT = Path("D:/diagnostico-motores-dados")
os.environ["HF_HOME"] = str(EXT / "cache_modelos")
os.environ["TORCH_HOME"] = str(EXT / "cache_modelos")
os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"

import joblib  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import sklearn  # noqa: E402
import torch  # noqa: E402
from joblib import Parallel  # noqa: E402
from PIL import Image, ImageDraw, ImageFont  # noqa: E402
from sklearn.linear_model import LogisticRegression  # noqa: E402
from sklearn.pipeline import make_pipeline  # noqa: E402
from sklearn.preprocessing import StandardScaler  # noqa: E402
from transformers import CLIPModel, CLIPTokenizer  # noqa: E402

sys.path.insert(0, str(Path(__file__).parent))
import treinar_modelos_v2 as t2  # noqa: E402
import validar_fotos_v2 as vf  # noqa: E402

RAIZ = t2.RAIZ
DADOS = RAIZ / "dados"
SAIDA_MOD = t2.SAIDA
RELATORIO = t2.RELATORIO
ANTERIOR = DADOS / "relatorio_modelos_v2a.md"
CSV_ETIQ = DADOS / "modelos_v2" / "fotos_etiqueta.csv"
PNG_A = DADOS / "modelos_v2" / "conferencia_A_marcadas_novas.png"
PNG_B = DADOS / "modelos_v2" / "conferencia_B_nao_marcadas.png"
CSV_IDS = DADOS / "modelos_v2" / "conferencia_ids.csv"
VERSAO_FOTO = "foto-clip-v2b"
ROTULOS = t2.ROTULOS

POSITIVOS = [
    "a photo of a product rating label with a barcode and printed text",
    "a close-up of a white sticker with a QR code and a barcode",
    "a photo of a nameplate with technical specifications",
]
NEGATIVOS = [
    "a photo of a damaged electric motor",
    "a photo of burnt motor windings and copper coils",
    "a photo of a water pump with rust and dirt",
    "a photo of a mechanical part with a bearing",
    "a photo of a person's hand holding a motor part",
]


def scores_zero_shot(feats: np.ndarray, meta: dict) -> np.ndarray:
    kw = dict(revision=meta["clip"]["revisao"], local_files_only=True)
    modelo = CLIPModel.from_pretrained(meta["clip"]["id"], use_safetensors=True, **kw).eval()
    tok = CLIPTokenizer.from_pretrained(meta["clip"]["id"], **kw)
    with torch.no_grad():
        entrada = tok(POSITIVOS + NEGATIVOS, padding=True, return_tensors="pt")
        txt = modelo.get_text_features(**entrada)
        txt = txt / txt.norm(dim=-1, keepdim=True)
        img = torch.tensor(feats, dtype=torch.float32)
        img = img / img.norm(dim=-1, keepdim=True)
        prob = torch.softmax(100.0 * img @ txt.T, dim=-1)
    return prob[:, : len(POSITIVOS)].sum(dim=1).numpy().astype(np.float64)


def grade(itens, caminho_png, prefixo, rng_seed):
    """itens: lista de (caminho, rat, regra, score). Escreve a grade e devolve [(id, caminho, rat, regra, score)]."""
    try:
        fonte = ImageFont.truetype("arial.ttf", 26)
    except OSError:
        fonte = ImageFont.load_default()
    w, h, cols = 380, 300, 4
    linhas = (len(itens) + cols - 1) // cols
    tela = Image.new("RGB", (cols * w, linhas * h), "white")
    d = ImageDraw.Draw(tela)
    ids = []
    for n, (cam, rat, regra, score) in enumerate(itens):
        x, y = (n % cols) * w, (n // cols) * h
        im = t2.abrir(cam)
        im.thumbnail((w - 4, h - 4))
        tela.paste(im, (x + 2, y + 2))
        i = f"{prefixo}{n + 1}"
        d.rectangle([x + 2, y + 2, x + 62, y + 36], fill="black")
        d.text((x + 8, y + 4), i, fill="white", font=fonte)
        ids.append((i, cam, rat, regra, score))
    tela.save(caminho_png)
    return ids


def ler_tabela_anterior() -> dict:
    out = {}
    for linha in ANTERIOR.read_text(encoding="utf-8").splitlines():
        m = re.match(r"\| \((i+|iii)\) [^|]*\| (A|B) \| (\w+) \| (\d+) \((\d+)\) \| ([\d.]+) ± ([\d.]+) \| ([\d.]+) ± ([\d.]+) \| ([\d.]+) ± ([\d.]+) \|", linha)
        if m:
            out[(m.group(1), m.group(2), m.group(3))] = {"auc": float(m.group(6)), "ap": float(m.group(8)), "atalho": float(m.group(10)), "rats": int(m.group(4))}
    return out


def main() -> None:
    inicio = time.perf_counter()
    meta = json.loads((SAIDA_MOD / "metadata.json").read_text(encoding="utf-8"))
    assert meta["versao_foto"] == "foto-clip-v2a" or meta["versao_foto"] == "foto-clip-v2", meta["versao_foto"]
    antigo = ler_tabela_anterior()
    assert antigo, "nao consegui ler a tabela anterior"

    with open(t2.EXCLUIR, encoding="utf-8", newline="") as f:
        excluidas = {r["rat"] for r in csv.DictReader(f)}
    todas, _ = t2.carregar_dataset(excluidas)
    rot_rat = {r["rat"]: r for r in todas}

    ind = pd.read_csv(t2.FEATURES / "indice.csv", dtype=str, keep_default_na=False)
    ind = ind[ind["legivel"] == "1"].reset_index(drop=True)
    npz = np.load(t2.FEATURES / "clip.npz", allow_pickle=False)
    assert list(npz["caminhos"]) == list(ind["caminho"])
    feats = npz["features"].astype(np.float64)
    manter = ~ind["rat"].isin(excluidas).to_numpy()
    ind, feats = ind[manter].reset_index(drop=True), feats[manter]
    n_fotos = len(ind)
    cont = ind.groupby("rat")["rat"].transform("size").to_numpy()
    fotos = {
        "caminho": ind["caminho"].to_numpy(), "rat": ind["rat"].to_numpy(), "lote": ind["lote"].astype(int).to_numpy(),
        "y": {k: np.array([int(rot_rat[r][k]) for r in ind["rat"]]) for k in ROTULOS},
        "atalho": np.array([[int(r), int(l), int(w), int(a), int(b), n] for r, l, w, a, b, n in zip(ind["rat"], ind["lote"], ind["largura"], ind["altura"], ind["bytes"], cont)], dtype=float),
    }
    caminhos = list(fotos["caminho"])
    rats = fotos["rat"]

    # 1. detector
    score = scores_zero_shot(feats, meta)
    marcado_ocr, _, _ = t2.marcar_etiquetas(caminhos)
    ocr = np.array([marcado_ocr[c] for c in caminhos])
    alto = float(np.percentile(score[ocr], 5))
    piso = float(np.percentile(score[ocr], 25))
    r2 = score >= alto
    melhor = np.zeros(n_fotos, bool)
    por_rat = defaultdict(list)
    for i, r in enumerate(rats):
        por_rat[r].append(i)
    for r, idx in por_rat.items():
        j = max(idx, key=lambda i: score[i])
        melhor[j] = score[j] >= piso
    marc = ocr | r2 | melhor
    regra = np.where(ocr, "ocr", np.where(r2, "score_alto", np.where(melhor, "maior_da_rat", "")))

    rats_ord = sorted(set(rats), key=int)
    com = {r for r, m in zip(rats, marc) if m}
    resto = {r: sum(not marc[i] for i in por_rat[r]) for r in rats_ord}
    sobra = np.array([resto[r] for r in rats_ord])
    det = {
        "fotos": n_fotos, "limiar_alto": alto, "piso": piso,
        "ocr": int(ocr.sum()), "score_alto_total": int(r2.sum()), "maior_da_rat_total": int(melhor.sum()),
        "so_regra2": int((~ocr & r2).sum()), "so_regra3": int((~ocr & ~r2 & melhor).sum()),
        "total": int(marc.sum()), "rats": len(rats_ord), "rats_sem_marcada": len([r for r in rats_ord if r not in com]),
        "mediana_restante": float(np.median(sobra)), "rats_sem_foto_restante": int((sobra == 0).sum()),
        "ocr_score_mediana": float(np.median(score[ocr])), "nao_ocr_score_mediana": float(np.median(score[~ocr])),
    }
    CSV_ETIQ.parent.mkdir(parents=True, exist_ok=True)
    with open(CSV_ETIQ, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["caminho", "rat", "regra", "score"])
        for i in np.where(marc)[0]:
            w.writerow([caminhos[i], rats[i], regra[i], f"{score[i]:.4f}"])

    rng = np.random.default_rng(42)
    novas = np.where(marc & ~ocr)[0]
    nao = np.where(~marc)[0]
    esc_a = rng.choice(novas, min(12, len(novas)), replace=False)
    esc_b = rng.choice(nao, min(12, len(nao)), replace=False)
    ids = grade([(caminhos[i], rats[i], regra[i], score[i]) for i in esc_a], PNG_A, "A", 42)
    ids += grade([(caminhos[i], rats[i], "nao_marcada", score[i]) for i in esc_b], PNG_B, "B", 42)
    with open(CSV_IDS, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["id", "caminho", "rat", "regra", "score"])
        for i, c, r, g, s in ids:
            w.writerow([i, c, r, g, f"{s:.4f}"])
    print("detector:", json.dumps(det, ensure_ascii=False), flush=True)

    # 2. validacao
    nao_et = ~marc
    idx = np.where(nao_et)[0]
    xn = feats[idx] / np.linalg.norm(feats[idx], axis=1, keepdims=True)
    sim = xn @ xn.T
    r_idx = rats[idx]
    par = np.argwhere((sim >= t2.LIMIAR_DUPLICATA) & (r_idx[:, None] != r_idx[None, :]))
    rats_dup = {r_idx[i] for i, _ in par} | {r_idx[j] for _, j in par}
    det["duplicatas"] = {"pares_de_fotos": int(len(par) // 2), "rats_removidas": len(rats_dup)}
    mascaras = {"i": np.ones(n_fotos, bool), "ii": nao_et, "iii": nao_et & ~np.isin(rats, list(rats_dup))}

    res = {}
    with Parallel(n_jobs=-1) as ex:
        for v, mv in mascaras.items():
            fv = t2.construir(fotos, mv)
            xv = {"clip": feats[mv], vf.ATALHO: fv["atalho"]}
            for u in ("A", "B"):
                mu = np.ones(len(fv["rat"]), bool) if u == "A" else fv["lote"] == 2
                for k in ROTULOS:
                    for tipo in ("clip", vf.ATALHO):
                        res[(v, u, k, tipo)] = vf.avaliar(tipo, xv[tipo], fv, mu, k, t2.C, ex)
            det.setdefault("variantes_n", {})[v] = {"fotos": int(mv.sum()), "rats": int(len(set(rats[mv])))}
    ra, rb = res[("iii", "B", "tem_rolamento", "clip")], res[("iii", "B", "tem_rolamento", vf.ATALHO)]
    ver = {"valor": vf.veredito(ra["auc_media"], rb["auc_media"]), "auc": ra["auc_media"], "auc_atalho": rb["auc_media"]}

    grupos = {}
    for u in ("A", "B"):
        g = defaultdict(list)
        for rat, (_, p) in res[("ii", u, "tem_rolamento", "clip")]["previsoes"].items():
            b, r = int(rot_rat[rat]["tem_bobinagem_estator"]), int(rot_rat[rat]["tem_rolamento"])
            g[{(1, 0): "só Bobinagem/Estator", (0, 1): "só Rolamento", (1, 1): "ambos"}.get((b, r), "nenhum")].append(p)
        grupos[u] = {k: (len(v), float(np.mean(v))) for k, v in g.items()}

    # treino final (variante ii)
    mv = mascaras["ii"]
    fv = t2.construir(fotos, mv)
    modelos = {k: make_pipeline(StandardScaler(), LogisticRegression(C=t2.C, class_weight="balanced", max_iter=vf.MAX_ITER)).fit(feats[mv], fv["y"][k]) for k in ROTULOS}
    joblib.dump({
        "versao": VERSAO_FOTO, "sklearn": sklearn.__version__, "modelo_imagem": t2.CLIP_ID, "revisao_clip": t2.CLIP_REVISAO,
        "dimensoes": int(feats.shape[1]), "C": t2.C, "agregacao": "média das probabilidades por RAT",
        "veredito": ver["valor"], "modelos": modelos,
    }, SAIDA_MOD / "foto_clip.joblib")
    rats_f = sorted(set(fv["rat"]), key=int)
    lote_rat = {r: int(rot_rat[r]["lote"]) for r in rats_f}
    treino = {
        "rats": len(rats_f), "fotos": int(mv.sum()),
        "por_rotulo": {k: {"rats_positivas": sum(int(rot_rat[r][k]) for r in rats_f), "fotos_positivas": int(fv["y"][k].sum())} for k in ROTULOS},
        "por_lote": {int(l): {"rats": sum(lote_rat[r] == l for r in rats_f), "fotos": int((fv["lote"] == l).sum())} for l in sorted(set(lote_rat.values()))},
    }
    metr = {}
    for u in ("A", "B"):
        for k in ROTULOS:
            a, b = res[("iii", u, k, "clip")], res[("iii", u, k, vf.ATALHO)]
            metr[f"{u}/{k}"] = {"clip_auc": a["auc_media"], "clip_auc_desvio": a["auc_desvio"], "clip_ap": a["ap_media"], "clip_ap_desvio": a["ap_desvio"],
                                "atalho_auc": b["auc_media"], "rats": a["n_rats"], "positivas": a["n_positivas"]}
    meta.update({
        "versao_foto": VERSAO_FOTO, "data": datetime.now().strftime("%Y-%m-%d %H:%M"), "treino_foto": treino,
        "veredito_foto": ver["valor"], "metricas_variante_iii": metr,
        "deteccao_etiqueta": {"regras": "ocr; score zero-shot CLIP >= percentil 5 das marcadas por OCR; maior score da RAT >= percentil 25",
                              "limiar_alto": alto, "piso": piso, "fotos_marcadas": det["total"], "rats_sem_marcada": det["rats_sem_marcada"]},
    })
    (SAIDA_MOD / "metadata.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")

    # 4. relatorio (acrescenta a secao v2b e a limitacao; o relatorio anterior fica em relatorio_modelos_v2a.md)
    fm = t2.fmt
    L = ["## Atualização v2b: detector visual de etiqueta e retreino", "",
         f"Gerado em {meta['data']}. Modelo da foto: **{VERSAO_FOTO}** (o anterior foi guardado como foto_clip_v2a.joblib / metadata_v2a.json; o relatório anterior, em relatorio_modelos_v2a.md).", "",
         "A conferência manual do critério só por OCR encontrou etiquetas entre as fotos não marcadas. Foi acrescentado um detector visual sobre os vetores CLIP já extraídos (zero-shot com 3 prompts positivos e 5 negativos, softmax com escala 100).", "",
         f"- Limiar alto (percentil 5 dos scores das fotos marcadas por OCR): {alto:.3f}; piso (percentil 25): {piso:.3f}.",
         "- Regra de etiqueta provável: (1) marcada por OCR, ou (2) score ≥ limiar alto, ou (3) foto de maior score da RAT com score ≥ piso.",
         f"- Fotos marcadas: regra 1 (OCR) {det['ocr']}; regra 2 {det['score_alto_total']} no total ({det['so_regra2']} só por ela); regra 3 {det['maior_da_rat_total']} no total ({det['so_regra3']} só por ela). **Total marcado: {det['total']} de {det['fotos']}.**",
         f"- RATs sem nenhuma foto marcada: {det['rats_sem_marcada']} de {det['rats']}. Mediana de fotos restantes por RAT: {det['mediana_restante']:.1f}. RATs sem nenhuma foto restante (fora do treino da foto): {det['rats_sem_foto_restante']}.",
         f"- RATs com foto quase duplicada (cosseno ≥ 0,95), removidas só na variante (iii): {det['duplicatas']['rats_removidas']} ({det['duplicatas']['pares_de_fotos']} pares).",
         "- Arquivos: dados/modelos_v2/fotos_etiqueta.csv, conferencia_A_marcadas_novas.png, conferencia_B_nao_marcadas.png e conferencia_ids.csv (id, caminho, RAT, regra, score).", "",
         "### Robustez da foto: v2a (só OCR) x v2b (detector visual), AUC média ± desvio (C=0,1)", "",
         "| Variante | Universo | Rótulo | RATs (pos.) v2b | CLIP AUC v2a | CLIP AUC v2b | CLIP AP v2b | Atalho AUC v2a | Atalho AUC v2b |", "|---|---|---|---|---|---|---|---|---|"]
    nomes = {"i": "(i) todas", "ii": "(ii) sem etiquetas", "iii": "(iii) sem etiquetas e sem duplicadas"}
    for v in ("i", "ii", "iii"):
        for u in ("A", "B"):
            for k in ROTULOS:
                a, b = res[(v, u, k, "clip")], res[(v, u, k, vf.ATALHO)]
                o = antigo.get((v, u, k), {})
                L.append(f"| {nomes[v]} | {u} | {k} | {a['n_rats']} ({a['n_positivas']}) | {o.get('auc', float('nan')):.3f} | {fm(a['auc_media'], a['auc_desvio'])} | {fm(a['ap_media'], a['ap_desvio'])} | {o.get('atalho', float('nan')):.3f} | {fm(b['auc_media'], b['auc_desvio'])} |")
    L += ["", "Probabilidade média prevista de tem_rolamento por grupo (variante ii, v2b):", "", "| Universo | Grupo | RATs | Prob. média |", "|---|---|---|---|"]
    for u, g in grupos.items():
        for nome, (n, p) in g.items():
            L.append(f"| {u} | {nome} | {n} | {p:.3f} |")
    L += ["", f"**Veredito (regra fixada: AUC de tem_rolamento no universo B da variante iii; \"sem sinal\" se ≤ 0,60 ou ≤ atalho; \"auxiliar\" se ≥ 0,75 e diferença ≥ 0,10; senão \"fraco\"): {ver['valor']}** (AUC {ver['auc']:.3f}; atalho {ver['auc_atalho']:.3f}).", "",
         f"Treino final (variante ii): {treino['rats']} RATs, {treino['fotos']} fotos; por rótulo {treino['por_rotulo']}; por lote {treino['por_lote']}.", ""]
    texto = RELATORIO.read_text(encoding="utf-8")
    if "## Atualização v2b" in texto:
        texto = texto[: texto.index("## Atualização v2b")] + texto[texto.index("## Limitações"):]
    i = texto.index("## Limitações")
    lim = "- O detector de etiqueta (OCR + zero-shot CLIP) é heurístico e foi conferido por amostra pelo autor; fotos de etiqueta podem ter permanecido no treino e fotos de avaria podem ter sido removidas.\n"
    texto = texto[:i] + "\n".join(L) + "\n" + texto[i:].rstrip("\n") + "\n" + lim
    texto = texto.replace("Os modelos desta seção", "Os modelos desta seção")
    RELATORIO.write_text(texto, encoding="utf-8")

    print(json.dumps({"detector": det, "veredito": ver}, ensure_ascii=False, indent=1))
    for (v, u, k, tipo), r in sorted(res.items()):
        o = antigo.get((v, u, k), {})
        print(f"{v:>3} {u} {k:22} {tipo:7} AUC {fm(r['auc_media'], r['auc_desvio'])} AP {fm(r['ap_media'], r['ap_desvio'])} RATs {r['n_rats']} pos {r['n_positivas']}"
              + (f" | v2a {o.get('auc' if tipo == 'clip' else 'atalho'):.3f}" if o else ""))
    print("grupos:", grupos)
    print("treino:", treino)
    print(f"tempo {time.perf_counter() - inicio:.0f} s")


if __name__ == "__main__":
    main()
