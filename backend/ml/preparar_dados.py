"""
Etapa 4 (passo 1): monta a tabela de treino para o classificador de tipo de
falha a partir de dados/manifest_categorias.csv e dados/fotos_brutas/.

Regras:
- Usa apenas RATs com fora_de_escopo_bomba = "não" (exclui RATs marcados
  como fora do escopo motor ou ainda pendentes de revisao manual).
- Exclui RATs com categoria_final = "Não identificada" (sem categoria
  confiavel para treinar).
- Agrupa categoria_final em 3 classes de treino: Bobinagem, Rolamento e
  Outras (Rotor + Estator + Carcaça + Outra).

Saida: backend/ml/dados_treino.csv, uma linha por FOTO (rat_numero,
categoria_treino, categoria_original, caminho_foto).

Uso:
    backend/.venv/Scripts/python.exe backend/ml/preparar_dados.py
"""

import collections
import csv
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
MANIFEST_CATEGORIAS = RAIZ / "dados" / "manifest_categorias.csv"
FOTOS_DIR = RAIZ / "dados" / "fotos_brutas"
SAIDA = Path(__file__).parent / "dados_treino.csv"

MAPA_CATEGORIA_TREINO = {
    "Bobinagem": "Bobinagem",
    "Rolamento": "Rolamento",
    "Rotor": "Outras",
    "Estator": "Outras",
    "Carcaça": "Outras",
    "Outra": "Outras",
}


def montar_tabela() -> list[dict]:
    with open(MANIFEST_CATEGORIAS, encoding="utf-8") as f:
        rats = list(csv.DictReader(f))

    linhas = []
    for rat in rats:
        if rat["fora_de_escopo_bomba"] != "não":
            continue
        categoria_original = rat["categoria_final"]
        if categoria_original == "Não identificada":
            continue
        categoria_treino = MAPA_CATEGORIA_TREINO[categoria_original]

        pasta_rat = FOTOS_DIR / f"RAT_{rat['rat_numero']}"
        if not pasta_rat.is_dir():
            continue

        for foto in sorted(pasta_rat.glob("*")):
            if not foto.is_file():
                continue
            linhas.append({
                "rat_numero": rat["rat_numero"],
                "categoria_treino": categoria_treino,
                "categoria_original": categoria_original,
                "caminho_foto": str(foto.relative_to(RAIZ)).replace("\\", "/"),
            })

    return linhas


def main() -> None:
    linhas = montar_tabela()

    with open(SAIDA, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["rat_numero", "categoria_treino", "categoria_original", "caminho_foto"])
        writer.writeheader()
        writer.writerows(linhas)

    contagem_fotos = collections.Counter(l["categoria_treino"] for l in linhas)
    rats_por_categoria = collections.defaultdict(set)
    for l in linhas:
        rats_por_categoria[l["categoria_treino"]].add(l["rat_numero"])

    print("=== Contagem de FOTOS por categoria_treino ===")
    for cat in ("Bobinagem", "Rolamento", "Outras"):
        print(f"  {cat}: {contagem_fotos.get(cat, 0)} fotos ({len(rats_por_categoria.get(cat, []))} RATs)")
    print(f"  TOTAL: {len(linhas)} fotos ({len(set(l['rat_numero'] for l in linhas))} RATs)")
    print(f"\nTabela salva em: {SAIDA}")


if __name__ == "__main__":
    main()
