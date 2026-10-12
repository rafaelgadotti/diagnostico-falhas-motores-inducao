"""
Valida se as caracteristicas de imagem (modelos congelados, extraidas por
extrair_features_v2.py) separam Rolamento e Bobinagem/Estator melhor que o
acaso e melhor que um atalho sem imagem. Nao salva modelo nenhum.

- Rotulos por RAT (tem_bobinagem_estator, tem_rolamento); cada foto herda os
  rotulos da sua RAT.
- Classificador: padronizacao + LogisticRegression(class_weight="balanced").
  C = 0.1 e o resultado principal; C = 0.01 e C = 1 entram so como
  sensibilidade. O C nao e escolhido olhando o resultado.
- Validacao: StratifiedGroupKFold(5), grupos = RAT, estratificado por
  tem_rolamento, repetida com 3 sementes fixas. A previsao e por foto; a
  avaliacao e por RAT, pela media das probabilidades das fotos.
- Universos: (A) dataset inteiro; (B) so RATs do lote 2, com a validacao
  feita so dentro do lote 2.
- Controle de atalho: o mesmo classificador, sem imagem, so com lote, faixa
  do numero da RAT (quintis), largura, altura, bytes e numero de fotos da RAT.
- Veredito por modelo, com regra fixa sobre a AUC media de tem_rolamento no
  universo B com C = 0.1 (ver funcao veredito).

Saidas (em dados/, fora do git):
  - relatorio_fotos_v2.md
  - previsoes_fotos_v2.csv (previsao por RAT, C = 0.1, media entre sementes)

Uso:
    backend/.venv/Scripts/python.exe backend/ml/validar_fotos_v2.py
"""

import csv
import json
import time
import warnings
from collections import defaultdict
from pathlib import Path

import numpy as np
from joblib import Parallel, delayed
from sklearn.compose import ColumnTransformer
from sklearn.exceptions import ConvergenceWarning
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, roc_auc_score
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import KBinsDiscretizer, StandardScaler

RAIZ = Path(__file__).resolve().parents[2]
DATASET_PATH = RAIZ / "dados" / "dataset_v2.csv"
RELATORIO_PATH = RAIZ / "dados" / "relatorio_fotos_v2.md"
PREVISOES_PATH = RAIZ / "dados" / "previsoes_fotos_v2.csv"

FEATURES_DIR = Path("D:/diagnostico-motores-dados/features_v2")
INDICE_PATH = FEATURES_DIR / "indice.csv"
LOG_EXTRACAO_PATH = FEATURES_DIR / "extracao_log.json"
DECISOES_PREPARACAO_PATH = FEATURES_DIR / "decisoes_preparacao.md"

MODELOS_IMAGEM = (("resnet34", "ResNet34"), ("dinov2", "DINOv2"), ("clip", "CLIP"))
ATALHO = "atalho"
NOME_ATALHO = "atalho (sem imagem)"
ROTULOS = ("tem_rolamento", "tem_bobinagem_estator")
UNIVERSOS = (("A", "dataset inteiro"), ("B", "só lote 2"))

C_PRINCIPAL = 0.1
VALORES_C = (0.01, 0.1, 1.0)
N_DOBRAS = 5
SEMENTES = (0, 1, 2)
LIMIAR = 0.5
MAX_ITER = 2000
N_QUINTIS = 5

# regra fixa do veredito (AUC de tem_rolamento, universo B, C principal)
ROTULO_VEREDITO, UNIVERSO_VEREDITO = "tem_rolamento", "B"
AUC_SEM_SINAL = 0.60
AUC_AUXILIAR = 0.75
GANHO_AUXILIAR = 0.10

# colunas da matriz do atalho: numero da RAT (vira quintis) + as demais (padronizadas)
COLUNAS_ATALHO = ("rat_numero", "lote", "largura", "altura", "bytes", "n_fotos")


def veredito(auc_modelo: float, auc_atalho: float) -> str:
    if auc_modelo <= AUC_SEM_SINAL or auc_modelo <= auc_atalho:
        return "sem sinal"
    if auc_modelo >= AUC_AUXILIAR and (auc_modelo - auc_atalho) >= GANHO_AUXILIAR:
        return "auxiliar"
    return "fraco"


def carregar_fotos() -> dict:
    """Uma linha por foto legivel, com os rotulos e os metadados da sua RAT."""
    with open(DATASET_PATH, "r", encoding="utf-8", newline="") as f:
        rats = {l["rat"]: l for l in csv.DictReader(f)}
    with open(INDICE_PATH, "r", encoding="utf-8", newline="") as f:
        indice = [l for l in csv.DictReader(f) if l["legivel"] == "1"]

    fotos_por_rat: dict[str, int] = defaultdict(int)
    for l in indice:
        fotos_por_rat[l["rat"]] += 1

    return {
        "caminho": np.array([l["caminho"] for l in indice]),
        "rat": np.array([l["rat"] for l in indice]),
        "lote": np.array([int(l["lote"]) for l in indice]),
        "y": {r: np.array([int(rats[l["rat"]][r]) for l in indice]) for r in ROTULOS},
        "atalho": np.array(
            [
                [int(l["rat"]), int(l["lote"]), int(l["largura"]), int(l["altura"]), int(l["bytes"]), fotos_por_rat[l["rat"]]]
                for l in indice
            ],
            dtype=float,
        ),
    }


def carregar_features(nome: str, caminhos: np.ndarray) -> np.ndarray | None:
    arquivo = FEATURES_DIR / f"{nome}.npz"
    if not arquivo.exists():
        return None
    with np.load(arquivo, allow_pickle=False) as dados:
        if list(dados["caminhos"]) != list(caminhos):
            return None
        return dados["features"].astype(np.float64)


def montar_classificador(tipo: str, c: float):
    regressao = LogisticRegression(C=c, class_weight="balanced", max_iter=MAX_ITER)
    if tipo != ATALHO:
        return make_pipeline(StandardScaler(), regressao)
    colunas = ColumnTransformer([
        # quintis calculados so na dobra de treino
        ("quintis", KBinsDiscretizer(n_bins=N_QUINTIS, encode="onehot-dense", strategy="quantile", subsample=None), [0]),
        ("numericas", StandardScaler(), list(range(1, len(COLUNAS_ATALHO)))),
    ])
    return make_pipeline(colunas, regressao)


def rodar_dobra(tipo: str, c: float, x: np.ndarray, y: np.ndarray, treino: np.ndarray, teste: np.ndarray) -> tuple[np.ndarray, bool]:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", ConvergenceWarning)
        warnings.simplefilter("ignore", UserWarning)   # quintis repetidos no KBinsDiscretizer
        warnings.simplefilter("ignore", FutureWarning)
        modelo = montar_classificador(tipo, c).fit(x[treino], y[treino])
    convergiu = bool(modelo[-1].n_iter_[0] < MAX_ITER)
    return modelo.predict_proba(x[teste])[:, 1], convergiu


def por_rat(rats: np.ndarray, valores: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    unicas, inverso = np.unique(rats, return_inverse=True)
    return unicas, np.bincount(inverso, weights=valores) / np.bincount(inverso)


def avaliar(tipo: str, x: np.ndarray, fotos: dict, mascara: np.ndarray, rotulo: str, c: float, executor: Parallel) -> dict:
    """Validacao cruzada repetida de um (modelo, universo, rotulo, C), avaliada por RAT."""
    x, rats = x[mascara], fotos["rat"][mascara]
    y = fotos["y"][rotulo][mascara]
    estrato = fotos["y"]["tem_rolamento"][mascara]

    divisoes = [
        (semente, treino, teste)
        for semente in SEMENTES
        for treino, teste in StratifiedGroupKFold(n_splits=N_DOBRAS, shuffle=True, random_state=semente).split(x, estrato, rats)
    ]
    saidas = executor(delayed(rodar_dobra)(tipo, c, x, y, treino, teste) for _, treino, teste in divisoes)

    aucs, aps = [], []
    confusao = np.zeros((2, 2), dtype=int)  # [real, previsto], somada sobre dobras e sementes
    probabilidades: dict[str, list[float]] = defaultdict(list)
    reais: dict[str, int] = {}
    for (_, _, teste), (prob_fotos, _) in zip(divisoes, saidas):
        rats_teste, prob = por_rat(rats[teste], prob_fotos)
        _, real = por_rat(rats[teste], y[teste].astype(float))
        real = real.astype(int)
        if len(set(real)) == 2:
            aucs.append(roc_auc_score(real, prob))
            aps.append(average_precision_score(real, prob))
        previsto = (prob >= LIMIAR).astype(int)
        for r, p in zip(real, previsto):
            confusao[r, p] += 1
        for rat, r, p in zip(rats_teste, real, prob):
            probabilidades[rat].append(float(p))
            reais[rat] = int(r)

    return {
        "auc_media": float(np.mean(aucs)), "auc_desvio": float(np.std(aucs)),
        "ap_media": float(np.mean(aps)), "ap_desvio": float(np.std(aps)),
        "dobras_validas": len(aucs),
        "confusao": confusao,
        "n_rats": len(reais), "n_positivas": int(sum(reais.values())),
        "prevalencia": sum(reais.values()) / len(reais),
        "nao_convergiram": sum(not convergiu for _, convergiu in saidas),
        "previsoes": {rat: (reais[rat], float(np.mean(p))) for rat, p in probabilidades.items()},
    }


def fmt(media: float, desvio: float) -> str:
    return f"{media:.3f} ± {desvio:.3f}"


def tabela_unica(resultados: dict, linhas: list[tuple[str, str]]) -> list[str]:
    colunas = [(r, u) for r in ROTULOS for u, _ in UNIVERSOS]
    saida = ["| Modelo | " + " | ".join(f"{r} ({u}) AUC | {r} ({u}) AP" for r, u in colunas) + " |"]
    saida.append("|---|" + "---|---|" * len(colunas))
    for chave, nome in linhas:
        celulas = []
        for r, u in colunas:
            res = resultados.get((chave, u, r, C_PRINCIPAL))
            celulas += [fmt(res["auc_media"], res["auc_desvio"]), fmt(res["ap_media"], res["ap_desvio"])] if res else ["não rodou", "não rodou"]
        saida.append(f"| {nome} | " + " | ".join(celulas) + " |")
    celulas = []
    for r, u in colunas:
        res = next((v for (_, uu, rr, _), v in resultados.items() if uu == u and rr == r), None)
        celulas += ["0.500", f"{res['prevalencia']:.3f}"] if res else ["–", "–"]
    saida.append("| prevalência (referência) | " + " | ".join(celulas) + " |")
    return saida


def escrever_relatorio(resultados: dict, linhas: list[tuple[str, str]], vereditos: dict, nao_rodou: list[str], decisoes: list[str], tempo_validacao: float, fotos: dict) -> None:
    log = json.loads(LOG_EXTRACAO_PATH.read_text(encoding="utf-8")) if LOG_EXTRACAO_PATH.exists() else {}
    amb = log.get("ambiente", {})
    r: list[str] = ["# Relatório — experimento de fotos v2 (modelos congelados)", ""]

    r += ["## Ambiente", ""]
    r += [
        f"- Espaço livre no início da extração: C: {amb.get('livre_C_GB', '?')} GB, D: {amb.get('livre_D_GB', '?')} GB",
        f"- GPU: {amb.get('gpu', '?')} ({amb.get('gpu_memoria_GB', '?')} GB)",
        f"- torch {amb.get('torch', '?')}, `torch.cuda.is_available()` = {amb.get('cuda_disponivel', '?')}, transformers {amb.get('transformers', '?')}",
        f"- Dispositivo usado na extração: {amb.get('dispositivo_usado', '?')}, lote inicial {log.get('lote_inicial', '?')}",
        f"- HF_HOME / TORCH_HOME: {amb.get('HF_HOME', '?')}",
        "",
    ]

    r += ["## Extração", ""]
    r += [
        f"- Fotos no dataset: {log.get('fotos_no_dataset', '?')} | legíveis: {log.get('fotos_legiveis', '?')} | puladas: {len(log.get('fotos_puladas', []))}",
        f"- Tempo de decodificação por passada: {log.get('tempo_decodificacao_s', '?')} s | tempo total da extração, somando as execuções: "
        f"{sum(log.get('execucoes_anteriores_s', [])) + log.get('tempo_total_s', 0):.1f} s ({len(log.get('execucoes_anteriores_s', [])) + 1} execução(ões))",
        "",
        "| Modelo | Situação | Tempo (s) | Fotos | Dimensões | Lote final |",
        "|---|---|---|---|---|---|",
    ]
    for nome, m in log.get("modelos", {}).items():
        r.append(f"| {nome} | {m.get('situacao', '?')} | {m.get('tempo_s', '–')} | {m.get('fotos_processadas', '–')} | {m.get('dimensoes', '–')} | {m.get('lote_final', '–')} |")
    for pulada in log.get("fotos_puladas", []):
        r.append(f"- Foto pulada: `{pulada['caminho']}` ({pulada['erro']})")
    r.append("")

    r += ["## Validação", ""]
    for u, descricao in UNIVERSOS:
        exemplo = next((v for (_, uu, rr, _), v in resultados.items() if uu == u and rr == "tem_rolamento"), None)
        exemplo_be = next((v for (_, uu, rr, _), v in resultados.items() if uu == u and rr == "tem_bobinagem_estator"), None)
        if exemplo and exemplo_be:
            n_fotos = int((fotos["lote"] == 2).sum()) if u == "B" else len(fotos["rat"])
            r.append(f"- Universo {u} ({descricao}): {exemplo['n_rats']} RATs, {n_fotos} fotos; tem_rolamento em {exemplo['n_positivas']} RATs, tem_bobinagem_estator em {exemplo_be['n_positivas']} RATs")
    r += [
        f"- StratifiedGroupKFold({N_DOBRAS}) por RAT, estratificado por tem_rolamento, sementes {SEMENTES}: {N_DOBRAS * len(SEMENTES)} dobras por resultado",
        f"- Média ± desvio entre dobras e sementes, avaliação por RAT (média das probabilidades das fotos). Tempo da validação: {tempo_validacao:.0f} s",
        "",
        f"### Tabela única (C = {C_PRINCIPAL})",
        "",
    ]
    r += tabela_unica(resultados, linhas)
    r += ["", "A linha de prevalência é a referência do acaso: AUC 0,5 e AP igual à proporção de RATs positivas.", ""]

    r += ["## Veredito", ""]
    r += [
        f"Regra fixa, sobre a AUC média de {ROTULO_VEREDITO} no universo {UNIVERSO_VEREDITO} com C = {C_PRINCIPAL}:",
        f"- \"sem sinal\": AUC <= {AUC_SEM_SINAL:.2f} OU AUC <= AUC do atalho;",
        f"- \"auxiliar\": AUC >= {AUC_AUXILIAR:.2f} E (AUC - AUC do atalho) >= {GANHO_AUXILIAR:.2f};",
        "- \"fraco\": todos os outros casos.",
        "",
        "| Modelo | AUC | AUC do atalho | Diferença | Veredito |",
        "|---|---|---|---|---|",
    ]
    for nome, v in vereditos.items():
        r.append(f"| {nome} | {v['auc']:.3f} | {v['auc_atalho']:.3f} | {v['auc'] - v['auc_atalho']:+.3f} | **{v['veredito']}** |")
    if not vereditos:
        r.append("| – | – | – | – | não calculado |")
    r.append("")

    r += ["## Sensibilidade ao C", "", "| Modelo | Universo | Rótulo | " + " | ".join(f"AUC (C={c:g}) | AP (C={c:g})" for c in VALORES_C) + " |", "|---|---|---|" + "---|---|" * len(VALORES_C)]
    for chave, nome in linhas:
        for u, _ in UNIVERSOS:
            for rotulo in ROTULOS:
                celulas = []
                for c in VALORES_C:
                    res = resultados.get((chave, u, rotulo, c))
                    celulas += [fmt(res["auc_media"], res["auc_desvio"]), fmt(res["ap_media"], res["ap_desvio"])] if res else ["–", "–"]
                r.append(f"| {nome} | {u} | {rotulo} | " + " | ".join(celulas) + " |")
    r.append("")

    r += [
        f"## Matrizes de confusão agregadas (C = {C_PRINCIPAL}, limiar {LIMIAR})",
        "",
        f"Por RAT, somadas sobre as dobras e as {len(SEMENTES)} sementes (cada RAT conta {len(SEMENTES)} vezes).",
        "",
        "| Modelo | Universo | Rótulo | VN | FP | FN | VP |",
        "|---|---|---|---|---|---|---|",
    ]
    for chave, nome in linhas:
        for u, _ in UNIVERSOS:
            for rotulo in ROTULOS:
                res = resultados.get((chave, u, rotulo, C_PRINCIPAL))
                if res:
                    m = res["confusao"]
                    r.append(f"| {nome} | {u} | {rotulo} | {m[0, 0]} | {m[0, 1]} | {m[1, 0]} | {m[1, 1]} |")
    r.append("")

    r += ["## Decisões tomadas no caminho", ""]
    if DECISOES_PREPARACAO_PATH.exists():
        r += [DECISOES_PREPARACAO_PATH.read_text(encoding="utf-8").strip()]
    r += [f"- Extração: {d}" for d in log.get("decisoes", [])]
    r += [f"- Validação: {d}" for d in decisoes]
    r.append("")

    r += ["## O que não rodou", ""]
    r += [f"- {item}" for item in nao_rodou] or ["- Nada: todos os passos rodaram."]
    r.append("")

    r += [
        "## Limitações conhecidas",
        "",
        "1. Os rótulos das fotos vêm de regras sobre texto e não foram conferidos à mão.",
        "2. O Rolamento está concentrado no lote 2.",
        "3. Fotos da mesma RAT não são independentes, por isso a avaliação é por RAT.",
        "",
    ]
    RELATORIO_PATH.write_text("\n".join(r), encoding="utf-8")


def main() -> None:
    inicio = time.perf_counter()
    fotos = carregar_fotos()
    print(f"Fotos legíveis: {len(fotos['rat'])} | RATs: {len(set(fotos['rat']))}", flush=True)

    nao_rodou: list[str] = []
    matrizes = {ATALHO: fotos["atalho"]}
    linhas = []
    for chave, nome in MODELOS_IMAGEM:
        features = carregar_features(chave, fotos["caminho"])
        if features is None:
            nao_rodou.append(f"{nome}: sem arquivo de características que bata com o índice ({FEATURES_DIR / (chave + '.npz')})")
            continue
        matrizes[chave] = features
        linhas.append((chave, nome))
    linhas.append((ATALHO, NOME_ATALHO))

    mascaras = {"A": np.ones(len(fotos["rat"]), dtype=bool), "B": fotos["lote"] == 2}
    resultados = {}
    with Parallel(n_jobs=-1) as executor:
        for chave, nome in linhas:
            for u, _ in UNIVERSOS:
                for rotulo in ROTULOS:
                    for c in VALORES_C:
                        try:
                            resultados[(chave, u, rotulo, c)] = avaliar(chave, matrizes[chave], fotos, mascaras[u], rotulo, c, executor)
                        except Exception as erro:
                            nao_rodou.append(f"{nome}, universo {u}, {rotulo}, C={c:g}: {type(erro).__name__}: {erro}")
            print(f"  {nome}: validado ({time.perf_counter() - inicio:.0f} s)", flush=True)

    vereditos = {}
    atalho = resultados.get((ATALHO, UNIVERSO_VEREDITO, ROTULO_VEREDITO, C_PRINCIPAL))
    for chave, nome in MODELOS_IMAGEM:
        res = resultados.get((chave, UNIVERSO_VEREDITO, ROTULO_VEREDITO, C_PRINCIPAL))
        if res and atalho:
            vereditos[nome] = {"auc": res["auc_media"], "auc_atalho": atalho["auc_media"], "veredito": veredito(res["auc_media"], atalho["auc_media"])}
        else:
            nao_rodou.append(f"veredito de {nome}: faltou o resultado do modelo ou do atalho")

    decisoes = [
        "os quintis do número da RAT (atalho) são calculados só na dobra de treino, dentro do pipeline; as demais colunas do atalho são padronizadas",
        "o nº de fotos da RAT (atalho) conta as fotos legíveis depois da deduplicação do dataset",
        "no universo B o atalho recebe a coluna `lote` constante; ela é mantida para o classificador ser o mesmo",
        "a estratificação é sempre por tem_rolamento, inclusive quando o rótulo avaliado é tem_bobinagem_estator",
        f"LogisticRegression com max_iter = {MAX_ITER}; ajustes que não convergiram: "
        + (", ".join(f"{nome} {u} {r} C={c:g}: {res['nao_convergiram']}" for (ch, u, r, c), res in resultados.items() for k, nome in linhas if k == ch and res["nao_convergiram"]) or "nenhum"),
        "a matriz de confusão soma as previsões por RAT das 3 sementes; as previsões gravadas em previsoes_fotos_v2.csv são a média das 3 sementes",
    ]

    with open(PREVISOES_PATH, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["universo", "modelo", "rotulo", "C", "rat", "real", "probabilidade_media"])
        for (chave, u, rotulo, c), res in resultados.items():
            if c != C_PRINCIPAL:
                continue
            for rat, (real, prob) in sorted(res["previsoes"].items(), key=lambda item: int(item[0])):
                writer.writerow([u, chave, rotulo, c, rat, real, f"{prob:.4f}"])

    tempo = time.perf_counter() - inicio
    escrever_relatorio(resultados, linhas, vereditos, nao_rodou, decisoes, tempo, fotos)

    print()
    print("\n".join(tabela_unica(resultados, linhas)))
    print()
    for nome, v in vereditos.items():
        print(f"Veredito {nome}: {v['veredito']} (AUC {v['auc']:.3f}, atalho {v['auc_atalho']:.3f})")
    print(f"\nNão rodou: {nao_rodou or 'nada'}")
    print(f"Tempo da validação: {tempo:.0f} s")
    print(f"Relatório: {RELATORIO_PATH}\nPrevisões: {PREVISOES_PATH}")


if __name__ == "__main__":
    main()
