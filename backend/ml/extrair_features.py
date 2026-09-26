"""
Etapa 4 (passo 2): extrai um vetor de 512 caracteristicas por foto usando um
ResNet34 pre-treinado na ImageNet (sem a camada final de classificacao).
Nao ha treino de rede aqui -- e so um extrator de features fixo, para nao
reprocessar as fotos toda vez que testarmos um classificador diferente.

Le backend/ml/dados_treino.csv (gerado por preparar_dados.py) e salva
backend/ml/features_visao.parquet com colunas: rat_numero, categoria_treino,
categoria_original, caminho_foto, feature_0 ... feature_511.

Uso:
    backend/.venv/Scripts/python.exe backend/ml/extrair_features.py
"""

import csv
from pathlib import Path

import pandas as pd
import torch
from PIL import Image
from torchvision import models, transforms

RAIZ = Path(__file__).resolve().parents[2]
TABELA_ENTRADA = Path(__file__).parent / "dados_treino.csv"
SAIDA = Path(__file__).parent / "features_visao.parquet"

DISPOSITIVO = torch.device("cuda" if torch.cuda.is_available() else "cpu")

# pre-processamento padrao esperado pelo ResNet treinado na ImageNet
PREPROCESSAMENTO = transforms.Compose([
    transforms.Resize(256),
    transforms.CenterCrop(224),
    transforms.ToTensor(),
    transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]),
])


def carregar_extrator() -> torch.nn.Module:
    modelo = models.resnet34(weights=models.ResNet34_Weights.IMAGENET1K_V1)
    modelo.fc = torch.nn.Identity()  # remove a camada final -> saida vira o vetor de 512
    modelo.eval()
    modelo.to(DISPOSITIVO)
    return modelo


def extrair_vetor(modelo: torch.nn.Module, caminho_foto: Path) -> list[float]:
    imagem = Image.open(caminho_foto).convert("RGB")
    tensor = PREPROCESSAMENTO(imagem).unsqueeze(0).to(DISPOSITIVO)
    with torch.no_grad():
        vetor = modelo(tensor)
    return vetor.squeeze(0).cpu().tolist()


def main() -> None:
    with open(TABELA_ENTRADA, encoding="utf-8") as f:
        linhas = list(csv.DictReader(f))

    print(f"Dispositivo: {DISPOSITIVO}")
    print(f"Fotos a processar: {len(linhas)}")

    modelo = carregar_extrator()

    registros = []
    for i, linha in enumerate(linhas, start=1):
        caminho_foto = RAIZ / linha["caminho_foto"]
        vetor = extrair_vetor(modelo, caminho_foto)
        registros.append({
            "rat_numero": linha["rat_numero"],
            "categoria_treino": linha["categoria_treino"],
            "categoria_original": linha["categoria_original"],
            "caminho_foto": linha["caminho_foto"],
            **{f"feature_{j}": v for j, v in enumerate(vetor)},
        })
        if i % 50 == 0 or i == len(linhas):
            print(f"  processadas {i}/{len(linhas)}")

    df = pd.DataFrame(registros)
    df.to_parquet(SAIDA, index=False)
    print(f"\nFeatures salvas em: {SAIDA}  (shape={df.shape})")


if __name__ == "__main__":
    main()
