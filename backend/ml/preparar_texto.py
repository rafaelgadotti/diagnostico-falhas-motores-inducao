"""
Etapa 5 (parte 1): extrai e pre-processa o relato_bruto (a queixa inicial,
campo "Defeito reclamado") dos RATs em escopo para o TF-IDF/busca por texto.

So usa os RATs com fora_de_escopo_bomba == "não" E que tem o campo
"Defeito reclamado" preenchido (118 RATs). Os 79 RATs sem esse campo foram
descartados nesta etapa (decisao tomada e confirmada na parte 1 da Etapa 5):
o texto deles e o laudo tecnico do analista, nao a queixa do cliente, e
misturar os dois geraria comparacao invalida.

Pre-processamento: minusculas, remove acentos, remove stopwords em
portugues (lista manual, sem adicionar nltk como dependencia nova).

Saida: backend/ml/dados_texto.csv, uma linha por RAT (rat_numero,
categoria_final, garantia_procedente, relato_bruto, relato_preprocessado).

Uso:
    backend/.venv/Scripts/python.exe backend/ml/preparar_texto.py
"""

import csv
import re
import unicodedata
from pathlib import Path

import fitz  # pymupdf

RAIZ = Path(__file__).resolve().parents[2]
RATS_DIR = RAIZ / "dados" / "rats_brutos"
MANIFEST_CATEGORIAS = RAIZ / "dados" / "manifest_categorias.csv"
SAIDA = Path(__file__).parent / "dados_texto.csv"

DEFEITO_MARCADORES = ["Defeito reclamado:"]
ANALISE_MARCADORES = ["Analise do Produto:", "Análise do Produto:"]

# lista manual de stopwords em portugues (artigos, preposicoes, conjuncoes,
# pronomes e verbos auxiliares comuns) -- suficiente para relatos curtos
# de defeito, sem precisar de nltk/download de corpus
STOPWORDS_PT = {
    "a", "ao", "aos", "aquela", "aquelas", "aquele", "aqueles", "aquilo", "as",
    "até", "com", "como", "da", "das", "de", "dela", "delas", "dele", "deles",
    "depois", "do", "dos", "e", "ela", "elas", "ele", "eles", "em", "entre",
    "era", "eram", "essa", "essas", "esse", "esses", "esta", "estas", "este",
    "estes", "estou", "eu", "foi", "foram", "fosse", "isso", "isto", "já",
    "lhe", "lhes", "mais", "mas", "me", "mesmo", "meu", "meus", "minha",
    "minhas", "muito", "na", "não", "nas", "nem", "no", "nos", "nós", "nossa",
    "nossas", "nosso", "nossos", "num", "numa", "o", "os", "ou", "para",
    "pela", "pelas", "pelo", "pelos", "por", "qual", "quando", "que", "quem",
    "se", "sem", "ser", "seu", "seus", "só", "sua", "suas", "também", "te",
    "tem", "tém", "teu", "teus", "teve", "tinha", "tive", "tu", "tua", "tuas",
    "um", "uma", "umas", "uns", "você", "vocês", "à", "às", "é",
}


def strip_accents(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


def normalizar_layout(texto: str) -> str:
    sem_hifen = re.sub(r"-\s*\n\s*", "", texto)
    return re.sub(r"\s+", " ", sem_hifen)


def primeiro_indice(texto, marcadores):
    idxs = [texto.find(m) for m in marcadores if texto.find(m) != -1]
    return min(idxs) if idxs else None


def extrair_defeito_reclamado(texto: str) -> str | None:
    idx_def = primeiro_indice(texto, DEFEITO_MARCADORES)
    if idx_def is None:
        return None
    marcador = next(m for m in DEFEITO_MARCADORES if texto.find(m) == idx_def)
    inicio = idx_def + len(marcador)
    fim = primeiro_indice(texto[inicio:], ANALISE_MARCADORES)
    relato = texto[inicio:inicio + fim].strip() if fim is not None else texto[inicio:inicio + 500].strip()
    return relato


def preprocessar(texto: str) -> str:
    sem_acento = strip_accents(texto.lower())
    palavras = re.findall(r"[a-z]+", sem_acento)
    palavras = [p for p in palavras if p not in STOPWORDS_PT and len(p) > 1]
    return " ".join(palavras)


def main() -> None:
    with open(MANIFEST_CATEGORIAS, encoding="utf-8") as f:
        rats = [r for r in csv.DictReader(f) if r["fora_de_escopo_bomba"] == "não"]

    linhas = []
    for rat in rats:
        fp = RATS_DIR / rat["arquivo"]
        doc = fitz.open(fp)
        texto = normalizar_layout("".join(page.get_text() for page in doc))
        doc.close()

        relato_bruto = extrair_defeito_reclamado(texto)
        if relato_bruto is None:
            continue  # sem "Defeito reclamado:" -> fora desta etapa (decisao da parte 1)

        linhas.append({
            "rat_numero": rat["rat_numero"],
            "categoria_final": rat["categoria_final"],
            "garantia_procedente": rat["garantia_procedente"],
            "relato_bruto": relato_bruto,
            "relato_preprocessado": preprocessar(relato_bruto),
        })

    with open(SAIDA, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["rat_numero", "categoria_final", "garantia_procedente", "relato_bruto", "relato_preprocessado"])
        writer.writeheader()
        writer.writerows(linhas)

    print(f"RATs com relato_bruto preenchido: {len(linhas)}")
    vazios = sum(1 for l in linhas if not l["relato_preprocessado"].strip())
    if vazios:
        print(f"  atenção: {vazios} ficaram com relato_preprocessado vazio (relato só com stopwords/numeros)")
    print(f"Tabela salva em: {SAIDA}")


if __name__ == "__main__":
    main()
