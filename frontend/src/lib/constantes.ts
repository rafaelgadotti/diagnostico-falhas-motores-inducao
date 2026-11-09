// Valores usados em mais de uma tela. Os que também existem no backend precisam mudar junto
// (o comentário de cada um diz onde fica o par).

// Ocorrência sem atualização há mais de N dias ganha destaque.
// Backend: DIAS_SEM_ATUALIZACAO em backend/main.py (card "Sem atualização" dos Relatórios).
export const DIAS_SEM_ATUALIZACAO = 5

// Mínimo de caracteres do relato no cadastro.
// Backend: MIN_CARACTERES_RELATO em backend/ml/inferencia.py (abaixo disso a IA ignora o relato).
export const MIN_CARACTERES_RELATO = 10

// Tamanho máximo de cada foto enviada.
// Backend: TAMANHO_MAXIMO_EVIDENCIA em backend/main.py (o servidor recusa acima disso).
export const TAMANHO_MAXIMO_MB = 10
export const TAMANHO_MAXIMO_BYTES = TAMANHO_MAXIMO_MB * 1024 * 1024

// Pausa na digitação antes de buscar no servidor (só frontend, sem par no backend).
export const ESPERA_BUSCA_MS = 300
