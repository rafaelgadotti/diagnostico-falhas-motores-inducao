"""Inferência da IA de pré-diagnóstico (texto TF-IDF + fotos CLIP), para uso pela API.

Carrega os modelos UMA vez, de forma preguiçosa (primeira chamada), só do disco
(local_files_only). Os artefatos vêm de settings.modelos_dir; o CLIP, de settings.hf_home_ia.
Cobre apenas Bobinagem/Estator e Rolamento. Nunca devolve nem guarda o texto do relato.

O pré-processamento da foto replica a classe Clip de extrair_features_v2.py:
CLIPImageProcessor.from_pretrained(<id>) (revisão "main" do cache, onde está o
preprocessor_config.json), get_image_features em fp32, SEM normalizar o vetor (o
StandardScaler do pipeline salvo faz a padronização).
"""

import json
import logging
import os
import threading
import time
from pathlib import Path

from config import settings
from ml.pre_texto import preprocessar

logger = logging.getLogger(__name__)

VERSAO_FOTO_ESPERADA = "foto-clip-v2b"
ROTULOS = ("bobinagem_estator", "rolamento")  # nomes na API
_ROTULO_DATASET = {"bobinagem_estator": "tem_bobinagem_estator", "rolamento": "tem_rolamento"}
NOME_TIPO_FALHA = {"bobinagem_estator": "Bobinagem/Estator", "rolamento": "Rolamento"}
MIN_CARACTERES_RELATO = 10
K_VIZINHOS = 5


class ModelosIndisponiveis(RuntimeError):
    """Arquivos de modelo ausentes ou incompatíveis (a API responde 503)."""


_trava_carga = threading.Lock()
_trava_uso = threading.Lock()
_estado: dict | None = None


def _carregar() -> dict:
    global _estado
    if _estado is not None:
        return _estado
    with _trava_carga:
        if _estado is not None:
            return _estado
        inicio = time.perf_counter()
        pasta = Path(settings.modelos_dir)
        arquivos = {n: pasta / n for n in ("texto_tfidf.joblib", "foto_clip.joblib", "metadata.json")}
        faltando = [n for n, p in arquivos.items() if not p.is_file()]
        if faltando:
            raise ModelosIndisponiveis(f"Arquivos de modelo ausentes em {pasta}: {', '.join(faltando)}.")

        meta = json.loads(arquivos["metadata.json"].read_text(encoding="utf-8"))
        if meta.get("versao_foto") != VERSAO_FOTO_ESPERADA:
            raise ModelosIndisponiveis(
                f"Versão do modelo de foto inesperada: {meta.get('versao_foto')!r} (esperada {VERSAO_FOTO_ESPERADA!r})."
            )

        # O cache do Hugging Face precisa estar definido ANTES de importar transformers.
        os.environ["HF_HOME"] = str(settings.hf_home_ia)
        os.environ["TRANSFORMERS_OFFLINE"] = "1"
        os.environ["HF_HUB_OFFLINE"] = "1"
        import joblib
        import torch
        from transformers import CLIPImageProcessor, CLIPVisionModelWithProjection

        try:
            texto = joblib.load(arquivos["texto_tfidf.joblib"])
            foto = joblib.load(arquivos["foto_clip.joblib"])
            clip_id, revisao = meta["clip"]["id"], meta["clip"]["revisao"]
            processador = CLIPImageProcessor.from_pretrained(clip_id, local_files_only=True)
            dispositivo = torch.device("cuda" if torch.cuda.is_available() else "cpu")
            modelo = (
                CLIPVisionModelWithProjection.from_pretrained(
                    clip_id, revision=revisao, use_safetensors=True, local_files_only=True
                )
                .eval()
                .to(dispositivo)
            )
        except Exception as erro:  # arquivo corrompido, cache do CLIP ausente etc.
            raise ModelosIndisponiveis(f"Falha ao carregar os modelos: {type(erro).__name__}: {erro}") from erro

        _estado = {
            "meta": meta,
            "versao_texto": meta["versao_texto"],
            "versao_foto": meta["versao_foto"],
            "tfidf": texto["vetorizador"],
            "matriz": texto["matriz"],
            "casos": {
                "rat": [str(r) for r in texto["rat"]],
                "bobinagem_estator": texto["tem_bobinagem_estator"],
                "rolamento": texto["tem_rolamento"],
                "lote": texto["lote"],
            },
            "classificadores": foto["modelos"],
            "processador": processador,
            "clip": modelo,
            "dispositivo": dispositivo,
            "torch": torch,
            "tempo_carga_s": time.perf_counter() - inicio,
        }
        return _estado


def carregar() -> dict:
    """Força o carregamento (ou levanta ModelosIndisponiveis) e devolve o estado."""
    return _carregar()


def versoes() -> tuple[str, str]:
    e = _carregar()
    return e["versao_texto"], e["versao_foto"]


def vetores_clip(imagens: list) -> "object":
    """Vetores get_image_features (float32, não normalizados) de uma lista de imagens PIL RGB."""
    e = _carregar()
    torch = e["torch"]
    with _trava_uso, torch.inference_mode():
        entradas = e["processador"](images=imagens, return_tensors="pt").to(e["dispositivo"])
        return e["clip"](**entradas).image_embeds.float().cpu().numpy()


def analisar_texto(relato: str | None) -> dict:
    texto = (relato or "").strip()
    indisponivel = lambda motivo: {"disponivel": False, "motivo": motivo, "scores": None, "casos_parecidos": []}  # noqa: E731
    if len(texto) < MIN_CARACTERES_RELATO:
        return indisponivel(f"Relato com menos de {MIN_CARACTERES_RELATO} caracteres.")
    e = _carregar()
    preparado = preprocessar(texto)
    if not preparado:
        return indisponivel("O relato não tem termos aproveitáveis.")
    vetor = e["tfidf"].transform([preparado])
    # TF-IDF já sai normalizado (L2): o produto escalar é o cosseno.
    sims = (e["matriz"] @ vetor.T).toarray().ravel()
    vizinhos = sims.argsort()[::-1][:K_VIZINHOS]
    if sims[vizinhos[0]] < settings.limiar_texto_sim_min:
        return indisponivel("O relato não se parece com nenhum caso conhecido.")
    casos = e["casos"]
    scores = {r: float(casos[r][vizinhos].mean()) for r in ROTULOS}
    parecidos = [
        {
            "rat": casos["rat"][i],
            "bobinagem_estator": bool(casos["bobinagem_estator"][i]),
            "rolamento": bool(casos["rolamento"][i]),
            "similaridade": float(sims[i]),
            "lote": int(casos["lote"][i]),
        }
        for i in vizinhos
    ]
    return {"disponivel": True, "motivo": None, "scores": scores, "casos_parecidos": parecidos}


def analisar_fotos(caminhos: list) -> dict:
    from PIL import Image, ImageOps

    imagens = []
    for caminho in list(caminhos)[: settings.max_fotos_ia]:
        try:
            with Image.open(caminho) as arquivo:
                imagens.append(ImageOps.exif_transpose(arquivo).convert("RGB"))
        except Exception as erro:  # foto ilegível: segue com as demais
            logger.warning("Foto ignorada pela IA (%s): %s", Path(caminho).name, type(erro).__name__)
            continue
    if not imagens:
        return {"disponivel": False, "motivo": "Nenhuma foto legível.", "n_fotos": 0, "scores": None}
    e = _carregar()
    vetores = vetores_clip(imagens).astype("float64")
    scores = {
        r: float(e["classificadores"][_ROTULO_DATASET[r]].predict_proba(vetores)[:, 1].mean()) for r in ROTULOS
    }
    return {"disponivel": True, "motivo": None, "n_fotos": len(imagens), "scores": scores}


def combinar_fontes(texto: dict, foto: dict) -> dict | None:
    """Regra PROVISÓRIA de sugestão (limiares ainda não calibrados).

    Um rótulo é "indicado" por uma fonte quando texto >= LIMIAR_TEXTO ou foto >= LIMIAR_FOTO.
    Só há pré-seleção quando as DUAS fontes estão disponíveis e indicam o MESMO rótulo; se os dois
    rótulos forem indicados pelas duas, os dois são sugeridos (a motobomba pode ter as duas falhas),
    e o de maior média é o principal. Se só uma fonte indica, ou se elas divergem, não há
    pré-seleção (os scores de cada fonte continuam sendo devolvidos).
    Confiança = média dos dois scores do rótulo. "todos" traz os indicados, do maior para o menor.
    """
    if not (texto.get("disponivel") and foto.get("disponivel")):
        return None
    indicados = [
        r
        for r in ROTULOS
        if texto["scores"][r] >= settings.limiar_texto and foto["scores"][r] >= settings.limiar_foto
    ]
    if not indicados:
        return None
    media = lambda r: (texto["scores"][r] + foto["scores"][r]) / 2  # noqa: E731
    todos = [
        {"rotulo": r, "nome": NOME_TIPO_FALHA[r], "confianca": media(r)}
        for r in sorted(indicados, key=media, reverse=True)
    ]
    return {**todos[0], "todos": todos}
