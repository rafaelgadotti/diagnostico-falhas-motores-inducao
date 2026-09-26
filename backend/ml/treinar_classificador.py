"""
Etapa 4 (passo 3): classificador de tipo de falha (Bobinagem / Rolamento /
Outras) a partir dos vetores de features extraidos pelo ResNet34.

Avaliacao: StratifiedGroupKFold(5), agrupando por rat_numero -- fotos do
mesmo RAT nunca ficam ao mesmo tempo em treino e teste. Em cada fold:
treina foto a foto, preve foto a foto no teste, agrega por RAT (media das
probabilidades das fotos daquele RAT) e usa a classe de maior probabilidade
media como predicao do RAT. O classification_report/matriz de confusao
finais sao por RAT (nao por foto), juntando as predicoes de todos os folds.

Salva o classificador final (treinado em 100% dos dados) em
backend/ml/models/classificador_falha.joblib.

Uso:
    backend/.venv/Scripts/python.exe backend/ml/treinar_classificador.py
"""

from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report, confusion_matrix
from sklearn.model_selection import StratifiedGroupKFold

RAIZ = Path(__file__).resolve().parents[2]
FEATURES_PATH = Path(__file__).parent / "features_visao.parquet"
MODELO_SAIDA = Path(__file__).parent / "models" / "classificador_falha.joblib"

CLASSES = ["Bobinagem", "Outras", "Rolamento"]  # ordem alfabetica, mesma que LogisticRegression.classes_ usa


def carregar_dados():
    df = pd.read_parquet(FEATURES_PATH)
    cols_feature = [c for c in df.columns if c.startswith("feature_")]
    X = df[cols_feature].to_numpy()
    y = df["categoria_treino"].to_numpy()
    grupos = df["rat_numero"].to_numpy()
    return df, X, y, grupos


def agregar_por_rat(rat_numeros, probas, classes):
    """Media das probabilidades das fotos de cada RAT -> classe mais provavel."""
    df_p = pd.DataFrame(probas, columns=classes)
    df_p["rat_numero"] = rat_numeros
    medias = df_p.groupby("rat_numero")[classes].mean()
    predicao = medias.idxmax(axis=1)
    return predicao  # Series indexada por rat_numero


def main() -> None:
    df, X, y, grupos = carregar_dados()

    sgkf = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=42)

    rats_verdadeiro = {}
    rats_predito = {}

    for fold, (idx_treino, idx_teste) in enumerate(sgkf.split(X, y, groups=grupos), start=1):
        clf = LogisticRegression(class_weight="balanced", max_iter=2000)
        clf.fit(X[idx_treino], y[idx_treino])

        probas_teste = clf.predict_proba(X[idx_teste])
        rats_teste = grupos[idx_teste]

        predicao_rat = agregar_por_rat(rats_teste, probas_teste, clf.classes_)

        # categoria verdadeira por RAT (e a mesma em todas as fotos do RAT)
        verdadeiro_rat = df.iloc[idx_teste].groupby("rat_numero")["categoria_treino"].first()

        for rat in predicao_rat.index:
            rats_predito[rat] = predicao_rat[rat]
            rats_verdadeiro[rat] = verdadeiro_rat[rat]

        print(f"Fold {fold}: {len(idx_treino)} fotos treino, {len(idx_teste)} fotos teste, {len(predicao_rat)} RATs avaliados")

    rats_ordenados = sorted(rats_verdadeiro.keys())
    y_true = [rats_verdadeiro[r] for r in rats_ordenados]
    y_pred = [rats_predito[r] for r in rats_ordenados]

    print(f"\nTotal de RATs avaliados (soma dos folds): {len(rats_ordenados)}")
    print("\n=== classification_report (por RAT, agregando todos os folds) ===")
    print(classification_report(y_true, y_pred, labels=CLASSES, digits=3))

    print("=== matriz de confusão (linhas = real, colunas = predito) ===")
    matriz = confusion_matrix(y_true, y_pred, labels=CLASSES)
    print("Classes:", CLASSES)
    print(matriz)

    # classificador final, treinado em 100% dos dados
    clf_final = LogisticRegression(class_weight="balanced", max_iter=2000)
    clf_final.fit(X, y)

    MODELO_SAIDA.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(clf_final, MODELO_SAIDA)
    print(f"\nClassificador final salvo em: {MODELO_SAIDA}")


if __name__ == "__main__":
    main()
