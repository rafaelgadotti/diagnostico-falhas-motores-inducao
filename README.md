# Diagnóstico de Motores

Sistema web para registrar ocorrências de falha em motobombas, reunir as evidências (relato do técnico, foto da etiqueta e fotos da avaria) e emitir o laudo técnico de garantia em PDF. Uma IA local sugere um pré-diagnóstico a partir do relato e das fotos, comparando com casos já atendidos.

> **A IA é apoio, não decisão.** A sugestão pode estar errada e cobre só dois tipos de falha. Quem decide o tipo de falha e o parecer de garantia é sempre o analista; o sistema registra se ele concordou ou não com a sugestão.

Projeto de TCC / PAC extensionista, feito com uma empresa parceira. Repositório: `diagnostico-falhas-motores-inducao`.

```bash
git clone https://github.com/rafaelgadotti/diagnostico-falhas-motores-inducao.git
cd diagnostico-falhas-motores-inducao
```

---

## Requisitos

- **Python 3.12**
- **Node.js** (desenvolvido com a versão 24) e npm
- **PostgreSQL 17**
- **GPU NVIDIA com CUDA** (opcional): acelera a análise das fotos. Sem GPU, a IA roda na CPU, mais devagar (use o `requirements-cpu.txt`).

### Espaço em disco

| O quê | Tamanho aproximado |
|---|---|
| `backend/.venv` com `requirements.txt` (PyTorch com CUDA; só o download do torch tem ~2,4 GB) | 5,2 GB |
| `backend/.venv` com `requirements-cpu.txt` (PyTorch só para CPU) | 2,0 GB |
| `frontend/node_modules` | 260 MB |
| Cache do CLIP (só se for usar a IA) | 580 MB |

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

Escolha **um** dos dois arquivos de dependências:

```bash
# Com GPU NVIDIA (PyTorch para CUDA 12.1, que não está no índice padrão do PyPI):
pip install -r requirements.txt --extra-index-url https://download.pytorch.org/whl/cu121

# Sem GPU NVIDIA (PyTorch só para CPU, direto do PyPI):
pip install -r requirements-cpu.txt

# Nos dois casos, para os testes (pytest e httpx):
pip install -r requirements-dev.txt
```

Os dois arquivos são iguais, exceto pelas linhas do `torch` e do `torchvision` (um teste confere). Sem o `--extra-index-url`, o `requirements.txt` falha com `No matching distribution found for torch==2.5.1+cu121`. A variante para CPU foi testada no Windows; no Linux, o `torch` do PyPI já vem com suporte a CUDA (download maior).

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
# CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173   # endereços do frontend, separados por vírgula
# MODELOS_DIR=<pasta de outros modelos de IA>  # (backend/modelos_publicos, incluída no projeto)
# HF_HOME_IA=<pasta do cache do CLIP>        # (backend/modelos/hf_cache)
# PRECARREGAR_IA=true        # carrega a IA ao ligar o servidor (padrão: false)
# LIMIAR_TEXTO=0.6
# LIMIAR_FOTO=0.5
# LIMIAR_TEXTO_SIM_MIN=0.15
# MAX_FOTOS_IA=8
```

Para gerar uma `SECRET_KEY`: `python -c "import secrets; print(secrets.token_urlsafe(48))"`.

### 3. Banco de dados

Crie um banco vazio no PostgreSQL com o nome que você colocou em `DATABASE_URL` (o comando pede a senha do usuário `postgres`) e aplique as migrações:

```bash
psql -U postgres -h localhost -c "CREATE DATABASE diagnostico_motores;"
alembic upgrade head
```

Se o `psql` não for encontrado no Windows, ele fica em `C:\Program Files\PostgreSQL\17\bin\`; o banco também pode ser criado pelo pgAdmin.

### 4. Tipos de falha

```bash
python seed_dev.py
```

Cadastra os tipos de falha (Bobinagem/Estator, Rotor, Rolamento e Carcaça). O script só insere em tabelas vazias e pode ser rodado de novo sem duplicar nada.

### 5. Primeiro administrador

```bash
python criar_admin.py
```

Pede nome, e-mail e senha pelo terminal (a senha é digitada sem aparecer na tela). Só o hash da senha vai para o banco. Os demais usuários (analistas) são criados depois pela tela **Usuários**, que só o admin vê.

### 6. Dados de demonstração (opcional)

```bash
python seed_demo.py
```

Cria dados **100% fictícios** para ver o sistema funcionando: 4 motobombas, 5 ocorrências e 15 imagens desenhadas na hora (etiquetas e "fotos" com o aviso *IMAGEM FICTÍCIA*), gravadas em `backend/uploads/`. As ocorrências ficam em nome do primeiro administrador e não têm número de RAT. Por segurança, o script **só roda com a tabela de ocorrências vazia** e pede que você digite `DEMO` para confirmar. Os laudos não são criados: emita-os pela tela, para ver o fluxo completo.

### 7. Iniciar a API

```bash
uvicorn main:app
```

Para subir a API a partir da raiz do projeto, use `uvicorn --app-dir backend main:app`. O botão "Run Python File" do VS Code **não** inicia o servidor: o `main.py` só define a aplicação, então ele apenas carrega o arquivo e termina.

A API fica em `http://127.0.0.1:8000` e a documentação interativa em `http://127.0.0.1:8000/docs`. Para usar outra porta (ex.: `uvicorn main:app --port 8010`), ajuste também o `VITE_API_URL` do frontend. Durante o desenvolvimento dá para usar `uvicorn main:app --reload`; para demonstração, prefira sem `--reload`, porque cada recarga descarta a IA da memória.

---

## Frontend (interface)

```bash
cd frontend
npm install
npm run dev      # servidor de desenvolvimento em http://localhost:5173
npm run build    # checagem de tipos + build de produção em frontend/dist/
npm run lint     # ESLint
```

### Endereços e portas

| Variável | Onde | Padrão | Para quê |
|---|---|---|---|
| `VITE_API_URL` | `frontend/.env` (modelo em `frontend/.env.example`) | `http://localhost:8000` | Endereço da API que o frontend chama |
| `CORS_ORIGINS` | `backend/.env` (modelo em `backend/.env.example`) | `http://localhost:5173,http://127.0.0.1:5173` | Endereços do frontend que a API aceita, separados por vírgula |

Exemplo com a API na porta 8010 e o frontend na 5183: `VITE_API_URL=http://localhost:8010` no `frontend/.env`, `CORS_ORIGINS=http://localhost:5183` no `backend/.env`, e `npm run dev -- --port 5183`. O `VITE_API_URL` é lido quando o `npm run dev` começa (reinicie depois de mudar) ou no `npm run build`.

---

## Inteligência Artificial

O repositório inclui, em `backend/modelos_publicos/`, os modelos de IA prontos para uso: o de texto (`texto_tfidf.joblib`), o de fotos (`foto_clip.joblib`) e o `metadata.json`. O modelo de texto incluído é a **versão sem nomes de pessoas** no vocabulário. Sem `MODELOS_DIR` no `backend/.env`, a API usa essa pasta automaticamente.

O modelo de imagem CLIP não vem no repositório (cerca de 580 MB) e precisa ser baixado **uma vez**, com internet. Dentro de `backend/`, com o ambiente virtual ativado:

```bash
# Windows (PowerShell):
$env:HF_HOME = "modelos\hf_cache"
# Linux/macOS:
export HF_HOME=modelos/hf_cache

python -c "from huggingface_hub import hf_hub_download as d; r='bf8895cff1da285aa497db31204d14464adcaa7c'; [d('openai/clip-vit-base-patch32', f, revision=r) for f in ('config.json', 'model.safetensors')]; d('openai/clip-vit-base-patch32', 'preprocessor_config.json')"
```

**Como saber se a IA está ativa:** abra uma ocorrência que tenha relato ou fotos de avaria e clique em **Analisar com IA**. Com a IA ativa, a tela mostra as notas do relato e das fotos, os casos parecidos e, quando as duas fontes concordam, a sugestão de tipo de falha. Se aparecer "IA indisponível neste servidor", o CLIP não foi baixado (ou está em outra pasta); o resto do sistema continua funcionando normalmente.

O desempenho da IA é o descrito nos documentos do projeto. A IA é **apenas um apoio**: ela sugere, e a decisão final sobre o tipo de falha e a garantia é sempre do analista.

## Como testar a IA com os exemplos

A pasta [`exemplos_teste/`](exemplos_teste/) traz 6 casos prontos (relato fictício, etiqueta fictícia e fotos de avaria sem metadados). Para usar um caso: com a API, o frontend e o CLIP em funcionamento (seção anterior), entre como analista ou administrador, cadastre uma **nova ocorrência** com o código e a OP do `dados.txt` da pasta do caso, cole o `relato.txt`, anexe a `etiqueta.png` e as fotos `avaria_N.jpg` e clique em **Analisar com IA**. O passo a passo está em [exemplos_teste/README.md](exemplos_teste/README.md) e o resumo dos casos em [exemplos_teste/INDICE.md](exemplos_teste/INDICE.md). Um resultado diferente do esperado não é defeito: a IA é apenas um apoio, e a decisão final é do analista.

## Modelos de IA

O modelo de texto sem nomes de pessoas e o modelo de fotos **estão incluídos** em `backend/modelos_publicos/` (veja [Inteligência Artificial](#inteligência-artificial)); o CLIP é baixado pelo comando do README. **Sem o CLIP, a IA fica indisponível e o resto do sistema funciona normalmente** (veja abaixo).

A API procura, na pasta `MODELOS_DIR` (padrão: `backend/modelos_publicos/`, incluída no projeto; `MODELOS_DIR` serve para apontar para outros modelos), os arquivos:

| Arquivo | Conteúdo |
|---|---|
| `texto_tfidf.joblib` | Vetorizador TF-IDF e índice dos casos conhecidos (relato do técnico) |
| `foto_clip.joblib` | Classificadores das fotos (regressão logística sobre vetores CLIP) |
| `metadata.json` | Versões, contagens do treino, modelo CLIP usado e métricas de validação |

Se os modelos estiverem em outra pasta, aponte para ela no `backend/.env`, por exemplo:

```ini
MODELOS_DIR=D:\pasta\dos\modelos
HF_HOME_IA=D:\pasta\do\cache_do_clip
```

O modelo de imagem **CLIP** (`openai/clip-vit-base-patch32`) é lido do cache do Hugging Face na pasta `HF_HOME_IA` (padrão: `backend/modelos/hf_cache/`). A API roda **offline**: nunca baixa nada e nenhuma foto ou relato sai da máquina. O cache precisa ser preenchido **uma vez**, com internet: dentro de `backend/`, com o ambiente virtual ativado, rode (cerca de 580 MB; menos de um minuto numa conexão rápida):

```bash
# Windows (PowerShell):
$env:HF_HOME = "modelos\hf_cache"
# Linux/macOS:
export HF_HOME=modelos/hf_cache

python -c "from huggingface_hub import hf_hub_download as d; r='bf8895cff1da285aa497db31204d14464adcaa7c'; [d('openai/clip-vit-base-patch32', f, revision=r) for f in ('config.json', 'model.safetensors')]; d('openai/clip-vit-base-patch32', 'preprocessor_config.json')"
```

São três arquivos: os pesos (`model.safetensors`) e a configuração do modelo na revisão `bf8895cf…` (a registrada em `metadata.json`), e o `preprocessor_config.json` da revisão principal. **Não** use `huggingface-cli download openai/clip-vit-base-patch32` sem a revisão: ele baixa ~1,8 GB da revisão principal, sem o `model.safetensors` que a API exige, e a IA continua indisponível. No Windows, os avisos sobre *symlinks* e *hf_xet* podem ser ignorados. Se o `HF_HOME` usado no download não for o padrão, ponha a mesma pasta em `HF_HOME_IA`.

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
diagnostico-falhas-motores-inducao/
├── backend/
│   ├── main.py              # rotas da API (FastAPI)
│   ├── models.py            # tabelas (SQLAlchemy)
│   ├── schemas.py           # validação de entrada e saída (Pydantic)
│   ├── security.py          # login, tokens JWT, senhas e perfis
│   ├── config.py            # configurações lidas do .env
│   ├── database.py          # conexão com o PostgreSQL
│   ├── laudo_pdf.py         # geração do PDF do laudo (ReportLab)
│   ├── seed_dev.py          # tipos de falha
│   ├── seed_demo.py         # dados fictícios de demonstração (só em banco sem ocorrências)
│   ├── criar_admin.py       # cria o primeiro administrador
│   ├── requirements.txt     # dependências com PyTorch para CUDA (requirements-cpu.txt: sem GPU)
│   ├── alembic/             # migrações do banco
│   ├── ml/                  # inferência da IA (inferencia.py) e scripts de treino e experimentos
│   ├── modelos_publicos/    # modelos de IA incluídos: texto sem nomes de pessoas e fotos
│   ├── modelos/             # cache do CLIP baixado pelo comando do README (fora do git)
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
| Outros modelos de IA (`backend/modelos/`, `*.joblib`, `*.parquet`, `*.csv` de `backend/ml/`) e o cache do CLIP | São derivados das fotos e relatos reais, então têm a mesma sensibilidade dos dados. O modelo de texto sem nomes de pessoas e o de fotos estão incluídos em `backend/modelos_publicos/`; o CLIP é baixado pelo comando do README (veja [Inteligência Artificial](#inteligência-artificial)) |
| `backend/uploads/` | Fotos e laudos enviados pelo sistema |
| `.env` | Senha do banco e chave de assinatura dos tokens |

Sem esses itens, o sistema roda completo (use o `seed_demo.py` para ter dados fictícios na tela); a análise de IA usa os modelos públicos incluídos em `backend/modelos_publicos/` e depende do download do CLIP descrito acima, e os scripts de treino e experimento não têm o que processar.

---

## Limitações conhecidas do MVP

- **A IA cobre só Bobinagem/Estator e Rolamento.** Rotor, Carcaça e outros tipos são sempre escolhidos pelo analista.
- **A validação da IA é limitada.** Os rótulos de treino vieram de regras de palavras-chave aplicadas aos laudos, não de conferência manual. A amostra de 150 RATs para rotulagem manual ainda não foi rotulada, e os limiares de sugestão (`LIMIAR_TEXTO`, `LIMIAR_FOTO`) ainda não foram calibrados com casos reais.
- **O texto-base do laudo é provisório.** Ele saiu do levantamento dos laudos antigos e ainda precisa ser validado pela empresa.
- **Não há implantação em produção.** O sistema roda localmente: arquivos gravados no disco local e sem HTTPS (endereço da API e CORS são configuráveis, veja [Endereços e portas](#endereços-e-portas)).
- **A IA depende do CLIP, que é baixado à parte.** O modelo de texto sem nomes de pessoas e o de fotos estão incluídos em `backend/modelos_publicos/`; o CLIP é baixado pelo comando do README. Sem ele, a análise responde "IA indisponível" e tudo é feito manualmente.
