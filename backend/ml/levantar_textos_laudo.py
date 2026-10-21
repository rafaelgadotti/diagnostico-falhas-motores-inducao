"""Levantamento (SOMENTE LEITURA) dos textos de conclusão dos laudos reais, para montar o
texto-base do laudo em PDF. Lê os PDFs e os manifests; grava só dados/texto_base_candidatos.md.

Universo: todas as RATs dos dois manifests de categorias (lote 1: manifest_categorias.csv;
lote 2: manifest_categorias_lote2.csv), com a categoria sugerida por categorizar_rats.py
(coluna categoria_sugerida; Bobinagem/Estator agrupa "Bobinagem" e "Estator").

Nomes de pessoas/empresas, CNPJ, telefones, e-mails, endereços, datas e valores são mascarados
([NOME], [EMPRESA], [CNPJ], [TELEFONE], [EMAIL], [ENDERECO], [DATA], [VALOR]) antes de qualquer
texto ir para o relatório.

Uso (de backend/): .venv/Scripts/python.exe -X utf8 ml/levantar_textos_laudo.py
"""

import csv
import random
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

import pymupdf

RAIZ = Path(__file__).resolve().parents[2]
LOTE1 = RAIZ / "dados" / "manifest_categorias.csv"
LOTE2 = RAIZ / "dados" / "manifest_categorias_lote2.csv"
PDFS1 = RAIZ / "dados" / "rats_brutos"
PDFS2 = Path("D:/diagnostico-motores-dados/lote2_bruto")
SAIDA = RAIZ / "dados" / "texto_base_candidatos.md"

CATEGORIAS = ["Bobinagem/Estator", "Rolamento", "Rotor", "Carcaça"]
AGRUPA = {"Bobinagem": "Bobinagem/Estator", "Estator": "Bobinagem/Estator"}
PERMITIDAS_MAIUSCULAS = {"FAMAC", "WEG", "RAT", "NF", "PDF", "AT", "IP", "OP", "CV", "HZ", "ISO", "NBR", "ABNT", "SAP"}


def sem_acento(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


# ------------------------------------------------------------------ leitura
def universo() -> list[dict]:
    linhas = []
    for manifest, pasta, lote in ((LOTE1, PDFS1, 1), (LOTE2, PDFS2, 2)):
        with open(manifest, encoding="utf-8", newline="") as f:
            for r in csv.DictReader(f):
                cat = AGRUPA.get(r["categoria_sugerida"], r["categoria_sugerida"])
                linhas.append({"rat": r["rat_numero"], "lote": lote, "categoria": cat, "pdf": pasta / r["arquivo"]})
    return linhas


LINHA_TIMBRE = re.compile(
    r"^(www\.famac|famac ind[uú]stria|rua ponte|p[aá]gina \d+ de \d+|fone: \(47\) 3374 - 6000)", re.I
)


def ler_linhas(pdf: Path) -> list[str]:
    with pymupdf.open(pdf) as doc:
        bruto = "\n".join(p.get_text() for p in doc)
    bruto = re.sub(r"-[ \t]*\n[ \t]*(?=[a-zà-ú])", "", bruto)  # hifenização de fim de linha
    return [l.strip() for l in bruto.splitlines() if l.strip() and not LINHA_TIMBRE.match(l.strip())]


# ------------------------------------------------------------------ seções
def entidades_do_cabecalho(linhas: list[str]) -> dict[str, list[str]]:
    """Valores pessoais do cabeçalho (só para mascarar o que vazar nas conclusões)."""
    achados = {"[EMPRESA]": [], "[NOME]": [], "[CIDADE]": []}
    rotulos = {r"raz[aã]o social": "[EMPRESA]", r"nome": "[NOME]", r"munic[ií]pio": "[CIDADE]", r"analista": "[NOME]"}
    for i, l in enumerate(linhas):
        for rot, tag in rotulos.items():
            m = re.match(rf"^{rot}\s*:\s*(.*)$", l, re.I)
            if m:
                valor = m.group(1).strip()
                if not valor and i + 1 < len(linhas) and not linhas[i + 1].endswith(":"):
                    valor = linhas[i + 1].strip()
                if len(valor) >= 3:
                    achados[tag].append(valor)
    return achados


def secao(texto: str, inicio: str, fim: str) -> str | None:
    m = re.search(rf"(?:^|\n)\s*{inicio}\s*:\s*(.*?)(?=\n\s*(?:{fim})|\Z)", texto, re.I | re.S)
    if not m:
        return None
    return re.sub(r"\s+", " ", m.group(1)).strip() or None


def conclusao_e_evidencias(linhas: list[str]) -> tuple[str | None, str | None]:
    texto = "\n".join(linhas)
    texto_sa = texto  # as buscas usam [aã]/[êe] para tolerar acentos
    # a ÚLTIMA ocorrência de "Conclusão:" (a primeira pode estar numa frase da análise)
    posicoes = [m.start() for m in re.finditer(r"(?:^|\n)\s*Conclus[aã]o\s*:", texto_sa, re.I)]
    conclusao = None
    if posicoes:
        conclusao = secao(texto_sa[posicoes[-1]:], r"Conclus[aã]o", r"Analista\s*:|Assist[eê]ncia T[eé]cnica Famac")
    evid = secao(texto_sa, r"Evid[eê]ncias?", r"Causas?\s+prov|Conclus[aã]o|Imagens|Recomenda|Analista\s*:")
    return conclusao, evid


# ------------------------------------------------------------------ máscara
RX = [
    (re.compile(r"[\w.+-]+@[\w-]+(\.[\w-]+)+"), "[EMAIL]"),
    (re.compile(r"\b\d{2}\.?\d{3}\.?\d{3}/?\d{4}-?\d{2}\b"), "[CNPJ]"),
    (re.compile(r"\(?\b\d{2}\)?\s?9?\d{4}[-\s]?\d{4}\b"), "[TELEFONE]"),
    (re.compile(r"\b\d{5}-?\d{3}\b"), "[CEP]"),
    (re.compile(r"\b\d{1,2}/\d{1,2}/\d{2,4}\b"), "[DATA]"),
    (re.compile(r"R\$\s?[\d.,]+"), "[VALOR]"),
    (re.compile(r"\b(?:rua|av\.?|avenida|rod\.?|rodovia|estrada)\s+[^,.;]{3,60}", re.I), "[ENDERECO]"),
    (re.compile(r"\b(?:sr|sra|srta|dr|dra)\.?\s+[A-ZÀ-Ú][\wÀ-ú]+(?:\s+[A-ZÀ-Ú][\wÀ-ú]+)*"), "[NOME]"),
    (re.compile(r"\b[A-ZÀ-Ú0-9][A-ZÀ-Ú0-9&.\-' ]{3,}\s(?:LTDA|EIRELI|ME|EPP|S/?A)\b\.?"), "[EMPRESA]"),
]


def mascarar(texto: str, entidades: dict[str, list[str]]) -> str:
    for tag, valores in entidades.items():
        for v in sorted(set(valores), key=len, reverse=True):
            texto = re.sub(re.escape(v), tag, texto, flags=re.I)
    for rx, tag in RX:
        texto = rx.sub(tag, texto)
    # sobra de palavras TODAS EM MAIÚSCULAS (≥4 letras) que não são siglas conhecidas: pode ser nome
    def _maius(m):
        return m.group(0) if m.group(0) in PERMITIDAS_MAIUSCULAS else "[NOME]"
    return re.sub(r"\b[A-ZÀ-Ú]{4,}\b", _maius, texto)


def normalizar(texto: str) -> list[str]:
    t = re.sub(r"\d+", " ", texto.lower())
    return re.findall(r"\[[a-z]+\]|[a-zà-ú]+", t)


# ------------------------------------------------------------------ agrupamento
def jaccard(a: set, b: set) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def shingles(tokens: list[str], n: int = 3) -> set:
    return {tuple(tokens[i:i + n]) for i in range(max(1, len(tokens) - n + 1))}


def agrupar(itens: list[dict]) -> list[list[dict]]:
    """itens: dicts com 'tokens'. Une: texto idêntico; mesmos 8 primeiros e 8 últimos termos; shingles >= 0,9."""
    n = len(itens)
    pai = list(range(n))

    def achar(i):
        while pai[i] != i:
            pai[i] = pai[pai[i]]
            i = pai[i]
        return i

    def unir(i, j):
        pai[achar(i)] = achar(j)

    por_chave = {}
    for i, it in enumerate(itens):
        t = it["tokens"]
        for chave in (("exato", tuple(t)), ("bordas", tuple(t[:8]), tuple(t[-8:])) if len(t) >= 8 else None):
            if chave is None:
                continue
            if chave in por_chave:
                unir(i, por_chave[chave])
            else:
                por_chave[chave] = i
    sh = [shingles(it["tokens"]) for it in itens]
    for i in range(n):
        for j in range(i + 1, n):
            if achar(i) == achar(j):
                continue
            li, lj = len(itens[i]["tokens"]), len(itens[j]["tokens"])
            if min(li, lj) / max(li, lj, 1) < 0.8:
                continue
            if jaccard(sh[i], sh[j]) >= 0.9:
                unir(i, j)
    grupos = defaultdict(list)
    for i in range(n):
        grupos[achar(i)].append(itens[i])
    return sorted(grupos.values(), key=len, reverse=True)


def representante(grupo: list[dict]) -> str:
    """Texto (mascarado, com caixa original) mais comum do grupo."""
    c = Counter(" ".join(it["tokens"]) for it in grupo)
    mais = c.most_common(1)[0][0]
    return next(it["mascarado"] for it in grupo if " ".join(it["tokens"]) == mais)


# ------------------------------------------------------------------ estrutura
ROTULO = re.compile(r"^([A-Za-zÀ-ú][A-Za-zÀ-ú /º.\-]{1,44}?)\s*:\s*(?:\S.*)?$")
TITULOS = [
    ("LAUDO TÉCNICO", r"^laudo t[eé]cnico$"),
    ("Assistente Técnico", r"^assistente t[eé]cnico$"),
    ("Cliente / Consumidor final", r"^cliente\s*/\s*consumidor final$"),
    ("Revendedor", r"^revendedor$"),
]
SECOES = [
    ("LAUDO TÉCNICO (título)", r"^laudo t[eé]cnico$"),
    ("Referência: Relatório de RAT", r"^refer[eê]ncia"),
    ("Identificação das Partes", r"^identifica[cç][aã]o das partes"),
    ("Assistente Técnico", r"^assistente t[eé]cnico$"),
    ("Cliente / Consumidor final", r"^cliente\s*/\s*consumidor final$"),
    ("Revendedor", r"^revendedor$"),
    ("Identificação do Produto", r"^identifica[cç][aã]o do produto"),
    ("Defeito reclamado", r"^defeito reclamado\s*:"),
    ("Análise do Produto", r"^an[aá]lise do produto\s*:"),
    ("Evidências (cláusula)", r"evid[eê]ncias?\s*:"),
    ("Causas prováveis", r"causas? prov[aá]ve"),
    ("Imagens", r"^imagens\s*:"),
    ("Etiqueta da Bomba", r"^etiqueta da bomba\s*:"),
    ("Imagens dos Componentes", r"^imagens dos componentes"),
    ("Conclusão", r"^conclus[aã]o\s*:"),
    ("Analista (rodapé)", r"^analista\s*:"),
    ("Assistência Técnica Famac Motobombas (rodapé)", r"^assist[eê]ncia t[eé]cnica famac motobombas"),
]


def rotulos_em_ordem(linhas: list[str]) -> dict[str, list[str]]:
    """Rótulos (sem valores), em ordem, separados em cabeçalho / corpo / rodapé."""
    partes = {"cabecalho": [], "corpo": [], "rodape": []}
    zona = "cabecalho"
    vistos = set()
    for l in linhas:
        n = sem_acento(l).lower()
        if re.match(r"^defeito reclamado", n):
            zona = "corpo"
        elif re.match(r"^conclus", n):
            zona = "rodape"
        nome = None
        for rotulo, rx in TITULOS:
            if re.match(rx, n):
                nome = rotulo
        m = ROTULO.match(l)
        if nome is None and m and len(m.group(1).split()) <= 6 and not m.group(1).strip()[0].islower():
            nome = m.group(1).strip()
        if re.match(r"^imagem \d+", n) or re.match(r"^p[aá]gina", n):
            continue
        if nome and (zona, nome) not in vistos:
            vistos.add((zona, nome))
            partes[zona].append(nome)
    return partes


def main() -> None:
    falhas = []
    todos = universo()
    print(f"RATs no universo: {len(todos)}", flush=True)

    docs = []
    for r in todos:
        try:
            linhas = ler_linhas(r["pdf"])
        except Exception as e:  # noqa: BLE001
            falhas.append(f"{r['rat']}: {type(e).__name__}")
            continue
        conclusao, evid = conclusao_e_evidencias(linhas)
        ent = entidades_do_cabecalho(linhas)
        doc = {**r, "linhas": linhas, "ent": ent}
        for campo, texto in (("conclusao", conclusao), ("evidencias", evid)):
            if texto:
                masc = mascarar(texto, ent)
                doc[campo] = {"mascarado": masc, "tokens": normalizar(masc)}
        docs.append(doc)
    print(f"PDFs lidos: {len(docs)}; falhas: {len(falhas)}", flush=True)

    por_cat = defaultdict(list)
    for d in docs:
        por_cat[d["categoria"]].append(d)

    L = ["# Texto-base do laudo: candidatos extraídos dos laudos reais", "",
         "Levantamento somente leitura. Nomes, empresas, CNPJ, telefones, e-mails, endereços, datas e valores estão mascarados "
         "([NOME], [EMPRESA], [CNPJ], [TELEFONE], [EMAIL], [ENDERECO], [DATA], [VALOR]). Toda palavra em maiúsculas com 4 ou mais "
         "letras que não seja sigla conhecida também foi mascarada, por precaução (pode ter escondido termos técnicos em caixa alta).", ""]

    # universo
    L += ["## Universo", "", f"{len(docs)} laudos lidos (lote 1: {sum(d['lote'] == 1 for d in docs)}, lote 2: {sum(d['lote'] == 2 for d in docs)}); "
          f"falhas de leitura: {len(falhas)}.", "", "| Categoria (regras de categorizar_rats.py) | RATs | com Conclusão | com Evidências |", "|---|---|---|---|"]
    for cat, ds in sorted(por_cat.items(), key=lambda kv: -len(kv[1])):
        L.append(f"| {cat} | {len(ds)} | {sum('conclusao' in d for d in ds)} | {sum('evidencias' in d for d in ds)} |")
    L.append("")

    # 1. estrutura
    L += ["## 1. Estrutura dos laudos", "", "### Seções e rótulos em 5 laudos por categoria (só rótulos, na ordem em que aparecem)", ""]
    rng = random.Random(0)
    for cat in CATEGORIAS:
        ds = por_cat.get(cat, [])
        if not ds:
            L += [f"**{cat}**: nenhuma RAT na categoria.", ""]
            continue
        amostra = rng.sample(ds, min(5, len(ds)))
        L += [f"**{cat}** ({len(ds)} RATs; {len(amostra)} laudos amostrados)", ""]
        for k, d in enumerate(amostra, 1):
            p = rotulos_em_ordem(d["linhas"])
            L.append(f"- Laudo {k} (lote {d['lote']}): cabeçalho: {' › '.join(p['cabecalho']) or '—'} | corpo: {' › '.join(p['corpo']) or '—'} | rodapé: {' › '.join(p['rodape']) or '—'}")
        L.append("")

    L += ["### Em quantos laudos (de todo o universo) cada seção aparece", "", "| Seção | Laudos | % |", "|---|---|---|"]
    contagem = Counter()
    rotulos_livres = Counter()
    for d in docs:
        normal = [sem_acento(l).lower() for l in d["linhas"]]
        for nome, rx in SECOES:
            if any(re.search(rx, n) for n in normal):
                contagem[nome] += 1
        for rot in {m.group(1).strip().lower() for l in d["linhas"] if (m := ROTULO.match(l)) and len(m.group(1).split()) <= 6}:
            rotulos_livres[rot] += 1
    for nome, _ in SECOES:
        L.append(f"| {nome} | {contagem[nome]} | {100 * contagem[nome] / len(docs):.1f}% |")
    L += ["", "Outros rótulos de campos que aparecem com `Rótulo:` em pelo menos 3% dos laudos:", "", "| Rótulo | Laudos | % |", "|---|---|---|"]
    for rot, n in rotulos_livres.most_common(40):
        if n / len(docs) >= 0.03:
            L.append(f"| {rot} | {n} | {100 * n / len(docs):.1f}% |")
    L.append("")

    # 2 e 3. conclusões por categoria
    L += ["## 2 e 3. Conclusões mais frequentes por categoria", "",
          "Grupos: textos idênticos, ou com os mesmos 8 primeiros e 8 últimos termos, ou com similaridade de shingles (3 palavras) ≥ 0,9. "
          "Os percentuais são sobre as RATs da categoria."]
    todos_grupos = {}
    for cat in CATEGORIAS:
        ds = por_cat.get(cat, [])
        L += ["", f"### {cat}", ""]
        for campo, titulo in (("conclusao", "Conclusão"), ("evidencias", "Evidências")):
            itens = [{**d[campo], "rat": d["rat"]} for d in ds if campo in d]
            L.append(f"**{titulo}**: {len(itens)} de {len(ds)} RATs ({100 * len(itens) / max(len(ds), 1):.0f}%) têm o texto.")
            if not itens:
                L.append("")
                continue
            grupos = agrupar(itens)
            if campo == "conclusao":
                todos_grupos[cat] = grupos
            especificos = sum(1 for g in grupos if len(g) == 1)
            padrao = sum(len(g) for g in grupos if len(g) > 1)
            L.append(f"- {len(grupos)} grupos distintos. {titulo} **específica** (aparece em uma só RAT): {especificos} RATs "
                     f"({100 * especificos / len(itens):.0f}%). **Parágrafo-padrão** (grupo com 2 ou mais RATs): {padrao} RATs ({100 * padrao / len(itens):.0f}%).")
            for k, g in enumerate(grupos[:3], 1):
                L += ["", f"{k}. **{len(g)} RATs** — {100 * len(g) / len(ds):.1f}% da categoria ({100 * len(g) / len(itens):.1f}% das RATs com {titulo.lower()})", "",
                      "   > " + representante(g)]
            L.append("")

    # 4. frase de garantia
    L += ["## 4. Frase de garantia que fecha a conclusão e o texto que vem depois", "",
          "A frase de fechamento é a ÚLTIMA frase da conclusão que contém \"garantia\" (se nenhuma contiver, a última frase). "
          "O \"texto seguinte\" é o que vem depois dela dentro da conclusão."]

    def fechamento(masc: str) -> tuple[str, str]:
        frases = [f for f in re.split(r"(?<=[.!?])\s+", masc) if f.strip()]
        idx = max((i for i, f in enumerate(frases) if "garantia" in sem_acento(f).lower()), default=len(frases) - 1)
        return frases[idx].strip(), " ".join(frases[idx + 1:]).strip()

    def bloco_garantia(rotulo: str, ds: list[dict]):
        formas, seguintes = Counter(), defaultdict(Counter)
        exemplos = {}
        n_total = 0
        for d in ds:
            if "conclusao" not in d:
                continue
            n_total += 1
            fecha, depois = fechamento(d["conclusao"]["mascarado"])
            chave = " ".join(normalizar(fecha))
            formas[chave] += 1
            exemplos.setdefault(chave, fecha)
            ch_dep = " ".join(normalizar(depois)) or "(nada depois)"
            seguintes[chave][ch_dep] += 1
            exemplos.setdefault("dep:" + ch_dep, depois or "(nada depois)")
        L.extend(["", f"### {rotulo} ({n_total} conclusões)", ""])
        for k, (chave, n) in enumerate(formas.most_common(5), 1):
            L.append(f"{k}. **{n} RATs ({100 * n / max(n_total, 1):.1f}%)** — \"{exemplos[chave]}\"")
            dep, nd = seguintes[chave].most_common(1)[0]
            L.append(f"   - texto seguinte mais comum ({nd} de {n}): " + (f"> {exemplos['dep:' + dep]}" if dep != "(nada depois)" else "(nada depois da frase)"))

    bloco_garantia("Todas as categorias", docs)
    for cat in CATEGORIAS[:2]:
        bloco_garantia(cat, por_cat.get(cat, []))


    # 5. seções opcionais (aparecem em poucos laudos)
    L += ["", "## 5. Seções opcionais (aparecem em poucos laudos)", ""]
    for rotulo, ini, fim in (
        ("Observação Técnica", r"Observa[cç][aã]o T[eé]cnica", r"Imagens\s*:|Conclus[aã]o"),
        ("A Garantia fica automaticamente invalidada se", r"A Garantia fica automaticamente invalidada se", r"Considera[cç][oõ]es Gerais|Assist[eê]ncia T[eé]cnica Famac|\Z"),
        ("Considerações Gerais", r"Considera[cç][oõ]es Gerais", r"Assist[eê]ncia T[eé]cnica Famac|\Z"),
    ):
        itens = []
        for d in docs:
            t = secao(chr(10).join(d["linhas"]), ini, fim)
            if t:
                masc = mascarar(t, d["ent"])
                itens.append({"mascarado": masc, "tokens": normalizar(masc), "rat": d["rat"]})
        L.append(f"**{rotulo}**: {len(itens)} laudos ({100 * len(itens) / len(docs):.1f}%).")
        if itens:
            grupos = agrupar(itens)
            L.append(f"- {len(grupos)} grupos distintos; o mais comum tem {len(grupos[0])} laudos:")
            L += ["", "   > " + representante(grupos[0]), ""]

    if falhas:
        L += ["", "## Falhas de leitura", "", f"{len(falhas)} PDFs não puderam ser lidos (tipo do erro): " + ", ".join(sorted({f.split(': ')[1] for f in falhas}))]
    SAIDA.write_text("\n".join(L) + "\n", encoding="utf-8")
    print(f"Relatório: {SAIDA}")


if __name__ == "__main__":
    sys.exit(main())
