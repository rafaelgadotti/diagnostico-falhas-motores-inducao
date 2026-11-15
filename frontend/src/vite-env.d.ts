/// <reference types="vite/client" />

interface ImportMetaEnv {
  /** Endereço da API (padrão: http://localhost:8000). Ver frontend/.env.example. */
  readonly VITE_API_URL?: string
}

interface ImportMeta {
  readonly env: ImportMetaEnv
}
