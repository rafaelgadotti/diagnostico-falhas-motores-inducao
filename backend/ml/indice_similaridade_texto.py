"""
Etapa 5 (partes 2-4): TF-IDF sobre o relato_bruto (queixa inicial) e busca
por RATs parecidos por texto, com validacao honesta (top-1 vs. baseline
majoritario), no mesmo espirito da validacao feita para a busca por foto.

Entrada: backend/ml/dados_texto.csv (118 RATs com relato_bruto, gerado por
preparar_texto.py).

Salva em backend/ml/models/ (mesmo padrao dos artefatos anteriores, ja
protegidos pelo .gitignore):
- tfidf_vectorizer.joblib       -> o TfidfVectorizer treinado
- tfidf_vetores_texto.joblib    -> a matriz esparsa (118 x vocabulario)
- indice_similaridade_texto.joblib       -> NearestNeighbors (cosine) sobre os 118 vetores
- indice_similaridade_texto_tabela.csv   -> tabela auxiliar (rat_numero,
  categoria_final, garantia_procedente), mesma ordem de linhas dos vetores

Uso:
    backend/.venv/Scripts/python.exe backend/ml/indice_similaridade_texto.py
"""

from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics import confusion_matrix
from sklearn.neighbors import NearestNeighbors

from preparar_texto import preprocessar

RAIZ = Path(__file__).resolve().parents[2]
DADOS_TEXTO = Path(__file__).parent / "dados_texto.csv"
MODELOS_DIR = Path(__file__).parent / "models"

VECTORIZER_PATH = MODELOS_DIR / "tfidf_vectorizer.joblib"
VETORES_PATH = MODELOS_DIR / "tfidf_vetores_texto.joblib"
INDICE_PATH = MODELOS_DIR / "indice_similaridade_texto.joblib"
TABELA_PATH = MODELOS_DIR / "indice_similaridade_texto_tabela.csv"


def carregar_dados() -> pd.DataFrame:
    return pd.read_csv(DADOS_TEXTO, dtype={"rat_numero": str})


def treinar_e_salvar(df: pd.DataFrame):
    vectorizer = TfidfVectorizer(ngram_range=(1, 1))  # so unigramas, texto ja vem pre-processado (sem acento/stopword)
    vetores = vectorizer.fit_transform(df["relato_preprocessado"])

    MODELOS_DIR.mkdir(parents=True, exist_ok=True)
    joblib.dump(vectorizer, VECTORIZER_PATH)
    joblib.dump(vetores, VETORES_PATH)

    indice = NearestNeighbors(n_neighbors=min(10, len(df)), metric="cosine")
    indice.fit(vetores)
    joblib.dump(indice, INDICE_PATH)

    df[["rat_numero", "categoria_final", "garantia_procedente"]].to_csv(TABELA_PATH, index=False)

    print(f"Vocabulário TF-IDF: {len(vectorizer.vocabulary_)} termos")
    print(f"Vetorizador salvo em: {VECTORIZER_PATH}")
    print(f"Vetores (118 RATs) salvos em: {VETORES_PATH}")
    print(f"Índice de similaridade salvo em: {INDICE_PATH}")
    print(f"Tabela auxiliar salva em: {TABELA_PATH}")

    return vectorizer, vetores, indice


def buscar_rats_parecidos_por_texto(texto_novo: str, k: int = 5) -> list[dict]:
    """Dado um texto novo (queixa de cliente), retorna os `k` RATs mais
    parecidos por relato_bruto: rat_numero, categoria_final, garantia_procedente."""
    vectorizer: TfidfVectorizer = joblib.load(VECTORIZER_PATH)
    indice: NearestNeighbors = joblib.load(INDICE_PATH)
    tabela = pd.read_csv(TABELA_PATH, dtype={"rat_numero": str})

    texto_preprocessado = preprocessar(texto_novo)
    vetor_novo = vectorizer.transform([texto_preprocessado])

    distancias, indices_vizinhos = indice.kneighbors(vetor_novo, n_neighbors=min(k, len(tabela)))

    resultado = []
    for dist, idx in zip(distancias[0], indices_vizinhos[0]):
        linha = tabela.iloc[idx]
        resultado.append({
            "rat_numero": linha["rat_numero"],
            "categoria_final": linha["categoria_final"],
            "garantia_procedente": linha["garantia_procedente"],
            "distancia": float(dist),
        })
    return resultado


def validar_leave_one_out(df: pd.DataFrame, vetores) -> None:
    """Para cada RAT com categoria_final conhecida (exclui 'Não identificada'
    da AVALIAÇÃO, mas os mantém no espaço de busca como possiveis vizinhos),
    acha o vizinho mais proximo por texto entre os OUTROS 117 RATs e compara
    a categoria."""
    vetores = vetores.tocsr()
    n = vetores.shape[0]

    indice_completo = NearestNeighbors(n_neighbors=n, metric="cosine")
    indice_completo.fit(vetores)
    distancias, indices_vizinhos = indice_completo.kneighbors(vetores, n_neighbors=n)

    categorias = df["categoria_final"].to_numpy()

    y_true = []
    y_pred = []
    for i in range(n):
        if categorias[i] == "Não identificada":
            continue  # nao entra na avaliacao (mas continua no espaco de busca acima)

        # primeiro vizinho que nao seja o proprio RAT
        for dist, j in zip(distancias[i], indices_vizinhos[i]):
            if j != i:
                vizinho_mais_proximo = j
                break

        y_true.append(categorias[i])
        y_pred.append(categorias[vizinho_mais_proximo])

    y_true = np.array(y_true)
    y_pred = np.array(y_pred)

    acerto_top1 = (y_true == y_pred).mean()

    classe_majoritaria = pd.Series(y_true).value_counts().idxmax()
    acuracia_baseline = (y_true == classe_majoritaria).mean()

    print(f"\n=== Validação leave-one-out (busca por texto) ===")
    print(f"RATs avaliados (categoria_final conhecida, exclui 'Não identificada'): {len(y_true)}")
    print(f"Taxa de acerto top-1 (vizinho mais próximo por texto): {acerto_top1:.3f}")
    print(f"Acurácia do baseline (sempre prevê '{classe_majoritaria}', classe majoritária): {acuracia_baseline:.3f}")

    classes_presentes = sorted(set(y_true) | set(y_pred))
    print(f"\nMatriz de confusão (linhas=real, colunas=predito) -- classes: {classes_presentes}")
    print(confusion_matrix(y_true, y_pred, labels=classes_presentes))


def main() -> None:
    df = carregar_dados()
    print(f"RATs carregados: {len(df)}")

    vectorizer, vetores, indice = treinar_e_salvar(df)
    validar_leave_one_out(df, vetores)


if __name__ == "__main__":
    main()
