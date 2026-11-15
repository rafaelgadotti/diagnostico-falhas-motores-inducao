"""
Diagnostico do Experimento B (classificador binario Bobinagem vs
Nao_bobinagem, ver experimentos_classificador.py) usando as probabilidades
previstas em vez de so o rotulo final.

Reproduz o MESMO StratifiedGroupKFold(5, shuffle=True, random_state=42) e o
mesmo LogisticRegression(class_weight="balanced") do experimento B -- os
folds e o modelo saem identicos, so extraimos mais informacao (a
probabilidade, nao so o argmax) do mesmo processo.

Calcula, sobre os 183 RATs (uma predicao por RAT, juntando os 5 folds):
- ROC-AUC
- Average Precision (area sob a curva precisao-recall)
- precisao/recall de "Nao_bobinagem" em varios limiares
- acuracia de um modelo trivial que sempre preve "Bobinagem"

Uso:
    backend/.venv/Scripts/python.exe backend/ml/diagnostico_experimento_b.py
"""

from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    average_precision_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import StratifiedGroupKFold

FEATURES_PATH = Path(__file__).parent / "features_visao.parquet"


def carregar_dados():
    df = pd.read_parquet(FEATURES_PATH)
    cols_feature = [c for c in df.columns if c.startswith("feature_")]
    X = df[cols_feature].to_numpy()
    grupos = df["rat_numero"].to_numpy()
    df["_label"] = df["categoria_treino"].map(lambda c: "Bobinagem" if c == "Bobinagem" else "Nao_bobinagem")
    y = df["_label"].to_numpy()
    return df, X, y, grupos


def agregar_probabilidade_por_rat(rat_numeros, probas, classes):
    df_p = pd.DataFrame(probas, columns=classes)
    df_p["rat_numero"] = rat_numeros
    return df_p.groupby("rat_numero")[classes].mean()


def main() -> None:
    df, X, y, grupos = carregar_dados()

    sgkf = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=42)

    prob_nao_bobinagem_por_rat = {}
    label_verdadeiro_por_rat = {}

    for idx_treino, idx_teste in sgkf.split(X, y, groups=grupos):
        clf = LogisticRegression(class_weight="balanced", max_iter=2000)
        clf.fit(X[idx_treino], y[idx_treino])

        probas_teste = clf.predict_proba(X[idx_teste])
        medias_rat = agregar_probabilidade_por_rat(grupos[idx_teste], probas_teste, clf.classes_)
        verdadeiro_rat = df.iloc[idx_teste].groupby("rat_numero")["_label"].first()

        for rat in medias_rat.index:
            prob_nao_bobinagem_por_rat[rat] = medias_rat.loc[rat, "Nao_bobinagem"]
            label_verdadeiro_por_rat[rat] = verdadeiro_rat[rat]

    rats_ordenados = sorted(prob_nao_bobinagem_por_rat.keys())
    y_true_bin = np.array([1 if label_verdadeiro_por_rat[r] == "Nao_bobinagem" else 0 for r in rats_ordenados])
    y_score = np.array([prob_nao_bobinagem_por_rat[r] for r in rats_ordenados])

    print(f"Total de RATs: {len(rats_ordenados)} ({y_true_bin.sum()} Nao_bobinagem, {len(y_true_bin) - y_true_bin.sum()} Bobinagem)")

    auc = roc_auc_score(y_true_bin, y_score)
    ap = average_precision_score(y_true_bin, y_score)
    print(f"\nROC-AUC: {auc:.3f}")
    print(f"Average Precision (PR-AUC): {ap:.3f}")

    print("\nPrecisão/recall de 'Nao_bobinagem' em diferentes limiares:")
    print(f"{'limiar':>8}  {'precisao':>9}  {'recall':>7}  {'qtd_prevista_nao_bobinagem':>28}")
    for limiar in (0.3, 0.4, 0.5, 0.6, 0.7):
        y_pred_bin = (y_score >= limiar).astype(int)
        precisao = precision_score(y_true_bin, y_pred_bin, zero_division=0)
        recall = recall_score(y_true_bin, y_pred_bin, zero_division=0)
        qtd_prevista = y_pred_bin.sum()
        print(f"{limiar:>8.1f}  {precisao:>9.3f}  {recall:>7.3f}  {qtd_prevista:>28d}")

    qtd_bobinagem = (y_true_bin == 0).sum()
    acuracia_trivial = qtd_bobinagem / len(y_true_bin)
    print(f"\nAcurácia do modelo trivial (sempre prevê 'Bobinagem'): {acuracia_trivial:.3f}  ({qtd_bobinagem}/{len(y_true_bin)})")


if __name__ == "__main__":
    main()
