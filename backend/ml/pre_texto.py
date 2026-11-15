import re
import unicodedata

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



def preprocessar(texto: str) -> str:
    sem_acento = strip_accents(texto.lower())
    palavras = re.findall(r"[a-z]+", sem_acento)
    palavras = [p for p in palavras if p not in STOPWORDS_PT and len(p) > 1]
    return " ".join(palavras)

