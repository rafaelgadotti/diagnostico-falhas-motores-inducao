"""
Etapa 4 (passo 4): indice de busca por similaridade (k-NN) sobre os vetores
de features do ResNet34, para mostrar ao analista RATs parecidos com uma
foto nova.

Diferente do classificador (passo 3), aqui NAO agrupamos em "Outras": usamos
a categoria_original (Bobinagem, Rolamento, Rotor, Estator, Carcaça, Outra,
Não identificada) para poder mostrar ao analista a categoria mais especifica
possivel. O escopo tambem e mais amplo que o do classificador: inclui os
RATs "Não identificada" (sem rótulo confiavel pra treinar, mas ainda uteis
como referencia de similaridade), e usa todo RAT com fora_de_escopo_bomba
== "não" (exclui RAT 23917/24729 -- fora do escopo motor -- e o RAT 24809,
que segue em revisao manual).

Reaproveita os vetores ja calculados em features_visao.parquet (passo 2)
para as fotos que ja estao la, e extrai features so para as fotos que
faltam (as dos RATs "Não identificada", que o passo 1/2 nao processou).

Salva:
- backend/ml/models/indice_similaridade.joblib -> o NearestNeighbors treinado
- backend/ml/models/indice_similaridade_tabela.csv -> tabela auxiliar
  (rat_numero, categoria_original, caminho_foto) na MESMA ordem das linhas
  usadas para treinar o indice, para traduzir um indice de vizinho de volta
  em RAT/foto/categoria.

Uso:
    backend/.venv/Scripts/python.exe backend/ml/indice_similaridade.py
"""

import csv
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.neighbors import NearestNeighbors

from extrair_features import carregar_extrator, extrair_vetor

RAIZ = Path(__file__).resolve().parents[2]
MANIFEST_CATEGORIAS = RAIZ / "dados" / "manifest_categorias.csv"
FOTOS_DIR = RAIZ / "dados" / "fotos_brutas"
FEATURES_PATH = Path(__file__).parent / "features_visao.parquet"

INDICE_SAIDA = Path(__file__).parent / "models" / "indice_similaridade.joblib"
TABELA_SAIDA = Path(__file__).parent / "models" / "indice_similaridade_tabela.csv"

N_VIZINHOS_BUSCA = 30  # margem para conseguir 5 RATs DISTINTOS depois de filtrar repeticoes


def listar_fotos_em_escopo() -> list[dict]:
    """Todas as fotos de RATs com fora_de_escopo_bomba == 'não', com a
    categoria_original (sem agrupar em 'Outras')."""
    with open(MANIFEST_CATEGORIAS, encoding="utf-8") as f:
        rats = list(csv.DictReader(f))

    linhas = []
    for rat in rats:
        if rat["fora_de_escopo_bomba"] != "não":
            continue
        pasta_rat = FOTOS_DIR / f"RAT_{rat['rat_numero']}"
        if not pasta_rat.is_dir():
            continue
        for foto in sorted(pasta_rat.glob("*")):
            if not foto.is_file():
                continue
            linhas.append({
                "rat_numero": rat["rat_numero"],
                "categoria_original": rat["categoria_final"],
                "caminho_foto": str(foto.relative_to(RAIZ)).replace("\\", "/"),
            })
    return linhas


def montar_matriz_features(linhas: list[dict]) -> np.ndarray:
    """Reaproveita vetores ja calculados em features_visao.parquet; extrai
    on-the-fly so os que faltam (fotos de RATs 'Não identificada')."""
    df_existente = pd.read_parquet(FEATURES_PATH) if FEATURES_PATH.exists() else pd.DataFrame(columns=["caminho_foto"])
    cols_feature = [c for c in df_existente.columns if c.startswith("feature_")]
    existente_por_caminho = {
        row["caminho_foto"]: row[cols_feature].to_numpy(dtype=np.float32)
        for _, row in df_existente.iterrows()
    }

    faltando = [l for l in linhas if l["caminho_foto"] not in existente_por_caminho]
    novos_vetores = {}
    if faltando:
        print(f"Extraindo features para {len(faltando)} fotos novas (fora do conjunto de treino do passo 2)...")
        modelo = carregar_extrator()
        for i, l in enumerate(faltando, start=1):
            vetor = extrair_vetor(modelo, RAIZ / l["caminho_foto"])
            novos_vetores[l["caminho_foto"]] = np.array(vetor, dtype=np.float32)
            if i % 20 == 0 or i == len(faltando):
                print(f"  extraidas {i}/{len(faltando)}")

    todos_vetores = {**existente_por_caminho, **novos_vetores}
    matriz = np.stack([todos_vetores[l["caminho_foto"]] for l in linhas])
    return matriz


def construir_indice() -> None:
    linhas = listar_fotos_em_escopo()
    print(f"Fotos em escopo para o indice de similaridade: {len(linhas)}")

    X = montar_matriz_features(linhas)

    indice = NearestNeighbors(n_neighbors=min(N_VIZINHOS_BUSCA, len(linhas)), metric="cosine")
    indice.fit(X)

    INDICE_SAIDA.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(indice, INDICE_SAIDA)

    with open(TABELA_SAIDA, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["rat_numero", "categoria_original", "caminho_foto"])
        writer.writeheader()
        writer.writerows(linhas)

    print(f"Indice salvo em: {INDICE_SAIDA}")
    print(f"Tabela auxiliar salva em: {TABELA_SAIDA}")


def buscar_rats_parecidos(caminho_foto_nova: str, top_n: int = 5) -> list[dict]:
    """Dado o caminho de uma foto nova, retorna os `top_n` RATs mais
    parecidos (um por RAT, sem repetir), ordenados por distancia da foto
    mais proxima de cada RAT."""
    indice: NearestNeighbors = joblib.load(INDICE_SAIDA)
    tabela = pd.read_csv(TABELA_SAIDA, dtype={"rat_numero": str})

    modelo = carregar_extrator()
    vetor = np.array(extrair_vetor(modelo, Path(caminho_foto_nova)), dtype=np.float32).reshape(1, -1)

    distancias, indices_vizinhos = indice.kneighbors(vetor, n_neighbors=min(N_VIZINHOS_BUSCA, len(tabela)))

    vistos = set()
    resultado = []
    for dist, idx in zip(distancias[0], indices_vizinhos[0]):
        linha = tabela.iloc[idx]
        rat = linha["rat_numero"]
        if rat in vistos:
            continue
        vistos.add(rat)
        resultado.append({
            "rat_numero": rat,
            "categoria_original": linha["categoria_original"],
            "caminho_foto": linha["caminho_foto"],
            "distancia": float(dist),
        })
        if len(resultado) >= top_n:
            break
    return resultado


if __name__ == "__main__":
    construir_indice()
