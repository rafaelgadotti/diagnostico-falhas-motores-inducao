"""
Etapa 4 -- experimentos para decidir o classificador "de verdade" do
sistema, depois que o classificador de 3 classes original (Bobinagem /
Rolamento / Outras, ver treinar_classificador.py) saiu com recall 0 em
Rolamento e Outras.

Experimento A: mesmas 3 classes, mas com oversampling das classes
minoritarias DENTRO de cada fold de treino do StratifiedGroupKFold (nunca
antes do split, pra nao vazar a mesma foto duplicada pro treino e pro
teste). Oversampling por duplicacao simples (sem adicionar imbalanced-learn
como dependencia nova).

Experimento B: classificador binario Bobinagem vs Nao_bobinagem (Rolamento
+ Outras agrupados), sem oversampling, so class_weight="balanced" (mesma
receita do classificador original, com 2 classes em vez de 3).

Ambos avaliados com StratifiedGroupKFold(5) por rat_numero, agregando
probabilidades por RAT (media das fotos) do mesmo jeito que
treinar_classificador.py. Salva:
- backend/ml/models/classificador_falha_experimento_a.joblib
- backend/ml/models/classificador_falha_experimento_b.joblib
(NAO sobrescreve classificador_falha.joblib, que continua sendo o "antes".)

Uso:
    backend/.venv/Scripts/python.exe backend/ml/experimentos_classificador.py
"""

from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report, confusion_matrix
from sklearn.model_selection import StratifiedGroupKFold

FEATURES_PATH = Path(__file__).parent / "features_visao.parquet"
MODELOS_DIR = Path(__file__).parent / "models"

RNG = np.random.default_rng(42)


def carregar_dados():
    df = pd.read_parquet(FEATURES_PATH)
    cols_feature = [c for c in df.columns if c.startswith("feature_")]
    X = df[cols_feature].to_numpy()
    grupos = df["rat_numero"].to_numpy()
    return df, X, cols_feature, grupos


def agregar_por_rat(rat_numeros, probas, classes):
    df_p = pd.DataFrame(probas, columns=classes)
    df_p["rat_numero"] = rat_numeros
    medias = df_p.groupby("rat_numero")[classes].mean()
    return medias.idxmax(axis=1)


def oversample_por_duplicacao(X_treino: np.ndarray, y_treino: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Duplica (com reposicao) as linhas das classes minoritarias ate
    igualar a contagem da classe majoritaria, usando SO os indices do
    fold de treino atual."""
    classes, contagens = np.unique(y_treino, return_counts=True)
    alvo = contagens.max()

    indices_final = []
    for classe, contagem in zip(classes, contagens):
        indices_classe = np.where(y_treino == classe)[0]
        indices_final.append(indices_classe)
        faltam = alvo - contagem
        if faltam > 0:
            extras = RNG.choice(indices_classe, size=faltam, replace=True)
            indices_final.append(extras)

    indices_final = np.concatenate(indices_final)
    RNG.shuffle(indices_final)
    return X_treino[indices_final], y_treino[indices_final]


def avaliar(df, X, y, grupos, classes_ordem, usar_oversampling: bool):
    sgkf = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=42)

    rats_verdadeiro = {}
    rats_predito = {}

    for fold, (idx_treino, idx_teste) in enumerate(sgkf.split(X, y, groups=grupos), start=1):
        X_treino, y_treino = X[idx_treino], y[idx_treino]

        if usar_oversampling:
            X_treino, y_treino = oversample_por_duplicacao(X_treino, y_treino)
            clf = LogisticRegression(max_iter=2000)  # classes ja balanceadas via oversampling
        else:
            clf = LogisticRegression(class_weight="balanced", max_iter=2000)

        clf.fit(X_treino, y_treino)

        probas_teste = clf.predict_proba(X[idx_teste])
        rats_teste = grupos[idx_teste]
        predicao_rat = agregar_por_rat(rats_teste, probas_teste, clf.classes_)
        verdadeiro_rat = df.iloc[idx_teste].groupby("rat_numero")["_label"].first()

        for rat in predicao_rat.index:
            rats_predito[rat] = predicao_rat[rat]
            rats_verdadeiro[rat] = verdadeiro_rat[rat]

        print(f"  fold {fold}: treino={len(X_treino)} fotos (pos-oversampling)" if usar_oversampling
              else f"  fold {fold}: treino={len(idx_treino)} fotos", f"| teste={len(idx_teste)} fotos, {len(predicao_rat)} RATs")

    rats_ordenados = sorted(rats_verdadeiro.keys())
    y_true = [rats_verdadeiro[r] for r in rats_ordenados]
    y_pred = [rats_predito[r] for r in rats_ordenados]

    print(f"\n  Total de RATs avaliados: {len(rats_ordenados)}")
    print("\n  classification_report:")
    print(classification_report(y_true, y_pred, labels=classes_ordem, digits=3))
    print("  matriz de confusão (linhas=real, colunas=predito):")
    print(f"  classes: {classes_ordem}")
    print(" ", confusion_matrix(y_true, y_pred, labels=classes_ordem))


def treinar_modelo_final(X, y, usar_oversampling: bool) -> LogisticRegression:
    if usar_oversampling:
        X_final, y_final = oversample_por_duplicacao(X, y)
        clf = LogisticRegression(max_iter=2000)
    else:
        X_final, y_final = X, y
        clf = LogisticRegression(class_weight="balanced", max_iter=2000)
    clf.fit(X_final, y_final)
    return clf


def main() -> None:
    df, X, _, grupos = carregar_dados()

    print("=" * 70)
    print("EXPERIMENTO A -- 3 classes (Bobinagem/Rolamento/Outras) + oversampling no treino de cada fold")
    print("=" * 70)
    df["_label"] = df["categoria_treino"]
    y_a = df["_label"].to_numpy()
    classes_a = ["Bobinagem", "Outras", "Rolamento"]
    avaliar(df, X, y_a, grupos, classes_a, usar_oversampling=True)

    clf_a = treinar_modelo_final(X, y_a, usar_oversampling=True)
    MODELOS_DIR.mkdir(parents=True, exist_ok=True)
    caminho_a = MODELOS_DIR / "classificador_falha_experimento_a.joblib"
    joblib.dump(clf_a, caminho_a)
    print(f"\n  Modelo salvo em: {caminho_a}")

    print()
    print("=" * 70)
    print("EXPERIMENTO B -- 2 classes (Bobinagem vs Nao_bobinagem), sem oversampling, class_weight=balanced")
    print("=" * 70)
    df["_label"] = df["categoria_treino"].map(lambda c: "Bobinagem" if c == "Bobinagem" else "Nao_bobinagem")
    y_b = df["_label"].to_numpy()
    classes_b = ["Bobinagem", "Nao_bobinagem"]
    avaliar(df, X, y_b, grupos, classes_b, usar_oversampling=False)

    clf_b = treinar_modelo_final(X, y_b, usar_oversampling=False)
    caminho_b = MODELOS_DIR / "classificador_falha_experimento_b.joblib"
    joblib.dump(clf_b, caminho_b)
    print(f"\n  Modelo salvo em: {caminho_b}")


if __name__ == "__main__":
    main()
