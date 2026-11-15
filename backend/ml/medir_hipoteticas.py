"""
Mede quanto dos rotulos de dados/dataset_v2.csv se apoia em frase hipotetica
("podendo degradar o isolamento do bobinado", "em alguns casos danificando
os rolamentos"). So leitura: nao grava dataset nenhum.

Para cada RAT, refaz a categorizacao (regras de categorizar_rats.py) sobre o
mesmo texto que deu origem ao rotulo -- o relato_bruto ou, na falta dele, o
texto_constatacao -- depois de descartar as frases que contem um marcador de
lexico_hipoteticas.json, e compara com o rotulo do dataset.

Mostra:
- quantas RATs mudam (perdem Bobinagem/Estator, perdem Rolamento ou ficam sem
  nenhuma das duas), por combinacao de rotulos e por origem_da_categoria, e
  quantas fotos isso representa;
- exemplos aleatorios de RATs que mudam, com a frase hipotetica que
  sustentava o rotulo.

Uso:
    backend/.venv/Scripts/python.exe backend/ml/medir_hipoteticas.py
"""

import json
import random
import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ))  # categorizar_rats.py e triagem_*.py ficam na raiz do projeto

from categorizar_rats import (  # noqa: E402
    SEPARADOR_FRASE,
    carregar_regras,
    categorizar,
    ler_csv,
    sem_acento,
)
from montar_dataset_v2 import COMBINACOES, combinacao  # noqa: E402
from montar_dataset_v2 import SAIDA as DATASET_PATH
from triagem_pdfs import carregar_lexico  # noqa: E402
from validar_texto_v2 import ROTULOS  # noqa: E402

LEXICO_HIPOTETICAS_PATH = RAIZ / "lexico_hipoteticas.json"

ORIGENS = ("relato", "ambos", "constatação")
MUDANCAS = ("perde Bobinagem/Estator", "perde Rolamento", "fica sem evidência de motor")
N_EXEMPLOS = 10
SEMENTE = 42
TAMANHO_FRASE = 200


def carregar_marcadores() -> tuple[re.Pattern, list[str]]:
    with open(LEXICO_HIPOTETICAS_PATH, "r", encoding="utf-8") as f:
        marcadores = json.load(f)["marcadores"]
    return re.compile(r"\b(?:" + "|".join(re.escape(m) for m in marcadores) + r")\b"), marcadores


def frases(texto: str) -> list[str]:
    limites = [0] + [m.end() for m in SEPARADOR_FRASE.finditer(texto)] + [len(texto)]
    return [texto[a:b].strip() for a, b in zip(limites, limites[1:]) if texto[a:b].strip()]


def rotulos(texto: str, regras: dict, lexico_motores: dict) -> list[int]:
    detectadas = categorizar(texto, regras, lexico_motores)["categorias_detectadas"].split("|")
    return [int(categoria in detectadas) for _, categoria in ROTULOS]


def analisar(linha: dict, marcador: re.Pattern, regras: dict, lexico_motores: dict) -> dict | None:
    """Devolve a mudanca de rotulo da RAT sem as frases hipoteticas, ou None se nao muda."""
    texto = linha["relato_bruto"] or linha["texto_constatacao"]
    todas = frases(re.sub(r"\s+", " ", texto))
    hipoteticas = [f for f in todas if marcador.search(sem_acento(f.lower()))]
    if not hipoteticas:
        return None

    antes = [int(linha[coluna]) for coluna, _ in ROTULOS]
    depois = rotulos(" ".join(f for f in todas if f not in hipoteticas), regras, lexico_motores)
    if depois == antes:
        return None

    perdidos = [j for j in range(len(ROTULOS)) if antes[j] and not depois[j]]
    if not any(depois):
        mudanca = "fica sem evidência de motor"
    else:
        mudanca = f"perde {ROTULOS[perdidos[0]][1]}" if perdidos else "ganha rótulo"

    # a frase hipotetica que sustentava (um dos) rotulos perdidos
    sustentava = next(
        (f for f in hipoteticas if any(rotulos(f, regras, lexico_motores)[j] for j in perdidos)), hipoteticas[0]
    )
    achados = sorted({m.group(0) for f in hipoteticas for m in marcador.finditer(sem_acento(f.lower()))})
    return {"antes": antes, "depois": depois, "mudanca": mudanca, "frase": sustentava, "marcadores": achados}


def nome_rotulo(valores: list[int]) -> str:
    return " + ".join(categoria for (_, categoria), v in zip(ROTULOS, valores) if v) or "nenhum"


def imprimir_tabela(titulo: str, chaves: tuple[str, ...], chave_de, linhas: list[dict], mudancas: dict) -> None:
    print(f"\n| {titulo} | RATs | Fotos | " + " | ".join(MUDANCAS) + " | Mudam | Fotos das que mudam |")
    print("|---|---|---|" + "---|" * (len(MUDANCAS) + 2))
    for chave in chaves + ("TOTAL",):
        grupo = [l for l in linhas if chave == "TOTAL" or chave_de(l) == chave]
        mudam = [l for l in grupo if l["rat"] in mudancas]
        por_tipo = [sum(mudancas[l["rat"]]["mudanca"] == tipo for l in mudam) for tipo in MUDANCAS]
        print(
            f"| {chave} | {len(grupo)} | {sum(int(l['qtd_fotos']) for l in grupo)} | "
            + " | ".join(str(n) for n in por_tipo)
            + f" | {len(mudam)} | {sum(int(l['qtd_fotos']) for l in mudam)} |"
        )


def main() -> None:
    marcador, lista = carregar_marcadores()
    regras, lexico_motores = carregar_regras(), carregar_lexico()
    linhas = ler_csv(DATASET_PATH)

    mudancas = {}
    com_hipotetica = 0
    for linha in linhas:
        texto = linha["relato_bruto"] or linha["texto_constatacao"]
        com_hipotetica += bool(marcador.search(sem_acento(texto.lower())))
        resultado = analisar(linha, marcador, regras, lexico_motores)
        if resultado:
            mudancas[linha["rat"]] = resultado

    print(f"Marcadores de hipótese: {', '.join(lista)}")
    print(f"RATs no dataset: {len(linhas)}")
    print(f"  com alguma frase hipotética no texto que deu o rótulo: {com_hipotetica}")
    print(f"  que mudam de rótulo sem essas frases: {len(mudancas)}")

    imprimir_tabela("Combinação de rótulos", COMBINACOES, combinacao, linhas, mudancas)
    imprimir_tabela("Origem da categoria", ORIGENS, lambda l: l["origem_da_categoria"], linhas, mudancas)

    por_marcador: dict[str, int] = {}
    for m in mudancas.values():
        for achado in m["marcadores"]:
            por_marcador[achado] = por_marcador.get(achado, 0) + 1
    print("\nMarcadores presentes nas RATs que mudam:", ", ".join(f"{k}: {v}" for k, v in sorted(por_marcador.items())))

    print(f"\nExemplos de RATs que mudam ({min(N_EXEMPLOS, len(mudancas))} de {len(mudancas)}):")
    for rat in random.Random(SEMENTE).sample(sorted(mudancas), min(N_EXEMPLOS, len(mudancas))):
        m = mudancas[rat]
        print(f"  RAT {rat}: {nome_rotulo(m['antes'])} -> {nome_rotulo(m['depois'])} | {m['frase'][:TAMANHO_FRASE]}")


if __name__ == "__main__":
    main()
