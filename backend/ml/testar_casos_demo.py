"""Verificação ILUSTRATIVA (14 casos de demonstração, fora do treino), sem banco e sem HTTP.
Não imprime relato nem cliente. Rodar de backend/: python -m ml.testar_casos_demo
"""

import csv
import time
from pathlib import Path

from ml import inferencia

RAIZ = Path(__file__).resolve().parents[2]


def main() -> None:
    with open(RAIZ / "dados" / "casos_demo_excluir_do_treino.csv", encoding="utf-8", newline="") as f:
        demo = [r["rat"] for r in csv.DictReader(f)]
    with open(RAIZ / "dados" / "casos_demo_candidatos.csv", encoding="utf-8", newline="") as f:
        casos = {r["rat"]: r for r in csv.DictReader(f)}
    esperado_de = {"Bobinagem/Estator": "Bobinagem/Estator", "Rolamento": "Rolamento"}
    fmt = lambda s: "indisp." if not s else f"B/E {s['bobinagem_estator']:.2f} Rol {s['rolamento']:.2f}"  # noqa: E731
    tempos, acertos, total = [], 0, 0
    print("rat | categoria | esperado | texto | foto (n) | sugestão | bate | obs")
    for rat in demo:
        c = casos.get(rat)
        if c is None:
            print(f"{rat} | fora de casos_demo_candidatos.csv")
            continue
        fotos = [Path(p.strip()) if Path(p.strip()).is_absolute() else RAIZ / p.strip() for p in c["outras_fotos"].split("|") if p.strip()]
        t0 = time.perf_counter()
        texto = inferencia.analisar_texto(c["relato_bruto"])
        foto = inferencia.analisar_fotos(fotos)
        sug = inferencia.combinar_fontes(texto, foto)
        tempos.append(time.perf_counter() - t0)
        esperado = esperado_de.get(c["categoria"], "sem pré-seleção")
        obtido = sug["nome"] if sug else "sem pré-seleção"
        bate = esperado == obtido
        acertos += bate
        total += 1
        obs = "" if c["foto_etiqueta"] else "sem etiqueta identificada: a etiqueta pode estar entre as fotos"
        print(
            f"{rat} | {c['categoria']} | {esperado} | {fmt(texto['scores'])}"
            f"{'' if texto['disponivel'] else ' (' + texto['motivo'] + ')'} | {fmt(foto['scores'])} ({foto['n_fotos']}) | "
            f"{obtido}{f' ({sug['confianca']:.2f})' if sug else ''} | {'sim' if bate else 'não'} | {obs}"
        )
    print(f"bate: {acertos}/{total} (ilustrativo, não é medida de acerto)")
    print(f"primeira chamada (inclui carga dos modelos): {tempos[0]:.1f} s; demais: média {sum(tempos[1:]) / len(tempos[1:]):.2f} s (mín {min(tempos[1:]):.2f}, máx {max(tempos[1:]):.2f})")


if __name__ == "__main__":
    main()
