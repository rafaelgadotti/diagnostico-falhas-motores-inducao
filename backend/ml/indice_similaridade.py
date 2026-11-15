import csv
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from extrair_features import carregar_extrator, extrair_vetor
from sklearn.neighbors import NearestNeighbors

RAIZ = Path(__file__).resolve().parents[2]
MANIFEST_CATEGORIAS = RAIZ / "dados" / "manifest_categorias.csv"
FOTOS_DIR = RAIZ / "dados" / "fotos_brutas"
FEATURES_PATH = Path(__file__).parent / "features_visao.parquet"

INDICE_SAIDA = Path(__file__).parent / "models" / "indice_similaridade.joblib"
TABELA_SAIDA = Path(__file__).parent / "models" / "indice_similaridade_tabela.csv"

N_VIZINHOS_BUSCA = 30


def listar_fotos_em_escopo() -> list[dict]:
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
