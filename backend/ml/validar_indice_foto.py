from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.metrics import confusion_matrix
from sklearn.neighbors import NearestNeighbors

MODELOS_DIR = Path(__file__).parent / "models"
FEATURES_PATH = Path(__file__).parent / "features_visao.parquet"
TABELA_PATH = MODELOS_DIR / "indice_similaridade_tabela.csv"


def carregar_matriz_na_ordem_da_tabela(tabela: pd.DataFrame) -> np.ndarray:
    df_features = pd.read_parquet(FEATURES_PATH)
    cols_feature = [c for c in df_features.columns if c.startswith("feature_")]
    vetor_por_caminho = {
        row["caminho_foto"]: row[cols_feature].to_numpy(dtype=np.float32)
        for _, row in df_features.iterrows()
    }

    faltando = [c for c in tabela["caminho_foto"] if c not in vetor_por_caminho]
    if faltando:
        import sys
        sys.path.insert(0, str(Path(__file__).parent))
        from extrair_features import carregar_extrator, extrair_vetor
        RAIZ = Path(__file__).resolve().parents[2]
        modelo = carregar_extrator()
        for caminho in faltando:
            vetor_por_caminho[caminho] = np.array(extrair_vetor(modelo, RAIZ / caminho), dtype=np.float32)

    return np.stack([vetor_por_caminho[c] for c in tabela["caminho_foto"]])


def main() -> None:
    tabela = pd.read_csv(TABELA_PATH, dtype={"rat_numero": str})
    X = carregar_matriz_na_ordem_da_tabela(tabela)
    n = X.shape[0]
    print(f"Fotos no índice: {n}")

    rat_por_linha = tabela["rat_numero"].to_numpy()
    categoria_por_linha = tabela["categoria_original"].to_numpy()

    indice_completo = NearestNeighbors(n_neighbors=n, metric="cosine")
    indice_completo.fit(X)
    _, indices_vizinhos = indice_completo.kneighbors(X, n_neighbors=n)

    predicao_categoria_por_foto = np.empty(n, dtype=object)
    for i in range(n):
        for j in indices_vizinhos[i]:
            if j != i and rat_por_linha[j] != rat_por_linha[i]:
                predicao_categoria_por_foto[i] = categoria_por_linha[j]
                break

    avaliar_foto = categoria_por_linha != "Não identificada"
    acerto_foto = (predicao_categoria_por_foto[avaliar_foto] == categoria_por_linha[avaliar_foto])
    taxa_acerto_foto = acerto_foto.mean()
    print(f"\nFotos avaliadas (categoria_final conhecida): {avaliar_foto.sum()}")
    print(f"Taxa de acerto top-1 POR FOTO: {taxa_acerto_foto:.3f}")

    df = pd.DataFrame({
        "rat_numero": rat_por_linha,
        "categoria_real": categoria_por_linha,
        "categoria_predita_foto": predicao_categoria_por_foto,
    })

    def moda(serie: pd.Series):
        contagem = serie.value_counts()
        return contagem.idxmax()

    por_rat = df.groupby("rat_numero").agg(
        categoria_real=("categoria_real", "first"),
        categoria_predita=("categoria_predita_foto", moda),
    )
    por_rat = por_rat[por_rat["categoria_real"] != "Não identificada"]

    y_true = por_rat["categoria_real"].to_numpy()
    y_pred = por_rat["categoria_predita"].to_numpy()

    taxa_acerto_rat = (y_true == y_pred).mean()
    print(f"\nRATs avaliados (categoria_final conhecida): {len(por_rat)}")
    print(f"Taxa de acerto top-1 POR RAT (agregado por moda das fotos): {taxa_acerto_rat:.3f}")

    classe_majoritaria = pd.Series(y_true).value_counts().idxmax()
    acuracia_baseline = (y_true == classe_majoritaria).mean()
    print(f"Acurácia do baseline (sempre prevê '{classe_majoritaria}', classe majoritária): {acuracia_baseline:.3f}")

    classes_presentes = sorted(set(y_true) | set(y_pred))
    print(f"\nMatriz de confusão por RAT (linhas=real, colunas=predito) -- classes: {classes_presentes}")
    print(confusion_matrix(y_true, y_pred, labels=classes_presentes))


if __name__ == "__main__":
    main()
