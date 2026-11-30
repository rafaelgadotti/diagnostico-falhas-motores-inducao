<div align="center">

# Diagnóstico de Falhas em Motores de Indução
### Baseado em Análise Multimodal

**Sistema web de pré-diagnóstico de falhas em motores de indução (estudo de caso: motobombas), que combina o relato escrito com as fotos da avaria para apoiar o analista, sempre com a decisão final nas mãos de uma pessoa.**

![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)
![React](https://img.shields.io/badge/React-20232A?logo=react&logoColor=61DAFB)
![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)
![Tailwind CSS](https://img.shields.io/badge/Tailwind_CSS-06B6D4?logo=tailwindcss&logoColor=white)
![scikit-learn](https://img.shields.io/badge/scikit--learn-F7931E?logo=scikitlearn&logoColor=white)
![Testes](https://img.shields.io/badge/testes-128_passando-brightgreen)

[🎬 Vídeo](#-demonstração-em-vídeo) · [🚀 Como rodar](#-como-rodar) · [🧪 Testar a IA](#-testando-a-ia-com-os-exemplos) · [📚 Documentação](#-documentação) · [🔗 Todos os links](https://linktr.ee/rafael.gadotti)

</div>

> Projeto de portfólio do curso de **Engenharia de Software** do **Centro Universitário Católica de Santa Catarina**, com a **FAMAC Indústria de Máquinas** como estudo de caso.
> **Autor:** Rafael Gadotti · **Contato:** rafael.gadotti@catolicasc.edu.br

---

## 🎬 Demonstração em vídeo

Vídeo de cerca de 8 minutos com o sistema em uso: cadastro da ocorrência, análise por IA (com e sem sugestão), decisão do analista, laudo em PDF, histórico e relatórios. Serve de apoio para quem não conseguir rodar o sistema no próprio computador.

[![Assista à demonstração no YouTube](https://img.youtube.com/vi/yQ0mhDYlp8U/hqdefault.jpg)](https://youtu.be/yQ0mhDYlp8U)

▶️ **[Assistir no YouTube](https://youtu.be/yQ0mhDYlp8U)**

---

## 📑 Sumário

1. [Demonstração em vídeo](#-demonstração-em-vídeo)
2. [O problema](#-o-problema)
3. [A solução](#-a-solução)
4. [Funcionalidades](#-funcionalidades)
5. [Como o sistema funciona no dia a dia](#-como-o-sistema-funciona-no-dia-a-dia)
6. [Como a IA funciona](#-como-a-ia-funciona)
7. [Arquitetura](#-arquitetura)
8. [Tecnologias](#-tecnologias)
9. [Como rodar](#-como-rodar)
10. [Problemas comuns na instalação](#-problemas-comuns-na-instalação)
11. [Testando a IA com os exemplos](#-testando-a-ia-com-os-exemplos)
12. [Testes automatizados](#-testes-automatizados)
13. [Limitações conhecidas](#-limitações-conhecidas)
14. [Documentação](#-documentação)
15. [Estrutura do repositório](#-estrutura-do-repositório)
16. [Próximos passos](#-próximos-passos)
17. [Uso, dados e licença](#-uso-dados-e-licença)
18. [Referências](#-referências)

---

## 🔧 O problema

Motores de indução são o coração de bombas, compressores e máquinas industriais. Quando um deles volta com defeito, alguém precisa descobrir **qual foi a causa da falha** (por exemplo, problema no bobinado do estator ou no rolamento) para decidir se a **garantia procede**.

No estudo de caso deste projeto, a FAMAC Indústria de Máquinas, essa análise era manual: o relato do técnico, as fotos e o registro do atendimento (a **RAT**) ficavam espalhados, a conclusão dependia da experiência de quem analisava, e casos parecidos já resolvidos eram difíceis de encontrar.

## 💡 A solução

Um sistema web em que o **analista** registra a ocorrência (relato + fotos da avaria e da etiqueta) e pode pedir uma **sugestão da IA**, que mostra também **casos parecidos** do histórico usado no treino. O analista confirma ou corrige, escolhe o parecer de garantia (procedente ou improcedente) e o sistema emite o **laudo técnico**. Quando a garantia é improcedente, o laudo sai em **PDF**.

A IA **não decide sozinha**. Ela apoia a análise, e a decisão é sempre do analista (*Human-in-the-Loop*).

```mermaid
flowchart LR
  A["Analista registra<br/>relato + fotos"] --> B["API valida<br/>e guarda"]
  B --> C["IA analisa<br/>foto + texto (opcional)"]
  C --> D{"Analista<br/>decide"}
  D -->|"Concorda com a IA"| E["Laudo LD-AAAA-NNNN"]
  D -->|"Discorda"| F["Analista define<br/>o tipo de falha"]
  F --> E
  E --> G["PDF (garantia improcedente)"]
```

## ✅ Funcionalidades

| Área | O que faz |
|---|---|
| **Ocorrências** | Cadastro com código da motobomba, OP, RAT (opcional), relato e fotos (avaria e etiqueta), com aviso de motobomba já cadastrada |
| **Análise com IA** | Notas por tipo de falha para a foto e para o texto, casos parecidos do histórico de treino e uma pré-seleção quando as duas fontes concordam |
| **Decisão do analista** | Escolhe o(s) tipo(s) de falha, o parecer (procedente ou improcedente), o desfecho e a conclusão; o sistema registra se ele concordou ou discordou da IA |
| **Laudo** | Numeração `LD-AAAA-NNNN`; o PDF é gerado quando a garantia é improcedente |
| **Histórico e Relatórios** | Consulta de laudos e visão consolidada, incluindo a taxa de concordância com a IA |
| **Motobombas** | Cada motobomba é identificada pelo código (`NNNN.NNNN`) e pode ter várias OPs (unidades) |
| **Usuários e perfis** | **Administrador:** tudo, inclusive usuários. **Analista:** cadastra, roda a IA e decide. **Técnico:** apenas consulta |

A IA cobre **dois tipos de falha: Bobinagem/Estator e Rolamento**. Os demais tipos (por exemplo, carcaça e rotor) são registrados normalmente, mas decididos pelo analista, sem sugestão da IA.

## 🔄 Como o sistema funciona no dia a dia

1. **Cadastro.** O analista (ou o administrador) abre **Nova ocorrência**, informa o código da motobomba (`NNNN.NNNN`) e a OP e clica em **Verificar motobomba**: o sistema avisa se ela já existe e se tem ocorrências anteriores. Depois preenche cliente, RAT (opcional) e relato, e anexa a foto da etiqueta e as fotos da avaria (JPEG, PNG ou WebP, até 10 MB cada).
2. **Análise.** Na ocorrência, o botão **Analisar com IA** mostra a nota do relato e a das fotos para cada tipo de falha, os casos parecidos e, se as duas fontes concordarem, uma pré-seleção. A análise pode ser refeita com **Analisar novamente**.
3. **Andamento.** A ocorrência passa por **Aberta → Em análise → Concluída**. Ela entra em análise pelo botão **Assumir análise** (ou automaticamente quando o analista roda a IA ou começa a decisão). Se faltar informação, o analista clica em **Aguardar informação** e, quando ela chegar, em **Retomar análise**.
4. **Decisão.** O analista escolhe um ou mais tipos de falha, o parecer de garantia (**procedente** ou **improcedente**), o desfecho (devolução, reembolso, conserto interno, encaminhado ao fabricante, cortesia ou outro) e escreve a conclusão. O sistema registra se ele **concordou ou discordou** da IA.
5. **Laudo.** Ao concluir, o sistema numera o laudo (`LD-AAAA-NNNN`). Se a garantia for **improcedente**, gera o **PDF** com os dados, o parecer e até 3 fotos. Se for **procedente**, só a decisão fica registrada, sem PDF.
6. **Consulta.** **Histórico** busca laudos por número, código ou OP; **Motobombas** mostra as ocorrências de cada código; **Relatórios** resume status, tipos de falha, concordância com a IA e as motobombas que mais reincidem.

Toda ação importante (cadastro, mudança de status, análise, laudo, exclusão) fica registrada na tabela de **auditoria**. Só o administrador pode excluir uma ocorrência, e só se ela ainda não tiver laudo.

## 🧠 Como a IA funciona

A análise combina duas fontes de informação, que "opinam" separadamente. Depois, uma regra simples junta as duas.

| Fonte | Técnica | O que entrega |
|---|---|---|
| **Foto** | **CLIP** (modelo de visão e linguagem, usado congelado) extrai um vetor de 512 números de cada foto, e uma **regressão logística** transforma esse vetor em uma nota por tipo de falha | Nota de 0 a 1 para Bobinagem/Estator e para Rolamento |
| **Texto** | **TF-IDF** transforma o relato em números, e um **kNN** (k = 5) busca os relatos mais parecidos já registrados | Nota por tipo e **os 5 casos parecidos** com a similaridade de cada um |

> A parte de texto é uma **busca de casos semelhantes**, não um classificador validado. Ela serve para o analista ver "o que já aconteceu em casos parecidos".

**Fusão tardia:** o sistema só **pré-seleciona** um tipo de falha quando o texto e a foto concordam, com nota do texto ≥ 0,6 e nota da foto ≥ 0,5 para o mesmo tipo. Os limiares são provisórios. Sem concordância, a decisão fica inteiramente com o analista.

```mermaid
flowchart TD
  T["Texto: nota por tipo"] --> Q{"Texto ≥ 0,6<br/>e foto ≥ 0,5<br/>para o mesmo tipo?"}
  F["Foto: nota por tipo"] --> Q
  Q -->|Sim| S["Pré-seleciona o tipo<br/>o analista confirma"]
  Q -->|Não| N["Sem pré-seleção<br/>o analista decide"]
```

A IA é **opcional**: sem os modelos, a API responde "IA indisponível" (HTTP 503) e todo o fluxo manual continua funcionando.

> Métricas, limitações e decisões do modelo em [`docs/inteligencia-artificial.md`](docs/inteligencia-artificial.md).

## 🏗 Arquitetura

O frontend conversa com uma API REST, que usa o banco de dados, gera os laudos e executa a IA no mesmo processo.

```mermaid
flowchart TB
  subgraph Cliente
    UI["Frontend<br/>React + Vite + Tailwind"]
  end
  subgraph Servidor
    API["API REST<br/>FastAPI"]
    DB[("PostgreSQL")]
    FS[("Arquivos enviados<br/>uploads/")]
    PDF["Gerador de laudo<br/>ReportLab"]
    subgraph IA["Módulo de IA (opcional)"]
      CLIP["Foto: CLIP +<br/>regressão logística"]
      TXT["Texto: TF-IDF + kNN"]
      FUS["Fusão tardia"]
    end
    MOD[("backend/modelos_publicos/<br/>+ cache do CLIP")]
  end
  UI <-->|"HTTP / JSON"| API
  API <--> DB
  API <--> FS
  API --> PDF
  API --> IA
  CLIP --- MOD
  TXT --- MOD
  CLIP --> FUS
  TXT --> FUS
```

> Fluxo detalhado da análise por IA, modelo de dados e decisões de arquitetura em [`docs/arquitetura.md`](docs/arquitetura.md).

## 🛠 Tecnologias

| Camada | Tecnologias | Por quê |
|---|---|---|
| **Backend** | Python, FastAPI, SQLAlchemy 2, Alembic, Pydantic | API rápida, tipada e com documentação automática; migrações versionam o banco |
| **Banco de dados** | PostgreSQL 17 | Banco relacional robusto e gratuito |
| **Frontend** | React 19, Vite, TypeScript, Tailwind CSS v4, shadcn/ui | Interface moderna, componentes acessíveis e build rápido |
| **IA** | CLIP (ViT-B/32), scikit-learn, PyTorch (CPU) | Reaproveita um modelo pré-treinado; roda em computador comum, sem placa de vídeo |
| **Laudos** | ReportLab | Geração do PDF direto do Python |
| **Qualidade** | pytest, httpx, Ruff, ESLint | Testes automatizados e padronização do código |

## 🚀 Como rodar

> O sistema roda **localmente**. Os comandos abaixo são para **Windows (PowerShell)**. No Linux e no macOS, troque `.venv\Scripts\activate` por `source .venv/bin/activate`.

### 1. Pré-requisitos

- [Git](https://git-scm.com/)
- [Python 3.12](https://www.python.org/downloads/)
- [Node.js](https://nodejs.org/) 20.19 ou mais recente (o projeto foi desenvolvido com a versão 24)
- [PostgreSQL 17](https://www.postgresql.org/)
- Cerca de **3 GB de espaço livre** (dependências e o modelo CLIP)

### 2. Baixar o projeto

```powershell
git clone https://github.com/rafaelgadotti/diagnostico-falhas-motores-inducao.git
cd diagnostico-falhas-motores-inducao
```

### 3. Criar o banco de dados

No `psql` (ou no pgAdmin):

```sql
CREATE DATABASE diagnostico_motores;
CREATE DATABASE diagnostico_motores_teste;  -- usado só pelos testes
```

### 4. Configurar o backend

```powershell
cd backend
copy .env.example .env
```

Abra o `backend\.env` e preencha, no mínimo, `DATABASE_URL`, `DATABASE_URL_TESTE` e `SECRET_KEY`. O arquivo `.env.example` explica cada variável. **Nunca envie o `.env` ao GitHub**: ele já está no `.gitignore`.

```powershell
python -m venv .venv
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass   # só para esta janela; o Windows costuma bloquear o activate
.venv\Scripts\activate
pip install -r requirements-cpu.txt   # com placa de vídeo NVIDIA, use requirements.txt
pip install -r requirements-dev.txt   # só para rodar os testes
alembic upgrade head
python seed_dev.py      # cadastra os 4 tipos de falha
python criar_admin.py   # pergunta nome, e-mail e senha do administrador
python seed_demo.py     # opcional: digite DEMO para confirmar
```

O `seed_demo.py` cria motobombas e ocorrências **fictícias** para você ter o que ver na tela. Ele só roda se ainda não houver ocorrências.

### 5. Baixar o modelo CLIP (cerca de 580 MB)

O CLIP não cabe no Git. Ele é baixado **uma vez** do Hugging Face:

Ainda na pasta `backend`, com o ambiente virtual ativado:

```powershell
$env:HF_HOME = "modelos\hf_cache"
python -c "from huggingface_hub import hf_hub_download as d; r='bf8895cff1da285aa497db31204d14464adcaa7c'; [d('openai/clip-vit-base-patch32', f, revision=r) for f in ('config.json', 'model.safetensors')]; d('openai/clip-vit-base-patch32', 'preprocessor_config.json')"
```

> Sem esse passo, o sistema funciona normalmente, mas a análise com IA responde "IA indisponível".
> Depois do download, a IA roda **100% offline**: nenhum relato ou foto sai do seu computador.

### 6. Iniciar a API

```powershell
python -m uvicorn main:app
```

A API fica em `http://127.0.0.1:8000`, e a documentação interativa em `http://localhost:8000/docs`. A **primeira** análise com IA leva de 15 a 25 segundos, porque carrega os modelos. As seguintes levam menos de 1 segundo.

### 7. Iniciar o frontend

Em **outro terminal**, na pasta do projeto:

```powershell
cd frontend
npm install
copy .env.example .env
npm run dev
```

Abra o endereço mostrado no terminal (por padrão, `http://localhost:5173`) e entre com o administrador criado no passo 4.

## 🩺 Problemas comuns na instalação

| Sintoma | Causa provável e solução |
|---|---|
| `npm` ou `activate` "não pode ser carregado" no PowerShell | O Windows bloqueia scripts. Rode `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` na mesma janela (vale só para ela). |
| `psql` não é reconhecido | O PostgreSQL não está no PATH. Use o caminho completo, por exemplo `& "C:\Program Files\PostgreSQL\17\bin\psql.exe" -U postgres`, ou crie os bancos pelo pgAdmin. |
| `alembic upgrade head` falha com erro de conexão | Confira usuário, senha e nome do banco no `DATABASE_URL` do `backend\.env` e se o serviço do PostgreSQL está ligado. |
| A análise com IA responde "IA indisponível" | O CLIP não foi baixado (passo 5) ou foi baixado com outro `HF_HOME`. Repita o comando do passo 5 na pasta `backend`. |
| A tela abre, mas o login demora ou falha | Use `http://127.0.0.1` em vez de `localhost` e confirme que a API está rodando (passo 6). |
| O comando `python` não existe ou usa outra versão | Reinstale o Python 3.12 marcando **Add python.exe to PATH**. |

## 🧪 Testes automatizados

```powershell
cd backend
python -m pytest        # 128 testes, usando o banco de teste (DATABASE_URL_TESTE)

cd ..\frontend
npm run lint
npm run build
```

Os testes **nunca tocam no banco real**: a configuração recusa rodar se `DATABASE_URL_TESTE` for igual ao banco de uso ou se o nome do banco não terminar em `_teste`. Mais detalhes em [`docs/testes-e-qualidade.md`](docs/testes-e-qualidade.md).

## 🧪 Testando a IA com os exemplos

Em [`exemplos_teste/`](exemplos_teste/) há **6 casos prontos**, com relato fictício, etiqueta fictícia e fotos reais de avaria (recortadas, sem metadados e usadas com autorização da empresa parceira). Os identificadores (código, OP, RAT e cliente) são **fictícios**, e os casos ficam **fora do conjunto de treino**.

**Como testar, passo a passo**

1. Entre no sistema e abra **Nova ocorrência**.
2. Preencha código da motobomba, OP, cliente e RAT com os dados do `dados.txt` do caso, e cole o texto do `relato.txt` no campo de relato.
3. Use o botão **Verificar motobomba** para conferir se o código e a OP já existem.
4. Anexe `etiqueta.png` como **foto da etiqueta** e as `avaria_N.jpg` como **fotos da avaria**.
5. Salve, abra a ocorrência e clique em **Analisar com IA**.

> Os "casos parecidos" que a IA mostra vêm do histórico usado no treino do modelo, e não das ocorrências que você cadastra.

| Caso | Tipo esperado | O que a IA mostra (modelo público) |
|---|---|---|
| `caso_01_estator_queimado` | Bobinagem/Estator | Bobinagem/Estator, nota ≈ 0,99 |
| `caso_02_estator_enrolamento` | Bobinagem/Estator | Bobinagem/Estator, nota ≈ 0,99 |
| `caso_03_estator_superaquecido` | Bobinagem/Estator | Bobinagem/Estator, nota ≈ 1,00 |
| `caso_04_rolamento_enferrujado` | Rolamento | Rolamento, nota ≈ 0,92 |
| `caso_05_selo_e_estator_misto` | Misto | Dois tipos: Bobinagem/Estator ≈ 0,81 e Rolamento ≈ 0,71 |
| `caso_06_carcaca_quebrada` | Carcaça | A IA sugere Bobinagem/Estator (≈ 0,85), o que **está errado**. Carcaça está fora do alcance da IA, e o analista corrige |

> O caso 06 é proposital: mostra uma **limitação conhecida** e o motivo de a decisão final ser humana. Um resultado diferente do esperado em um caso não é defeito do sistema.

## 📌 Limitações conhecidas

**Da IA**
- Cobre **dois tipos de falha** (Bobinagem/Estator e Rolamento). Os demais (por exemplo, carcaça e rotor) são decididos pelo analista, e em casos desses tipos a IA pode sugerir algo errado (veja o caso 06 dos exemplos).
- Os rótulos de treino vieram de **regras de palavras-chave**, sem conferência manual por especialista. As métricas medem concordância com essas regras, não uma taxa de acerto.
- Os limiares de fusão (0,6 e 0,5) são **provisórios**, e o modelo foi treinado com dados de uma única empresa.
- Os "casos parecidos" vêm do histórico de treino e mostram só o número da RAT e a similaridade; eles não incluem as ocorrências cadastradas no sistema.

**Do sistema**
- Roda **localmente**, sem HTTPS e sem implantação em nuvem.
- Não há recuperação de senha: o administrador cria os usuários e pode desativá-los.
- As listas são paginadas no navegador (10 itens por página); ao abrir um item e voltar, a lista retorna para a primeira página.
- O frontend não tem testes automatizados (é conferido por lint e build).

**Dos scripts de pesquisa**
- Os scripts de preparação, treino e validação (em `backend/ml/` e na raiz) dependem de dados reais que **não estão no repositório** e de caminhos do computador do autor (`D:/diagnostico-motores-dados`). Eles documentam como os modelos foram construídos, mas não rodam sem esses dados. O sistema em si usa apenas `backend/ml/inferencia.py` e `backend/ml/pre_texto.py`.

Detalhes em [`docs/inteligencia-artificial.md`](docs/inteligencia-artificial.md).

## 📚 Documentação

| Documento | Conteúdo |
|---|---|
| [`docs/arquitetura.md`](docs/arquitetura.md) | Componentes, fluxo da análise por IA e modelo de dados |
| [`docs/inteligencia-artificial.md`](docs/inteligencia-artificial.md) | Resultados (AUC) e limitações dos modelos |
| [`docs/decisoes-tecnicas.md`](docs/decisoes-tecnicas.md) | Decisões de projeto, privacidade e dados |
| [`docs/testes-e-qualidade.md`](docs/testes-e-qualidade.md) | Testes automatizados, padronização e observabilidade |
| [`CONTRIBUTING.md`](CONTRIBUTING.md) | Como contribuir |


## 🗂 Estrutura do repositório

```text
.
├── backend/
│   ├── main.py                 # rotas da API (FastAPI)
│   ├── models.py               # tabelas do banco (SQLAlchemy)
│   ├── schemas.py              # validação de entrada e saída (Pydantic)
│   ├── security.py             # senha, token e perfis
│   ├── config.py               # variáveis do .env
│   ├── database.py             # conexão com o PostgreSQL
│   ├── laudo_pdf.py            # geração do laudo em PDF (ReportLab)
│   ├── ml/                     # IA: inferencia.py e pre_texto.py (usados pelo sistema) e scripts de pesquisa (offline)
│   ├── modelos_publicos/       # modelos de IA incluídos no repositório
│   ├── alembic/versions/       # migrações do banco
│   ├── tests/                  # testes automatizados (pytest)
│   ├── seed_dev.py             # tipos de falha
│   ├── seed_demo.py            # dados fictícios de demonstração
│   ├── criar_admin.py          # cria o administrador
│   └── .env.example            # modelo de configuração
├── frontend/
│   ├── src/components/         # telas (React)
│   ├── src/lib/                # chamadas à API, sessão e regras
│   └── .env.example
├── docs/                       # arquitetura, IA, decisões técnicas e testes
├── exemplos_teste/             # 6 casos fictícios para testar a IA
├── triagem_pdfs.py             # pesquisa: triagem dos relatórios (RATs) usados no treino
├── triagem_lote2.py            # pesquisa: triagem do segundo lote de RATs
├── categorizar_rats.py         # pesquisa: rótulos por palavras-chave
├── lexico_*.json               # pesquisa: palavras-chave usadas nos rótulos
├── CONTRIBUTING.md             # como contribuir
└── README.md
```

## 🔭 Próximos passos

- Ter um **conjunto de referência conferido por um especialista** para medir a IA de verdade.
- Mostrar um **aviso quando a similaridade com os casos parecidos for baixa**.
- Incluir **novos tipos de falha** na IA (por exemplo, selo mecânico).
- Adicionar **testes automatizados no frontend**.
- Preparar **deploy em nuvem**, com integração e entrega contínuas.

## 📄 Uso, dados e licença

Projeto acadêmico, sem licença de código aberto definida. As fotos de avaria dos exemplos e os modelos públicos foram derivados de dados da empresa parceira e são usados **com autorização**. Os modelos públicos não guardam relatos nem nomes de pessoas (o de texto guarda números de RAT e contagem de palavras). Dados de clientes, relatos originais, o banco real e os arquivos `.env` **não** fazem parte do repositório.

## 📖 Referências

- Baltrušaitis, T., Ahuja, C., Morency, L.-P. **Multimodal Machine Learning: A Survey and Taxonomy.** *IEEE Transactions on Pattern Analysis and Machine Intelligence*, 41(2), 2019.
- Radford, A. et al. **Learning Transferable Visual Models From Natural Language Supervision** (CLIP). *ICML*, 2021.
- Pedregosa, F. et al. **Scikit-learn: Machine Learning in Python.** *Journal of Machine Learning Research*, 12, 2011.
- FastAPI. Documentação oficial: <https://fastapi.tiangolo.com/>
- React. Documentação oficial: <https://react.dev/>

---

<div align="center">

Desenvolvido por **Rafael Gadotti** · Engenharia de Software · Católica SC, com a **FAMAC** como estudo de caso

</div>
