"""
Extrai caracteristicas de imagem das fotos de dados/dataset_v2.csv com tres
modelos congelados (sem ajuste fino):
  - resnet34: ResNet34 ImageNet sem a camada final (512), mesma logica de
    extrair_features.py;
  - dinov2:   facebook/dinov2-base, CLS concatenado com a media dos tokens de
    patch (1536);
  - clip:     openai/clip-vit-base-patch32, get_image_features (512). Os pesos
    vem da copia em safetensors (ver CLIP_REVISAO_SAFETENSORS).

Cada foto e decodificada UMA vez (rotacao do EXIF, conversao para RGB) e
passa pelos modelos pendentes, cada um com o seu pre-processamento. Foto
ilegivel e registrada e pulada.

Saidas em D:/diagnostico-motores-dados/features_v2/ (fora do projeto):
  - indice.csv: rat, lote, caminho, largura, altura, bytes, legivel, erro;
  - <modelo>.npz: "features" (float32) e "caminhos", na ordem das fotos
    legiveis do indice;
  - extracao_log.json: ambiente, tempos e decisoes (lido por validar_fotos_v2.py).

Retomavel: se o .npz de um modelo ja existe e os caminhos batem com as fotos
legiveis do indice, o modelo e pulado.

Os pesos sao baixados para D:/diagnostico-motores-dados/cache_modelos
(HF_HOME e TORCH_HOME), porque o C: tem pouco espaco.

Uso:
    backend/.venv/Scripts/python.exe backend/ml/extrair_features_v2.py
    backend/.venv/Scripts/python.exe backend/ml/extrair_features_v2.py --dispositivo cpu --lote 8
"""

import argparse
import csv
import json
import os
import shutil
import time
from pathlib import Path

DADOS_EXTERNOS = Path("D:/diagnostico-motores-dados")
CACHE_MODELOS = DADOS_EXTERNOS / "cache_modelos"
# precisa valer antes de importar torch/transformers, que leem estas variaveis ao carregar
os.environ["HF_HOME"] = str(CACHE_MODELOS)
os.environ["TORCH_HOME"] = str(CACHE_MODELOS)

import numpy as np  # noqa: E402
import torch  # noqa: E402
import transformers  # noqa: E402
from PIL import Image, ImageOps  # noqa: E402
from transformers import AutoImageProcessor, AutoModel, CLIPImageProcessor, CLIPModel  # noqa: E402

from extrair_features import PREPROCESSAMENTO as PREPROCESSAMENTO_RESNET  # noqa: E402
from extrair_features import carregar_extrator as carregar_resnet34  # noqa: E402

RAIZ = Path(__file__).resolve().parents[2]
DATASET_PATH = RAIZ / "dados" / "dataset_v2.csv"
FEATURES_DIR = DADOS_EXTERNOS / "features_v2"
INDICE_PATH = FEATURES_DIR / "indice.csv"
LOG_PATH = FEATURES_DIR / "extracao_log.json"

SEPARADOR_FOTOS = "|"
LOTE_INICIAL = 32
LOTES_MENORES = (16, 8)  # tentados, nesta ordem, se faltar memoria na GPU
# O ramo principal do CLIP so tem os pesos em pytorch_model.bin, e o transformers
# se recusa a abrir .bin com torch < 2.6 (CVE-2025-32434). Esta revisao e a
# conversao dos mesmos pesos para safetensors feita pelo SFconvertbot da Hugging
# Face (pull request 27 do repositorio do modelo), fixada pelo hash do commit.
CLIP_REVISAO_SAFETENSORS = "bf8895cff1da285aa497db31204d14464adcaa7c"
COLUNAS_INDICE = ["rat", "lote", "caminho", "largura", "altura", "bytes", "legivel", "erro"]


class Resnet34:
    nome = "resnet34"
    descricao = "ResNet34 ImageNet (torchvision), sem a camada final"

    def __init__(self, dispositivo: torch.device):
        self.dispositivo = dispositivo
        self.modelo = carregar_resnet34().to(dispositivo)

    def extrair(self, imagens: list[Image.Image]) -> torch.Tensor:
        lote = torch.stack([PREPROCESSAMENTO_RESNET(imagem) for imagem in imagens]).to(self.dispositivo)
        return self.modelo(lote)


class Dinov2:
    nome = "dinov2"
    descricao = "facebook/dinov2-base, CLS + média dos tokens de patch"

    def __init__(self, dispositivo: torch.device):
        self.dispositivo = dispositivo
        self.processador = AutoImageProcessor.from_pretrained("facebook/dinov2-base")
        self.modelo = AutoModel.from_pretrained("facebook/dinov2-base").eval().to(dispositivo)

    def extrair(self, imagens: list[Image.Image]) -> torch.Tensor:
        entradas = self.processador(images=imagens, return_tensors="pt").to(self.dispositivo)
        tokens = self.modelo(**entradas).last_hidden_state
        return torch.cat([tokens[:, 0], tokens[:, 1:].mean(dim=1)], dim=1)


class Clip:
    nome = "clip"
    descricao = "openai/clip-vit-base-patch32, get_image_features (pesos em safetensors)"

    def __init__(self, dispositivo: torch.device):
        self.dispositivo = dispositivo
        self.processador = CLIPImageProcessor.from_pretrained("openai/clip-vit-base-patch32")
        self.modelo = CLIPModel.from_pretrained(
            "openai/clip-vit-base-patch32", revision=CLIP_REVISAO_SAFETENSORS, use_safetensors=True
        ).eval().to(dispositivo)

    def extrair(self, imagens: list[Image.Image]) -> torch.Tensor:
        entradas = self.processador(images=imagens, return_tensors="pt").to(self.dispositivo)
        return self.modelo.get_image_features(**entradas)


EXTRATORES = (Resnet34, Dinov2, Clip)


def listar_fotos() -> list[dict]:
    with open(DATASET_PATH, "r", encoding="utf-8", newline="") as f:
        linhas = list(csv.DictReader(f))
    return [
        {"rat": l["rat"], "lote": l["lote"], "caminho": caminho}
        for l in linhas
        for caminho in l["fotos"].split(SEPARADOR_FOTOS)
        if caminho
    ]


def caminho_no_disco(caminho: str) -> Path:
    return Path(caminho) if Path(caminho).is_absolute() else RAIZ / caminho


def abrir_foto(caminho: str) -> Image.Image:
    with Image.open(caminho_no_disco(caminho)) as arquivo:
        return ImageOps.exif_transpose(arquivo).convert("RGB")


def ja_extraido(nome: str, caminhos_legiveis: list[str]) -> bool:
    arquivo = FEATURES_DIR / f"{nome}.npz"
    if not arquivo.exists():
        return False
    with np.load(arquivo, allow_pickle=False) as dados:
        return list(dados["caminhos"]) == caminhos_legiveis and len(dados["features"]) == len(caminhos_legiveis)


def extrair_com_recuo(extrator, imagens: list[Image.Image], estado: dict) -> np.ndarray:
    """Roda o extrator no lote; se faltar memoria na GPU, reduz o lote dele e tenta de novo."""
    while True:
        tamanho = estado["lote"]
        try:
            partes = []
            for inicio in range(0, len(imagens), tamanho):
                with torch.no_grad():
                    partes.append(extrator.extrair(imagens[inicio: inicio + tamanho]).float().cpu().numpy())
            return np.concatenate(partes)
        except torch.cuda.OutOfMemoryError:
            torch.cuda.empty_cache()
            menores = [t for t in LOTES_MENORES if t < tamanho]
            if not menores:
                raise
            estado["lote"] = menores[0]
            estado["decisoes"].append(f"{extrator.nome}: faltou memória na GPU com lote {tamanho}; reduzido para {menores[0]}")
            print(f"  {estado['decisoes'][-1]}", flush=True)


def ler_indice() -> list[dict] | None:
    if not INDICE_PATH.exists():
        return None
    with open(INDICE_PATH, "r", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def ambiente(dispositivo: torch.device) -> dict:
    info = {
        "torch": torch.__version__,
        "transformers": transformers.__version__,
        "cuda_disponivel": torch.cuda.is_available(),
        "dispositivo_usado": str(dispositivo),
        "livre_C_GB": round(shutil.disk_usage("C:/").free / 2**30, 1),
        "livre_D_GB": round(shutil.disk_usage("D:/").free / 2**30, 1),
        "HF_HOME": os.environ["HF_HOME"],
        "TORCH_HOME": os.environ["TORCH_HOME"],
    }
    if torch.cuda.is_available():
        gpu = torch.cuda.get_device_properties(0)
        info["gpu"] = gpu.name
        info["gpu_memoria_GB"] = round(gpu.total_memory / 2**30, 1)
    return info


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--dispositivo", choices=("cuda", "cpu"), default="cuda" if torch.cuda.is_available() else "cpu")
    parser.add_argument("--lote", type=int, default=LOTE_INICIAL)
    args = parser.parse_args()

    dispositivo = torch.device(args.dispositivo)
    FEATURES_DIR.mkdir(parents=True, exist_ok=True)
    CACHE_MODELOS.mkdir(parents=True, exist_ok=True)
    inicio_total = time.perf_counter()

    fotos = listar_fotos()
    log_anterior = json.loads(LOG_PATH.read_text(encoding="utf-8")) if LOG_PATH.exists() else {}
    log = {"ambiente": ambiente(dispositivo), "fotos_no_dataset": len(fotos), "lote_inicial": args.lote, "decisoes": [], "modelos": {}}
    print(f"Dispositivo: {dispositivo} | fotos no dataset: {len(fotos)}", flush=True)

    # um indice anterior so vale se for das mesmas fotos, na mesma ordem
    indice = ler_indice()
    if indice is not None and [l["caminho"] for l in indice] != [f["caminho"] for f in fotos]:
        log["decisoes"].append("índice anterior não bate com o dataset atual; todos os modelos serão extraídos de novo")
        indice = None

    pendentes = []
    for classe in EXTRATORES:
        if indice is not None and ja_extraido(classe.nome, [l["caminho"] for l in indice if l["legivel"] == "1"]):
            print(f"{classe.nome}: já extraído e batendo com o índice, pulado", flush=True)
            # mantem o registro (tempo, fotos) da execucao em que o modelo foi extraido
            log["modelos"][classe.nome] = log_anterior.get("modelos", {}).get(classe.nome, {"situacao": "extraído"})
            log["modelos"][classe.nome]["reaproveitado"] = True
        else:
            pendentes.append(classe)

    extratores, estados = [], {}
    for classe in pendentes:
        try:
            inicio = time.perf_counter()
            extrator = classe(dispositivo)
            extratores.append(extrator)
            estados[classe.nome] = {"lote": args.lote, "decisoes": log["decisoes"], "tempo": time.perf_counter() - inicio, "partes": [], "erro": None}
            print(f"{classe.nome}: carregado em {estados[classe.nome]['tempo']:.1f} s", flush=True)
        except Exception as erro:  # modelo que nao carrega nao impede os outros
            log["modelos"][classe.nome] = {"situacao": f"falhou ao carregar: {type(erro).__name__}: {erro}"}
            print(f"{classe.nome}: FALHOU ao carregar: {erro}", flush=True)

    linhas_indice = []
    tempo_decodificacao = 0.0
    buffer: list[Image.Image] = []

    def descarregar() -> None:
        for extrator in extratores:
            estado = estados[extrator.nome]
            if estado["erro"]:
                continue
            inicio = time.perf_counter()
            try:
                estado["partes"].append(extrair_com_recuo(extrator, buffer, estado))
            except Exception as erro:
                estado["erro"] = f"{type(erro).__name__}: {erro}"
                print(f"  {extrator.nome}: FALHOU na extração: {estado['erro']}", flush=True)
            estado["tempo"] += time.perf_counter() - inicio
        buffer.clear()

    for numero, foto in enumerate(fotos, start=1):
        linha = {**foto, "largura": "", "altura": "", "bytes": "", "legivel": 0, "erro": ""}
        inicio = time.perf_counter()
        try:
            linha["bytes"] = caminho_no_disco(foto["caminho"]).stat().st_size
            imagem = abrir_foto(foto["caminho"])
            linha["largura"], linha["altura"] = imagem.size
            linha["legivel"] = 1
            buffer.append(imagem)
        except Exception as erro:
            linha["erro"] = f"{type(erro).__name__}: {erro}"
            print(f"  foto ilegível, pulada: {foto['caminho']} ({linha['erro']})", flush=True)
        tempo_decodificacao += time.perf_counter() - inicio
        linhas_indice.append(linha)

        if extratores and (len(buffer) == args.lote or (numero == len(fotos) and buffer)):
            descarregar()
        elif not extratores:
            buffer.clear()
        if numero % 320 == 0 or numero == len(fotos):
            print(f"  {numero}/{len(fotos)} fotos", flush=True)

    with open(INDICE_PATH, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=COLUNAS_INDICE)
        writer.writeheader()
        writer.writerows(linhas_indice)

    legiveis = [l["caminho"] for l in linhas_indice if l["legivel"] == 1]
    for extrator in extratores:
        estado = estados[extrator.nome]
        if estado["erro"]:
            log["modelos"][extrator.nome] = {"situacao": f"falhou: {estado['erro']}", "tempo_s": round(estado["tempo"], 1)}
            continue
        features = np.concatenate(estado["partes"]).astype(np.float32)
        np.savez(FEATURES_DIR / f"{extrator.nome}.npz", features=features, caminhos=np.array(legiveis))
        log["modelos"][extrator.nome] = {
            "situacao": "extraído",
            "descricao": extrator.descricao,
            "tempo_s": round(estado["tempo"], 1),
            "fotos_processadas": len(features),
            "dimensoes": int(features.shape[1]),
            "lote_final": estado["lote"],
        }
        print(f"{extrator.nome}: {features.shape} em {estado['tempo']:.1f} s", flush=True)

    log["fotos_legiveis"] = len(legiveis)
    log["fotos_puladas"] = [{"caminho": l["caminho"], "erro": l["erro"]} for l in linhas_indice if l["legivel"] == 0]
    log["tempo_decodificacao_s"] = round(tempo_decodificacao, 1)
    log["tempo_total_s"] = round(time.perf_counter() - inicio_total, 1)
    log["execucoes_anteriores_s"] = log_anterior.get("execucoes_anteriores_s", []) + (
        [log_anterior["tempo_total_s"]] if "tempo_total_s" in log_anterior else []
    )
    with open(LOG_PATH, "w", encoding="utf-8") as f:
        json.dump(log, f, ensure_ascii=False, indent=2)

    print(f"Fotos legíveis: {len(legiveis)} | puladas: {len(log['fotos_puladas'])} | tempo total: {log['tempo_total_s']} s")
    print(f"Índice: {INDICE_PATH}\nLog: {LOG_PATH}")


if __name__ == "__main__":
    main()
