# Arquitetura

Visão técnica do sistema. Para instalar e rodar, veja o [README](../README.md).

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

### Análise por IA

**O que acontece quando o analista clica em "Analisar com IA":**

```mermaid
sequenceDiagram
  actor A as Analista
  participant UI as Frontend
  participant API as API (FastAPI)
  participant IA as Módulo de IA
  participant DB as PostgreSQL
  A->>UI: clica em "Analisar com IA"
  UI->>API: solicita a análise da ocorrência
  API->>DB: lê o relato e as fotos
  API->>IA: texto + fotos
  IA-->>API: notas por tipo, casos parecidos e pré-seleção
  API->>DB: grava o pré-diagnóstico
  API-->>UI: resultado
  UI-->>A: mostra notas, casos parecidos e sugestão
  A->>UI: escolhe tipo de falha, parecer e desfecho
  UI->>API: emite o laudo
  API->>DB: grava o laudo e o log (concordou ou discordou da IA)
```

### Modelo de dados

Versão simplificada: mostra as tabelas e as relações principais (a tabela `casos_historicos`, que o sistema não usa hoje, ficou de fora). Uma motobomba é identificada pelo código, e a tabela `motores` guarda uma linha por par código + OP.


```mermaid
erDiagram
  usuarios ||--o{ ocorrencias : "registra"
  usuarios ||--o{ laudos : "analista"
  usuarios ||--o{ logs_auditoria : "ação"
  motores ||--o{ ocorrencias : "possui"
  ocorrencias ||--o{ evidencias : "fotos"
  ocorrencias ||--o{ pre_diagnosticos : "sugestão da IA"
  ocorrencias ||--o{ laudos : "gera"
  ocorrencias |o--o{ logs_auditoria : "histórico"
  tipos_falha ||--o{ pre_diagnosticos : "classifica"
  tipos_falha ||--o{ laudos : "tipo principal"
  laudos ||--o{ laudo_tipos_adicionais : "tipos extras"
  tipos_falha ||--o{ laudo_tipos_adicionais : "tipo"
```
