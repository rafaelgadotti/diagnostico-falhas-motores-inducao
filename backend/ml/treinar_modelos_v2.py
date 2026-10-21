"""Treina e salva os modelos de producao v2 (texto TF-IDF e foto CLIP) e valida a
robustez da foto em tres variantes. Nao altera dataset_v2.csv nem outros scripts.

Saidas: D:/diagnostico-motores-dados/modelos_v2/{texto_tfidf.joblib, foto_clip.joblib,
metadata.json}, dados/modelos_v2/revisao_etiquetas.png e dados/relatorio_modelos_v2.md
(tudo fora do git).
"""

import csv
import importlib.metadata as md
import json
import platform
import re
import sys
import time
import traceback
import unicodedata
from collections import defaultdict
from datetime import datetime
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import sklearn
from joblib import Parallel
from PIL import Image, ImageDraw, ImageFont, ImageOps
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

sys.path.insert(0, str(Path(__file__).parent))
import validar_fotos_v2 as vf  # noqa: E402  (so constantes e funcoes; main() nao roda)
from pre_texto import preprocessar  # noqa: E402

RAIZ = Path(__file__).resolve().parents[2]
DATASET = RAIZ / "dados" / "dataset_v2.csv"
EXCLUIR = RAIZ / "dados" / "casos_demo_excluir_do_treino.csv"
RELATORIO = RAIZ / "dados" / "relatorio_modelos_v2.md"
PNG = RAIZ / "dados" / "modelos_v2" / "revisao_etiquetas.png"

EXT = Path("D:/diagnostico-motores-dados")
FEATURES = EXT / "features_v2"
OCR = EXT / "ocr_etiqueta" / "resultados.csv"
SAIDA = EXT / "modelos_v2"

VERSAO_TEXTO = "texto-tfidf-v2"
VERSAO_FOTO = "foto-clip-v2"
CLIP_ID = "openai/clip-vit-base-patch32"
CLIP_REVISAO = "bf8895cff1da285aa497db31204d14464adcaa7c"
ROTULOS = ("tem_bobinagem_estator", "tem_rolamento")
K = 5
LIMIAR_DUPLICATA = 0.95
C = 0.1
VARIANTES = (("i", "todas as fotos"), ("ii", "sem etiquetas prováveis"), ("iii", "sem etiquetas e sem RATs com foto quase duplicada"))

falhas: list[str] = []


def sem_acento(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", s.lower()) if unicodedata.category(c) != "Mn")


def tamanho(p: Path) -> str:
    n = p.stat().st_size
    return f"{n / 2**20:.2f} MB" if n >= 2**20 else f"{n / 1024:.1f} KB"


def carregar_dataset(excluidas: set[str]):
    with open(DATASET, encoding="utf-8", newline="") as f:
        todas = list(csv.DictReader(f))
    return todas, [r for r in todas if r["rat"] not in excluidas]


# ---------------------------------------------------------------- TEXTO
def texto(linhas: list[dict], excluidas: set[str], rel: dict) -> None:
    from preparar_texto import preprocessar as original  # importa fitz; so para a prova

    relatos = [r["relato_bruto"] for r in linhas if r["relato_bruto"].strip()]
    rng = np.random.default_rng(0)
    amostra = [relatos[i] for i in rng.choice(len(relatos), 20, replace=False)]
    identicos = sum(original(t) == preprocessar(t) for t in amostra)
    rel["prova_pre_texto"] = f"{identicos}/20 relatos com saída idêntica entre preparar_texto e pre_texto"

    docs = []
    for r in linhas:
        if not r["relato_bruto"].strip():
            continue
        t = preprocessar(r["relato_bruto"])
        if t:
            docs.append((r, t))
    rel["texto_sem_relato"] = len(linhas) - len(docs)
    rats = [d[0]["rat"] for d in docs]
    y = {k: np.array([int(d[0][k]) for d in docs]) for k in ROTULOS}
    lote = np.array([int(d[0]["lote"]) for d in docs])

    vec = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, min_df=2, strip_accents="unicode")
    X = vec.fit_transform([d[1] for d in docs])
    artefato = {
        "versao": VERSAO_TEXTO, "sklearn": sklearn.__version__, "k": K, "metrica": "cosseno",
        "vetorizador": vec, "matriz": X, "rat": rats,
        "tem_bobinagem_estator": y["tem_bobinagem_estator"], "tem_rolamento": y["tem_rolamento"], "lote": lote,
    }
    joblib.dump(artefato, SAIDA / "texto_tfidf.joblib")

    # sanidade: leave-one-out agrupado por RAT (1 documento por RAT => excluir o proprio)
    sim = (X @ X.T).toarray()
    np.fill_diagonal(sim, -np.inf)
    viz = np.argsort(-sim, axis=1)[:, :K]
    san = {}
    for k in ROTULOS:
        voto = (y[k][viz].mean(axis=1) >= 0.5).astype(int)
        prev = y[k].mean()
        san[k] = {"concordancia": float((voto == y[k]).mean()), "maioria": float(max(prev, 1 - prev)), "positivas": int(y[k].sum())}
    unicos = len({d[1] for d in docs})
    rel["texto"] = {
        "n_rats": len(docs), "vocabulario": len(vec.vocabulary_), "sanidade": san, "textos_repetidos": len(docs) - unicos,
        "por_lote": {int(l): int((lote == l).sum()) for l in np.unique(lote)},
        "por_rotulo": {k: int(y[k].sum()) for k in ROTULOS},
    }


# ---------------------------------------------------------------- FOTO
def marcar_etiquetas(caminhos: list[str]) -> dict[str, bool]:
    ocr = pd.read_csv(OCR, dtype=str, keep_default_na=False)
    bruto = dict(zip(ocr["caminho"], ocr["texto_bruto"]))
    marcado = {}
    for c in caminhos:
        t = bruto.get(c, "")
        n = sem_acento(t)
        marcado[c] = bool(
            re.search(r"\d{4}\.\d{4}", n)
            or any(p in n for p in ("famac", "motobomba", "m3/h", "mca", "cnpj"))
            or re.search(r"(?<![a-z])ip\s*\d{2}", n)
            or len(t.strip()) >= 80
        )
    rel_sem_ocr = sum(c not in bruto for c in caminhos)
    return marcado, bruto, rel_sem_ocr


def abrir(caminho: str) -> Image.Image:
    p = Path(caminho)
    with Image.open(p if p.is_absolute() else RAIZ / p) as im:
        return ImageOps.exif_transpose(im).convert("RGB")


def grade_revisao(rats, caminhos, marcado, bruto):
    rng = np.random.default_rng(0)
    idx_m = [i for i, c in enumerate(caminhos) if marcado[c]]
    escolhidas = list(rng.choice(idx_m, min(8, len(idx_m)), replace=False))
    nao = sorted((i for i, c in enumerate(caminhos) if not marcado[c]), key=lambda i: -len(bruto.get(caminhos[i], "").strip()))
    escolhidas += nao[:8]
    try:
        fonte = ImageFont.truetype("arial.ttf", 18)
    except OSError:
        fonte = ImageFont.load_default()
    w, h, topo = 320, 240, 26
    tela = Image.new("RGB", (4 * w, 4 * (h + topo)), "white")
    d = ImageDraw.Draw(tela)
    for n, i in enumerate(escolhidas):
        x, y = (n % 4) * w, (n // 4) * (h + topo)
        grupo = "MARCADA" if n < min(8, len(idx_m)) else "não marcada"
        d.text((x + 4, y + 3), f"RAT {rats[i]} - {grupo}", fill="black", font=fonte)
        try:
            im = abrir(caminhos[i])
            im.thumbnail((w - 4, h - 4))
            tela.paste(im, (x + 2, y + topo))
        except Exception as e:  # noqa: BLE001
            d.text((x + 4, y + topo + 4), f"erro: {type(e).__name__}", fill="red", font=fonte)
    tela.save(PNG)


def construir(fotos: dict, mascara: np.ndarray) -> dict:
    """Subconjunto de fotos com o atalho recalculado (n de fotos da RAT no subconjunto)."""
    rats = fotos["rat"][mascara]
    cont = defaultdict(int)
    for r in rats:
        cont[r] += 1
    atalho = fotos["atalho"][mascara].copy()
    atalho[:, 5] = [cont[r] for r in rats]
    return {
        "rat": rats, "lote": fotos["lote"][mascara], "caminho": fotos["caminho"][mascara],
        "y": {k: v[mascara] for k, v in fotos["y"].items()}, "atalho": atalho,
    }


def foto(linhas_todas, linhas, excluidas: set[str], rel: dict) -> None:
    rotulos_rat = {r["rat"]: r for r in linhas_todas}
    ind = pd.read_csv(FEATURES / "indice.csv", dtype=str, keep_default_na=False)
    ind = ind[ind["legivel"] == "1"].reset_index(drop=True)
    npz = np.load(FEATURES / "clip.npz", allow_pickle=False)
    assert list(npz["caminhos"]) == list(ind["caminho"]), "clip.npz nao bate com indice.csv"
    feats = npz["features"].astype(np.float64)

    # fora os casos de demo
    manter = ~ind["rat"].isin(excluidas).to_numpy()
    ind, feats = ind[manter].reset_index(drop=True), feats[manter]
    rel["fotos_legiveis_sem_demo"] = len(ind)
    rel["rats_foto_sem_demo"] = int(ind["rat"].nunique())

    cont = ind.groupby("rat")["rat"].transform("size").to_numpy()
    fotos = {
        "caminho": ind["caminho"].to_numpy(), "rat": ind["rat"].to_numpy(), "lote": ind["lote"].astype(int).to_numpy(),
        "y": {k: np.array([int(rotulos_rat[r][k]) for r in ind["rat"]]) for k in ROTULOS},
        "atalho": np.array([[int(r), int(l), int(w), int(a), int(b), n] for r, l, w, a, b, n in zip(ind["rat"], ind["lote"], ind["largura"], ind["altura"], ind["bytes"], cont)], dtype=float),
    }

    # etiquetas provaveis
    caminhos = list(fotos["caminho"])
    marcado, bruto, sem_ocr = marcar_etiquetas(caminhos)
    eh_et = np.array([marcado[c] for c in caminhos])
    rats_todas = sorted(set(fotos["rat"]), key=int)
    rats_com = {r for r, e in zip(fotos["rat"], eh_et) if e}
    resto = defaultdict(int)
    for r, e in zip(fotos["rat"], eh_et):
        if not e:
            resto[r] += 1
    sem_det = [r for r in rats_todas if r not in rats_com]
    sobra = np.array([resto.get(r, 0) for r in rats_todas])
    rel["etiquetas"] = {
        "fotos_marcadas": int(eh_et.sum()), "fotos_total": len(eh_et), "fotos_sem_linha_no_ocr": sem_ocr,
        "rats_com_marcada": len(rats_com), "rats_total": len(rats_todas), "rats_sem_deteccao": len(sem_det),
        "pct_sem_deteccao": 100 * len(sem_det) / len(rats_todas),
        "rats_sem_foto_restante": int((sobra == 0).sum()),
        "sobra_min": int(sobra.min()), "sobra_mediana": float(np.median(sobra)), "sobra_max": int(sobra.max()),
        "sobra_dist": {int(k): int((sobra == k).sum()) for k in np.unique(sobra)},
    }
    try:
        grade_revisao(list(fotos["rat"]), caminhos, marcado, bruto)
    except Exception as e:  # noqa: BLE001
        falhas.append(f"revisao_etiquetas.png: {type(e).__name__}: {e}")

    # quase duplicatas entre RATs diferentes (sobre as fotos sem etiqueta)
    nao_et = ~eh_et
    idx = np.where(nao_et)[0]
    xn = feats[idx] / np.linalg.norm(feats[idx], axis=1, keepdims=True)
    sim = xn @ xn.T
    r_idx = fotos["rat"][idx]
    outra = r_idx[:, None] != r_idx[None, :]
    par = np.argwhere((sim >= LIMIAR_DUPLICATA) & outra)
    rats_dup = {r_idx[i] for i, _ in par} | {r_idx[j] for _, j in par}
    rel["duplicatas"] = {"pares_de_fotos": int(len(par) // 2), "rats_removidas": len(rats_dup)}

    mascaras = {
        "i": np.ones(len(eh_et), bool),
        "ii": nao_et,
        "iii": nao_et & ~np.isin(fotos["rat"], list(rats_dup)),
    }

    # validacao
    resultados = {}
    with Parallel(n_jobs=-1) as ex:
        for v, mv in mascaras.items():
            fv = construir(fotos, mv)
            xv = {"clip": feats[mv], vf.ATALHO: fv["atalho"]}
            for u in ("A", "B"):
                mu = np.ones(len(fv["rat"]), bool) if u == "A" else fv["lote"] == 2
                for k in ROTULOS:
                    for tipo in ("clip", vf.ATALHO):
                        try:
                            resultados[(v, u, k, tipo)] = vf.avaliar(tipo, xv[tipo], fv, mu, k, C, ex)
                        except Exception as e:  # noqa: BLE001
                            falhas.append(f"validação {v}/{u}/{k}/{tipo}: {type(e).__name__}: {e}")
            rel.setdefault("variantes_n", {})[v] = {"fotos": int(mv.sum()), "rats": int(len(set(fotos["rat"][mv])))}
    rel["resultados"] = resultados

    # probabilidade media por grupo (variante ii)
    grupos = {}
    for u in ("A", "B"):
        res = resultados.get(("ii", u, "tem_rolamento", "clip"))
        if not res:
            continue
        g = defaultdict(list)
        for rat, (_, p) in res["previsoes"].items():
            b, r = int(rotulos_rat[rat]["tem_bobinagem_estator"]), int(rotulos_rat[rat]["tem_rolamento"])
            g[{(1, 0): "só Bobinagem/Estator", (0, 1): "só Rolamento", (1, 1): "ambos"}.get((b, r), "nenhum dos dois")].append(p)
        grupos[u] = {k: (len(v), float(np.mean(v))) for k, v in g.items()}
    rel["grupos"] = grupos

    # veredito
    ra, rb = resultados.get(("iii", "B", "tem_rolamento", "clip")), resultados.get(("iii", "B", "tem_rolamento", vf.ATALHO))
    if ra and rb and ra["dobras_validas"] and rb["dobras_validas"]:
        rel["veredito"] = {"auc": ra["auc_media"], "auc_atalho": rb["auc_media"], "valor": vf.veredito(ra["auc_media"], rb["auc_media"])}
    else:
        rel["veredito"] = {"valor": "indeterminado", "auc": None, "auc_atalho": None}
        falhas.append("veredito: universo B da variante (iii) sem dobras válidas")

    # treino final: variante (ii)
    mv = mascaras["ii"]
    fv = construir(fotos, mv)
    modelos = {}
    for k in ROTULOS:
        modelos[k] = make_pipeline(StandardScaler(), LogisticRegression(C=C, class_weight="balanced", max_iter=vf.MAX_ITER)).fit(feats[mv], fv["y"][k])
    joblib.dump({
        "versao": VERSAO_FOTO, "sklearn": sklearn.__version__, "modelo_imagem": CLIP_ID, "revisao_clip": CLIP_REVISAO,
        "dimensoes": int(feats.shape[1]), "C": C, "agregacao": "média das probabilidades por RAT",
        "veredito": rel["veredito"]["valor"], "modelos": modelos,
    }, SAIDA / "foto_clip.joblib")
    rats_f = sorted(set(fv["rat"]), key=int)
    rot_rat = {k: {r: int(rotulos_rat[r][k]) for r in rats_f} for k in ROTULOS}
    lote_rat = {r: int(rotulos_rat[r]["lote"]) for r in rats_f}
    rel["treino_foto"] = {
        "rats": len(rats_f), "fotos": int(mv.sum()),
        "por_rotulo": {k: {"rats_positivas": sum(rot_rat[k].values()), "fotos_positivas": int(fv["y"][k].sum())} for k in ROTULOS},
        "por_lote": {int(l): {"rats": sum(lote_rat[r] == l for r in rats_f), "fotos": int((fv["lote"] == l).sum())} for l in sorted(set(lote_rat.values()))},
    }


# ---------------------------------------------------------------- RELATORIO
def fmt(m, d):
    return f"{m:.3f} ± {d:.3f}"


def escrever(rel: dict, excluidas: list[str], n_excl_dataset: int, tempo: float, arquivos: list[Path], ambiente: dict) -> None:
    L = ["# Relatório dos modelos v2 (texto e foto)", "", f"Gerado em {rel['data']}. Tempo total: {tempo:.0f} s.", ""]
    L += ["## Exclusões", f"- RATs de demonstração excluídas do treino e dos índices: {len(excluidas)} ({', '.join(excluidas)}).",
          f"- Dessas, {n_excl_dataset} estavam no dataset_v2.csv.", ""]
    t = rel.get("texto")
    if t:
        L += ["## Texto", f"- RATs no índice: {t['n_rats']} (sem relato utilizável: {rel['texto_sem_relato']}); vocabulário: {t['vocabulario']} termos.",
              f"- Positivas: {t['por_rotulo']}; por lote: {t['por_lote']}.", f"- {rel['prova_pre_texto']}.",
              f"- Relatos repetidos (mesmo texto pré-processado de outra RAT): {t['textos_repetidos']}.", "",
              "### Verificação de sanidade do texto",
              "> **Aviso:** isto NÃO é validação independente. Os rótulos vêm de regras aplicadas sobre o próprio relato, então a concordância mede o quanto o relato reproduz a regra, não acerto sobre a realidade.", "",
              "Leave-one-out agrupado por RAT, voto dos 5 vizinhos (cosseno).", "",
              "| Rótulo | Positivas | Concordância do voto | Maioria (baseline) |", "|---|---|---|---|"]
        for k, s in t["sanidade"].items():
            L.append(f"| {k} | {s['positivas']} | {s['concordancia']:.3f} | {s['maioria']:.3f} |")
        L.append("")
    e = rel.get("etiquetas")
    if e:
        L += ["## Etiquetas removidas do treino da foto",
              f"- Fotos legíveis (sem os casos de demo): {e['fotos_total']} em {rel['rats_foto_sem_demo']} RATs.",
              f"- Fotos marcadas como etiqueta provável: {e['fotos_marcadas']} (sem linha no OCR: {e['fotos_sem_linha_no_ocr']}, tratadas como não marcadas).",
              f"- RATs com pelo menos uma foto marcada: {e['rats_com_marcada']}/{e['rats_total']}.",
              f"- RATs sem NENHUMA foto marcada (etiqueta não detectada): {e['rats_sem_deteccao']} ({e['pct_sem_deteccao']:.1f}%).",
              f"- Fotos que sobram por RAT: mín {e['sobra_min']}, mediana {e['sobra_mediana']:.1f}, máx {e['sobra_max']}; distribuição {e['sobra_dist']}. RATs sem nenhuma foto restante (fora do treino da foto): {e['rats_sem_foto_restante']}.",
              f"- RATs com foto quase duplicada em outra RAT (cosseno CLIP ≥ {LIMIAR_DUPLICATA}): {rel['duplicatas']['rats_removidas']} ({rel['duplicatas']['pares_de_fotos']} pares de fotos), removidas só na variante (iii).",
              f"- Grade de conferência: {PNG}", ""]
    res = rel.get("resultados")
    if res:
        L += ["## Validação de robustez da foto (CLIP, C=0,1, StratifiedGroupKFold(5) por RAT, 3 sementes)", "",
              "| Variante | Universo | Rótulo | RATs (positivas) | CLIP AUC | CLIP AP | Atalho AUC | Atalho AP |", "|---|---|---|---|---|---|---|---|"]
        for v, nome in VARIANTES:
            for u in ("A", "B"):
                for k in ROTULOS:
                    a, b = res.get((v, u, k, "clip")), res.get((v, u, k, vf.ATALHO))
                    if not a:
                        L.append(f"| ({v}) {nome} | {u} | {k} | não rodou | | | | |")
                        continue
                    L.append(f"| ({v}) {nome} | {u} | {k} | {a['n_rats']} ({a['n_positivas']}) | {fmt(a['auc_media'], a['auc_desvio'])} | {fmt(a['ap_media'], a['ap_desvio'])} | "
                             + (f"{fmt(b['auc_media'], b['auc_desvio'])} | {fmt(b['ap_media'], b['ap_desvio'])} |" if b else "não rodou | |"))
        L += ["", "### Probabilidade média prevista de tem_rolamento por grupo (variante ii, CLIP)", "", "| Universo | Grupo | RATs | Prob. média |", "|---|---|---|---|"]
        for u, g in rel["grupos"].items():
            for nome, (n, p) in g.items():
                L.append(f"| {u} | {nome} | {n} | {p:.3f} |")
        v = rel["veredito"]
        L += ["", "## Veredito da foto",
              "Regra fixada antes: AUC média de tem_rolamento no universo B da variante (iii); \"sem sinal\" se AUC ≤ 0,60 ou ≤ AUC do atalho; \"auxiliar\" se AUC ≥ 0,75 e (AUC − atalho) ≥ 0,10; \"fraco\" nos demais.", "",
              f"**{v['valor']}**" + (f" (AUC {v['auc']:.3f}; atalho {v['auc_atalho']:.3f})" if v["auc"] is not None else ""), ""]
    tf = rel.get("treino_foto")
    if tf:
        L += ["## Contagens do treino final da foto (variante ii)", f"- RATs: {tf['rats']}; fotos: {tf['fotos']}.", f"- Por rótulo: {tf['por_rotulo']}.", f"- Por lote: {tf['por_lote']}.", ""]
    L += ["## Arquivos gerados", *[f"- {a}: {tamanho(a)}" for a in arquivos if a.exists()], "",
          "## Ambiente", *[f"- {k}: {v}" for k, v in ambiente.items()], ""]
    L += ["## Não rodou / falhas", *([f"- {f}" for f in falhas] or ["- nada"]), ""]
    L += ["## Limitações",
          "- Os rótulos vêm de regras aplicadas sobre texto e não foram conferidos à mão.",
          "- O Rolamento está concentrado no lote 2; por isso o universo B é o que mede o sinal da imagem sem o efeito do lote.",
          "- Fotos da mesma RAT não são independentes; a validação agrupa por RAT, mas o treino final usa todas as fotos.",
          "- Os modelos só cobrem Bobinagem/Estator e Rolamento; qualquer outra falha cai fora do alcance.",
          "- A detecção de etiqueta é heurística sobre OCR; fotos de etiqueta mal lidas podem ter permanecido no treino."]
    if e and e["pct_sem_deteccao"] > 20:
        L.append(f"- Mais de 20% das RATs ficaram sem etiqueta detectada ({e['pct_sem_deteccao']:.1f}%): a remoção de etiquetas pode estar incompleta.")
    if t:
        L.append("- No texto, a concordância do leave-one-out não é validação independente (rótulos derivados do próprio relato).")
    RELATORIO.write_text("\n".join(L), encoding="utf-8")


def main() -> None:
    inicio = time.perf_counter()
    SAIDA.mkdir(parents=True, exist_ok=True)
    PNG.parent.mkdir(parents=True, exist_ok=True)
    with open(EXCLUIR, encoding="utf-8", newline="") as f:
        excl = [r["rat"] for r in csv.DictReader(f)]
    excluidas = set(excl)
    todas, linhas = carregar_dataset(excluidas)
    n_excl_dataset = len(todas) - len(linhas)
    rel: dict = {"data": datetime.now().strftime("%Y-%m-%d %H:%M")}
    print(f"RATs no dataset: {len(todas)}; excluídas presentes: {n_excl_dataset}; restantes: {len(linhas)}", flush=True)

    for nome, fn in (("texto", lambda: texto(linhas, excluidas, rel)), ("foto", lambda: foto(todas, linhas, excluidas, rel))):
        try:
            fn()
            print(f"{nome}: ok ({time.perf_counter() - inicio:.0f} s)", flush=True)
        except Exception as e:  # noqa: BLE001
            falhas.append(f"{nome}: {type(e).__name__}: {e}")
            traceback.print_exc()

    libs = {n: md.version(n) for n in ("scikit-learn", "numpy", "pandas", "scipy", "joblib", "torch", "transformers", "pillow")}
    ambiente = {"python": platform.python_version(), "so": platform.platform(), **libs}
    arquivos = [SAIDA / "texto_tfidf.joblib", SAIDA / "foto_clip.joblib", SAIDA / "metadata.json", PNG, RELATORIO]
    tempo = time.perf_counter() - inicio

    v = rel.get("veredito", {})
    res = rel.get("resultados", {})
    metr = {}
    for u in ("A", "B"):
        for k in ROTULOS:
            a, b = res.get(("iii", u, k, "clip")), res.get(("iii", u, k, vf.ATALHO))
            if a:
                metr[f"{u}/{k}"] = {"clip_auc": a["auc_media"], "clip_auc_desvio": a["auc_desvio"], "clip_ap": a["ap_media"], "clip_ap_desvio": a["ap_desvio"],
                                    "atalho_auc": b["auc_media"] if b else None, "rats": a["n_rats"], "positivas": a["n_positivas"]}
    meta = {
        "versao_texto": VERSAO_TEXTO, "versao_foto": VERSAO_FOTO, "data": rel["data"],
        "treino_texto": rel.get("texto", {}) and {"rats": rel["texto"]["n_rats"], "positivas_por_rotulo": rel["texto"]["por_rotulo"], "rats_por_lote": rel["texto"]["por_lote"]},
        "treino_foto": rel.get("treino_foto"), "rats_excluidas": [int(r) for r in excl],
        "clip": {"id": CLIP_ID, "revisao": CLIP_REVISAO}, "bibliotecas": libs, "veredito_foto": v.get("valor"),
        "metricas_variante_iii": metr,
    }
    (SAIDA / "metadata.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    escrever(rel, excl, n_excl_dataset, tempo, arquivos, ambiente)

    # resumo para o terminal
    print(f"\nTempo total: {tempo:.0f} s | {ambiente}")
    print(json.dumps({k: rel[k] for k in ("texto", "etiquetas", "duplicatas", "variantes_n", "grupos", "veredito", "treino_foto") if k in rel}, ensure_ascii=False, indent=1, default=str))
    for (vv, u, k, tipo), r in sorted(res.items()):
        print(f"{vv:>3} {u} {k:22} {tipo:7} AUC {fmt(r['auc_media'], r['auc_desvio'])} AP {fmt(r['ap_media'], r['ap_desvio'])} (RATs {r['n_rats']}, pos {r['n_positivas']})")
    print("Falhas:", falhas or "nenhuma")


if __name__ == "__main__":
    main()
