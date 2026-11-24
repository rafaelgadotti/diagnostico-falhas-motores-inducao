# Decisões técnicas e privacidade

## Decisões técnicas

| Decisão | Motivo |
|---|---|
| **A IA só apoia; o analista decide** | Os rótulos de treino vêm de regras, não de uma conferência especialista, então a decisão final precisa continuar humana |
| **CLIP congelado + regressão logística** | Com poucos milhares de fotos, extrair características de um modelo pré-treinado é mais estável do que treinar uma rede inteira. Uma ResNet34 foi testada e descartada (AUC 0,59) |
| **Busca de casos parecidos (TF-IDF + kNN) em vez de classificador de texto** | Dá ao analista casos concretos para comparar, e é honesto sobre o que o modelo sabe |
| **Fusão tardia com regra simples** | Fácil de explicar e de auditar; só pré-seleciona quando as duas fontes concordam |
| **IA opcional (HTTP 503)** | O sistema continua útil sem modelos, e quem clona o repositório não depende de arquivos grandes |
| **Banco de teste isolado** | Evita que um teste apague dados reais |
| **Modelo público sem nomes de pessoas** | Permite distribuir a IA junto com o código, protegendo as pessoas citadas nos relatos |

## Privacidade e dados

| No repositório | Fora do repositório |
|---|---|
| Código-fonte e migrações | Banco de dados real e arquivos enviados (`uploads/`) |
| Modelos públicos em `backend/modelos_publicos/` (o modelo de texto guarda **números de RAT e contagem de palavras**, sem os relatos e sem nomes de pessoas) | Modelos de treino originais e os dados usados para treinar |
| `exemplos_teste/` (identificadores fictícios, fotos sem metadados) | O arquivo `.env` e qualquer senha |
| `backend/.env.example` (só modelos de configuração) | Relatos, fotos e nomes de clientes reais |

O uso dos dados e das imagens foi **autorizado pela empresa parceira**.
