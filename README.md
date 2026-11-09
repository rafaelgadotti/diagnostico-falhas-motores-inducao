# Diagnóstico de Motores

Sistema web para registrar ocorrências de falha em motobombas, reunir as evidências (relato do técnico, foto da etiqueta e fotos da avaria) e emitir o laudo técnico de garantia em PDF. Uma IA local sugere um pré-diagnóstico a partir do relato e das fotos, comparando com casos já atendidos.

> **A IA é apoio, não decisão.** A sugestão pode estar errada e cobre só dois tipos de falha. Quem decide o tipo de falha e o parecer de garantia é sempre o analista; o sistema registra se ele concordou ou não com a sugestão.

Projeto de TCC / PAC extensionista, feito com uma empresa parceira.

---

## Requisitos

- **Python 3.12**
- **Node.js** (desenvolvido com a versão 24) e npm
- **PostgreSQL 17**
- **GPU NVIDIA com CUDA** (opcional): acelera a análise das fotos. Sem GPU, a IA roda na CPU, mais devagar.

---

## Backend (API)

Todos os comandos abaixo são executados dentro de `backend/` (o `alembic` e o `pytest` precisam disso para achar o `alembic.ini` e o `pytest.ini`). O arquivo `backend/.env` é sempre lido do lugar certo, de qualquer pasta que você rode o código.

### 1. Ambiente virtual e dependências

```bash
cd backend
python -m venv .venv
# Windows:
.venv\Scripts\activate
# Linux/macOS:
source .venv/bin/activate
```

O `requirements.txt` fixa o PyTorch na variante para CUDA 12.1 (`torch==2.5.1+cu121`), que não está no índice padrão do PyPI. Com GPU NVIDIA:

```bash
pip install -r requirements.txt --extra-index-url https://download.pytorch.org/whl/cu121
pip install -r requirements-dev.txt   # pytest e httpx, para os testes
```

Sem GPU, troque as linhas `torch==2.5.1+cu121` e `torchvision==0.20.1+cu121` por `torch==2.5.1` e `torchvision==0.20.1` antes de instalar.

O `requirements-ml.txt` só é necessário para rodar os scripts de treino e experimentos de `backend/ml/` (inclui o EasyOCR). A API não precisa dele.

### 2. Arquivo `.env`

Crie `backend/.env` a partir do modelo `backend/.env.example` (o `.env` está no `.gitignore` e **nunca** deve ir para o repositório). As duas primeiras variáveis são obrigatórias para rodar a API; `DATABASE_URL_TESTE` é obrigatória só para rodar os testes (veja a seção [Testes](#testes)); as demais têm valor padrão em `config.py`.

```ini
# Obrigatórias
DATABASE_URL=postgresql+psycopg://<usuario>:<senha>@localhost:5432/<nome_do_banco>
SECRET_KEY=<texto longo e aleatório, usado para assinar os tokens de login>

# Só para os testes: banco separado, com o nome terminando em _teste
DATABASE_URL_TESTE=postgresql+psycopg://<usuario>:<senha>@localhost:5432/diagnostico_motores_teste

# Opcionais (padrão entre parênteses)
# ALGORITHM=HS256
# ACCESS_TOKEN_EXPIRE_MINUTES=480
# MODELOS_DIR=<pasta com os arquivos dos modelos de IA>
# HF_HOME_IA=<pasta de cache do modelo CLIP>
# PRECARREGAR_IA=true        # carrega a IA ao ligar o servidor (padrão: false)
# LIMIAR_TEXTO=0.6
# LIMIAR_FOTO=0.5
# LIMIAR_TEXTO_SIM_MIN=0.15
# MAX_FOTOS_IA=8
```

Para gerar uma `SECRET_KEY`: `python -c "import secrets; print(secrets.token_urlsafe(48))"`.

### 3. Banco de dados

Crie um banco vazio no PostgreSQL (o nome é o que você colocou em `DATABASE_URL`) e aplique as migrações:

```bash
alembic upgrade head
```

### 4. Tipos de falha

```bash
python seed_dev.py
```

Cadastra os tipos de falha (Bobinagem/Estator, Rotor, Rolamento e Carcaça). O script só insere em tabelas vazias e pode ser rodado de novo sem duplicar nada.

> **Problema conhecido:** além dos tipos de falha, o script tenta criar duas evidências de exemplo para as ocorrências 1 e 2. Num banco novo, sem essas ocorrências, ele falha e **desfaz tudo, inclusive os tipos de falha**. Ver [Limitações](#limitações-conhecidas-do-mvp).

### 5. Primeiro administrador

```bash
python criar_admin.py
```

Pede nome, e-mail e senha pelo terminal (a senha é digitada sem aparecer na tela). Só o hash da senha vai para o banco. Os demais usuários (analistas) são criados depois pela tela **Usuários**, que só o admin vê.

### 6. Iniciar a API

```bash
uvicorn main:app
```

Para subir a API a partir da raiz do projeto, use `uvicorn --app-dir backend main:app`. O botão "Run Python File" do VS Code **não** inicia o servidor: o `main.py` só define a aplicação, então ele apenas carrega o arquivo e termina.

A API fica em `http://127.0.0.1:8000` e a documentação interativa em `http://127.0.0.1:8000/docs`. Durante o desenvolvimento dá para usar `uvicorn main:app --reload`; para demonstração, prefira sem `--reload`, porque cada recarga descarta a IA da memória.

---

## Frontend (interface)

```bash
cd frontend
npm install
npm run dev      # servidor de desenvolvimento em http://localhost:5173
npm run build    # checagem de tipos + build de produção em frontend/dist/
npm run lint     # ESLint
```

O endereço da API está fixo em `frontend/src/lib/api.ts` (`API_BASE_URL = "http://127.0.0.1:8000"`), e a API só aceita chamadas (CORS) de `http://localhost:5173` e `http://127.0.0.1:5173`.

---

## Modelos de IA

Os modelos **não estão no repositório**. A API procura, na pasta definida por `MODELOS_DIR` (padrão em `backend/config.py`), os arquivos:

| Arquivo | Conteúdo |
|---|---|
| `texto_tfidf.joblib` | Vetorizador TF-IDF e índice dos casos conhecidos (relato do técnico) |
| `foto_clip.joblib` | Classificadores das fotos (regressão logística sobre vetores CLIP) |
| `metadata.json` | Versões, contagens do treino, modelo CLIP usado e métricas de validação |

O modelo de imagem **CLIP** (`openai/clip-vit-base-patch32`, revisão registrada em `metadata.json`) é lido do cache do Hugging Face na pasta `HF_HOME_IA`. A API roda **offline**: nunca baixa nada e nenhuma foto ou relato sai da máquina. O cache precisa ser preenchido uma vez antes, por exemplo com `huggingface-cli download openai/clip-vit-base-patch32` tendo a variável `HF_HOME` apontando para essa pasta.

Os modelos são gerados por `backend/ml/treinar_modelos_v2.py`, que depende dos dados de `dados/` (fora do repositório).

**Se os modelos não existirem**, o sistema funciona normalmente sem a IA: ao pedir a análise, a API responde 503 e a tela mostra "IA indisponível neste servidor. Você pode seguir manualmente." O analista escolhe o tipo de falha e emite o laudo do mesmo jeito. Com `PRECARREGAR_IA=true`, a falha de carga só é registrada no log e não derruba o servidor.

A primeira análise depois de ligar o servidor carrega os modelos (dezenas de segundos). Com `PRECARREGAR_IA=true` essa carga acontece em segundo plano logo na inicialização.

---

## Testes

Os testes **nunca usam o banco de desenvolvimento**: rodam num banco separado, `diagnostico_motores_teste`, indicado pela variável `DATABASE_URL_TESTE` do `backend/.env` (modelo em `backend/.env.example`). O pytest se recusa a rodar se ela não existir, se apontar para o mesmo banco de `DATABASE_URL` ou se o nome do banco não terminar em `_teste`.

Crie o banco vazio uma única vez (o comando pede a senha do PostgreSQL); as tabelas são criadas sozinhas pelas migrações (`alembic upgrade head`) quando o pytest começa:

```bash
psql -U postgres -h localhost -c "CREATE DATABASE diagnostico_motores_teste;"
```

Depois, dentro de `backend/`, com o ambiente virtual ativado: `python -m pytest`. Cada teste ainda roda numa transação que é desfeita no final, os arquivos enviados vão para uma pasta temporária e os modelos de IA não são carregados (a inferência é simulada).

---

## Estrutura de pastas

```
diagnostico-motores/
├── backend/
│   ├── main.py              # rotas da API (FastAPI)
│   ├── models.py            # tabelas (SQLAlchemy)
│   ├── schemas.py           # validação de entrada e saída (Pydantic)
│   ├── security.py          # login, tokens JWT, senhas e perfis
│   ├── config.py            # configurações lidas do .env
│   ├── database.py          # conexão com o PostgreSQL
│   ├── laudo_pdf.py         # geração do PDF do laudo (ReportLab)
│   ├── seed_dev.py          # tipos de falha
│   ├── criar_admin.py       # cria o primeiro administrador
│   ├── alembic/             # migrações do banco
│   ├── ml/                  # inferência da IA (inferencia.py) e scripts de treino e experimentos
│   ├── tests/               # testes (pytest)
│   └── uploads/             # fotos enviadas e PDFs dos laudos (fora do git)
├── frontend/
│   └── src/
│       ├── components/      # telas (ocorrências, nova ocorrência, detalhe, histórico, dashboard, usuários)
│       └── lib/             # chamadas à API, sessão, tema e textos-base do laudo
├── notas-projeto/           # notas e diário de desenvolvimento (Obsidian)
├── triagem_pdfs.py, triagem_lote2.py, categorizar_rats.py   # triagem e categorização das RATs em PDF
└── lexico_*.json            # palavras-chave usadas na triagem e na categorização
```

---

## O que não está no repositório (e por quê)

| O quê | Por quê |
|---|---|
| `dados/` | RATs reais da empresa parceira (PDFs, relatos, fotos), datasets e relatórios dos experimentos. São dados de clientes |
| Modelos de IA (`*.joblib`, `*.parquet`, `*.csv` de `backend/ml/`) e a pasta de `MODELOS_DIR` | São derivados das fotos e relatos reais, então têm a mesma sensibilidade dos dados |
| `backend/uploads/` | Fotos e laudos enviados pelo sistema |
| `.env` | Senha do banco e chave de assinatura dos tokens |

Sem esses itens, o sistema roda completo, apenas sem a IA, e os scripts de treino e experimento não têm o que processar.

---

## Limitações conhecidas do MVP

- **A IA cobre só Bobinagem/Estator e Rolamento.** Rotor, Carcaça e outros tipos são sempre escolhidos pelo analista.
- **A validação da IA é limitada.** Os rótulos de treino vieram de regras de palavras-chave aplicadas aos laudos, não de conferência manual. A amostra de 150 RATs para rotulagem manual ainda não foi rotulada, e os limiares de sugestão (`LIMIAR_TEXTO`, `LIMIAR_FOTO`) ainda não foram calibrados com casos reais.
- **O texto-base do laudo é provisório.** Ele saiu do levantamento dos laudos antigos e ainda precisa ser validado pela empresa.
- **Não há implantação em produção.** O sistema roda localmente: endereço da API fixo no código, CORS só para `localhost`, arquivos gravados no disco local e sem HTTPS.
- **`seed_dev.py` falha num banco novo.** Ver o passo 4 da configuração do backend.
