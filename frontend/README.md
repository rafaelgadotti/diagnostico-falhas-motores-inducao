# Frontend

Interface web do sistema de pré-diagnóstico de falhas em motobombas, feita com **React 19**, **Vite**, **TypeScript**, **Tailwind CSS v4** e **shadcn/ui**.

A instalação completa (banco, API e frontend) está no [README principal](../README.md#-como-rodar).

## Comandos

```powershell
npm install          # instala as dependências (uma vez)
copy .env.example .env   # opcional: só se a API rodar em outro endereço
npm run dev          # abre em http://localhost:5173
npm run lint         # confere o padrão do código
npm run build        # gera a versão de produção em dist/
```

A API precisa estar rodando (`python -m uvicorn main:app` na pasta `backend`). O endereço dela vem de `VITE_API_URL` (padrão: `http://127.0.0.1:8000`).

## Organização

| Pasta | Conteúdo |
|---|---|
| `src/components/` | Telas (login, ocorrências, detalhe com análise por IA, laudo, motobombas, histórico, relatórios, usuários, configurações) |
| `src/components/ui/` | Componentes base do shadcn/ui (botão, tabela, diálogo etc.) |
| `src/lib/` | Chamadas à API, sessão (token), perfis, paginação, tema e regras de exibição |
