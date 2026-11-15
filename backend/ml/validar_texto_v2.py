"""
Validacao do texto sem circularidade: o modelo le SOMENTE o relato_bruto (a
queixa inicial) e o rotulo e calculado SOMENTE a partir da constatacao do
analista, com as regras de categorizar_rats.py. Nao salva modelo nenhum.

Rotulos (binarios, multi-rotulo): tem_bobinagem_estator e tem_rolamento.

Universo (--universo):
- "concordante" (padrao): RATs de dados/dataset_v2.csv com relato_bruto cujo
  rotulo pela constatacao e igual ao rotulo do dataset. Como o rotulo do
  dataset, nessas RATs, ja vem das regras aplicadas ao relato, aqui as regras
  acertam por construcao e o recorte (c) fica vazio.
- "constatacao": todas as RATs dos dois lotes com relato_bruto cujo rotulo
  pela constatacao esteja em {Bobinagem/Estator, Rolamento}, sem olhar o que
  as regras dizem do relato. E o universo em que da para medir se um modelo
  agrega algo alem das regras.

Modelos comparados, por rotulo:
  (1) baseline da maioria (classe mais comum na dobra de treino);
  (2) regras de categorizar_rats.py aplicadas so ao relato;
  (3) TF-IDF + LogisticRegression(class_weight="balanced");
  (4) busca por similaridade: TF-IDF + vizinhos por cosseno, como na Etapa 5
      (indice_similaridade_texto.py). A previsao e o rotulo do vizinho mais
      proximo; a nota para o ROC-AUC e a fracao de positivos entre os
      K_VIZINHOS mais proximos.

Validacao: StratifiedGroupKFold(5) agrupado por RAT, semente fixa. Metricas:
precisao, recall e F1 da classe positiva e ROC-AUC para (3) e (4), como
media ± desvio entre as dobras e como agregado das previsoes fora da dobra.

Recortes: (a) universo completo; (b) so constatacao_especifica = 1;
(c) so RATs em que as regras nao detectam nenhuma categoria no relato.

Uso:
    backend/.venv/Scripts/python.exe backend/ml/validar_texto_v2.py
    backend/.venv/Scripts/python.exe backend/ml/validar_texto_v2.py --universo constatacao
"""

import argparse
import random
import sys
import warnings
from pathlib import Path

import fitz  # pymupdf
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import precision_recall_fscore_support, roc_auc_score
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.neighbors import NearestNeighbors

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ))  # categorizar_rats.py e triagem_*.py ficam na raiz do projeto

from categorizar_rats import (  # noqa: E402
    CATEGORIAS_LOTE1_PATH,
    PDFS_LOTE1_DIR,
    PDFS_LOTE2_DIR,
    carregar_regras,
    categorizar,
    clausula_evidencias,
    ler_csv,
    rats_novas_aceitas,
)
from montar_dataset_v2 import (  # noqa: E402
    BOBINAGEM_ESTATOR,
    CATEGORIAS_DO_DATASET,
    MARCACOES_MANUAIS_QUE_EXCLUEM,
    ROLAMENTO,
    extrair_constatacao,
    uma_linha,
)
from montar_dataset_v2 import (
    SAIDA as DATASET_PATH,
)
from preparar_texto import extrair_defeito_reclamado, normalizar_layout, preprocessar  # noqa: E402
from triagem_pdfs import carregar_lexico, extrair_texto  # noqa: E402

ROTULOS = (("tem_bobinagem_estator", BOBINAGEM_ESTATOR), ("tem_rolamento", ROLAMENTO))
MODELOS = ("(1) maioria", "(2) regras no relato", "(3) TF-IDF + LogReg", "(4) kNN cosseno")
MODELOS_COM_NOTA = ("(3) TF-IDF + LogReg", "(4) kNN cosseno")

N_DOBRAS = 5
SEMENTE = 42
K_VIZINHOS = 5  # vizinhos usados na nota do kNN (a previsao usa so o mais proximo)
N_EXEMPLOS = 8


def rotulos_por_regras(texto: str, regras: dict, lexico_motores: dict) -> tuple[set[str], bool]:
    """Categorias detectadas pelas regras e se o texto ficou dentro do escopo."""
    resultado = categorizar(texto, regras, lexico_motores)
    detectadas = set(filter(None, resultado["categorias_detectadas"].split("|")))
    return detectadas, resultado["fora_de_escopo_bomba"] == "não"


def montar_registro(rat: str, relato: str, constatacao: str, especifica: int, regras: dict, lexico: dict) -> dict:
    pela_constatacao, em_escopo = rotulos_por_regras(constatacao, regras, lexico)
    pelo_relato, _ = rotulos_por_regras(relato, regras, lexico)
    return {
        "rat": rat,
        "relato_bruto": relato,
        "constatacao_especifica": especifica,
        "y": [int(categoria in pela_constatacao) for _, categoria in ROTULOS],
        "regras": [int(categoria in pelo_relato) for _, categoria in ROTULOS],
        "regras_detectam": bool(pelo_relato),
        "rotulo_valido": em_escopo and bool(pela_constatacao) and pela_constatacao <= CATEGORIAS_DO_DATASET,
    }


def universo_concordante(regras: dict, lexico: dict) -> list[dict]:
    com_relato = [l for l in ler_csv(DATASET_PATH) if l["relato_bruto"].strip()]
    registros = []
    for l in com_relato:
        r = montar_registro(
            l["rat"], l["relato_bruto"], l["texto_constatacao"], int(l["constatacao_especifica"]), regras, lexico
        )
        if r["y"] == [int(l[coluna]) for coluna, _ in ROTULOS]:
            registros.append(r)
    print(f"RATs do dataset com relato_bruto: {len(com_relato)}")
    print(f"  rótulo da constatação igual ao do dataset: {len(registros)}")
    print(f"  saíram por divergência: {len(com_relato) - len(registros)}")
    return registros


def universo_constatacao(regras: dict, lexico: dict) -> list[dict]:
    lote1 = ler_csv(CATEGORIAS_LOTE1_PATH)
    candidatos = [
        (str(int(l["rat_numero"])), PDFS_LOTE1_DIR / l["arquivo"])
        for l in lote1
        if not any(l[coluna] == "sim" for coluna in MARCACOES_MANUAIS_QUE_EXCLUEM)
    ]
    candidatos += [(l["rat_numero"], PDFS_LOTE2_DIR / l["arquivo"]) for l in rats_novas_aceitas()]

    com_relato = 0
    registros = []
    for rat, caminho_pdf in candidatos:
        with fitz.open(caminho_pdf) as doc:
            texto = extrair_texto(doc)
        relato = uma_linha(extrair_defeito_reclamado(normalizar_layout(texto)) or "")
        if not relato:
            continue
        com_relato += 1
        constatacao = extrair_constatacao(texto, lexico)
        especifica = int(any(m in constatacao for m in lexico["secoes"]["evidencias"]))
        r = montar_registro(rat, relato, uma_linha(clausula_evidencias(constatacao, lexico)), especifica, regras, lexico)
        if r["rotulo_valido"]:
            registros.append(r)
    print(f"RATs candidatas (dois lotes, sem marcação manual): {len(candidatos)}")
    print(f"  com relato_bruto: {com_relato}")
    print(f"  com rótulo da constatação em {{Bobinagem/Estator, Rolamento}}: {len(registros)}")
    return registros


def prever_fora_da_dobra(registros: list[dict]) -> tuple[dict, dict, np.ndarray]:
    """Devolve previsoes[modelo][i, rotulo], notas[modelo][i, rotulo] e a dobra de cada RAT."""
    textos = np.array([preprocessar(r["relato_bruto"]) for r in registros])
    y = np.array([r["y"] for r in registros])
    grupos = np.array([r["rat"] for r in registros])
    estrato = y[:, 0] * 2 + y[:, 1]

    n = len(registros)
    previsoes = {m: np.zeros((n, len(ROTULOS)), dtype=int) for m in MODELOS}
    notas = {m: np.zeros((n, len(ROTULOS))) for m in MODELOS_COM_NOTA}
    previsoes["(2) regras no relato"] = np.array([r["regras"] for r in registros])
    dobra = np.zeros(n, dtype=int)

    divisor = StratifiedGroupKFold(n_splits=N_DOBRAS, shuffle=True, random_state=SEMENTE)
    for numero, (treino, teste) in enumerate(divisor.split(textos, estrato, grupos)):
        dobra[teste] = numero
        vetorizador = TfidfVectorizer(ngram_range=(1, 1))  # mesma configuracao da Etapa 5
        x_treino = vetorizador.fit_transform(textos[treino])
        x_teste = vetorizador.transform(textos[teste])

        vizinhos = NearestNeighbors(n_neighbors=min(K_VIZINHOS, len(treino)), metric="cosine").fit(x_treino)
        _, indices = vizinhos.kneighbors(x_teste)

        for j in range(len(ROTULOS)):
            y_treino = y[treino, j]
            previsoes["(1) maioria"][teste, j] = int(y_treino.mean() >= 0.5)

            modelo = LogisticRegression(class_weight="balanced", max_iter=1000, random_state=SEMENTE)
            modelo.fit(x_treino, y_treino)
            notas["(3) TF-IDF + LogReg"][teste, j] = modelo.predict_proba(x_teste)[:, 1]
            previsoes["(3) TF-IDF + LogReg"][teste, j] = modelo.predict(x_teste)

            rotulos_vizinhos = y_treino[indices]
            notas["(4) kNN cosseno"][teste, j] = rotulos_vizinhos.mean(axis=1)
            previsoes["(4) kNN cosseno"][teste, j] = rotulos_vizinhos[:, 0]
    return previsoes, notas, dobra


def metricas(y_real: np.ndarray, y_previsto: np.ndarray, nota: np.ndarray | None) -> list[float]:
    """[precisao, recall, F1, ROC-AUC]; nan quando nao da para calcular."""
    if len(y_real) == 0:
        return [np.nan] * 4
    p, r, f1, _ = precision_recall_fscore_support(y_real, y_previsto, average="binary", zero_division=0)
    auc = np.nan
    if nota is not None and len(set(y_real)) == 2:
        auc = roc_auc_score(y_real, nota)
    return [p, r, f1, auc]


def imprimir_recorte(titulo: str, mascara: np.ndarray, y: np.ndarray, previsoes: dict, notas: dict, dobra: np.ndarray) -> None:
    print(f"\n=== {titulo}: {int(mascara.sum())} RATs ===")
    if not mascara.any():
        print("  (recorte vazio)")
        return
    for j, (coluna, _) in enumerate(ROTULOS):
        positivos = int(y[mascara, j].sum())
        print(f"\n  {coluna}: {positivos} positivos, {int(mascara.sum()) - positivos} negativos")
        print("  | Modelo | Precisão | Recall | F1 | ROC-AUC |")
        print("  |---|---|---|---|---|")
        for modelo in MODELOS:
            nota = notas[modelo][:, j] if modelo in notas else None
            agregado = metricas(y[mascara, j], previsoes[modelo][mascara, j], None if nota is None else nota[mascara])
            por_dobra = []
            for numero in range(N_DOBRAS):
                m = mascara & (dobra == numero)
                por_dobra.append(metricas(y[m, j], previsoes[modelo][m, j], None if nota is None else nota[m]))
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", RuntimeWarning)  # dobra sem as duas classes -> nan
                media, desvio = np.nanmean(por_dobra, axis=0), np.nanstd(por_dobra, axis=0)
            celulas = [
                "–" if np.isnan(agregado[k]) else f"{media[k]:.3f} ± {desvio[k]:.3f} (agr. {agregado[k]:.3f})"
                for k in range(4)
            ]
            print(f"  | {modelo} | " + " | ".join(celulas) + " |")


def imprimir_exemplos(registros: list[dict], mascara: np.ndarray, y: np.ndarray, previsoes: dict) -> None:
    tfidf, regras = previsoes["(3) TF-IDF + LogReg"], previsoes["(2) regras no relato"]
    candidatos = [
        i for i in np.flatnonzero(mascara)
        if (tfidf[i] == y[i]).all() and not (regras[i] == y[i]).all()
    ]
    print(f"\nExemplos do recorte (c) em que o TF-IDF acertou e as regras não ({len(candidatos)} RATs):")
    for i in random.Random(SEMENTE).sample(candidatos, min(N_EXEMPLOS, len(candidatos))):
        rotulo = " + ".join(categoria for (_, categoria), valor in zip(ROTULOS, y[i]) if valor)
        print(f"  RAT {registros[i]['rat']} [{rotulo}]: {registros[i]['relato_bruto'][:150]}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--universo", choices=("concordante", "constatacao"), default="concordante")
    args = parser.parse_args()

    regras, lexico = carregar_regras(), carregar_lexico()
    fitz.TOOLS.mupdf_display_errors(False)

    print(f"Universo: {args.universo}")
    registros = universo_concordante(regras, lexico) if args.universo == "concordante" else universo_constatacao(regras, lexico)

    y = np.array([r["y"] for r in registros])
    previsoes, notas, dobra = prever_fora_da_dobra(registros)

    todos = np.ones(len(registros), dtype=bool)
    especifica = np.array([r["constatacao_especifica"] == 1 for r in registros])
    sem_deteccao = np.array([not r["regras_detectam"] for r in registros])

    imprimir_recorte("(a) universo completo", todos, y, previsoes, notas, dobra)
    imprimir_recorte("(b) constatacao_especifica = 1", especifica, y, previsoes, notas, dobra)
    imprimir_recorte("(c) regras não detectam nada no relato", sem_deteccao, y, previsoes, notas, dobra)
    imprimir_exemplos(registros, sem_deteccao, y, previsoes)


if __name__ == "__main__":
    main()
