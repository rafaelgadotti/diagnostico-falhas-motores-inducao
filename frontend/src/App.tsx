import { useState } from "react"
import { Navigate, Route, Routes } from "react-router-dom"

import { AppSidebar } from "@/components/AppSidebar"
import { ConfiguracoesPage } from "@/components/ConfiguracoesPage"
import { DashboardPage } from "@/components/DashboardPage"
import { HistoricoPage } from "@/components/HistoricoPage"
import { LaudoPage } from "@/components/LaudoPage"
import { LoginPage } from "@/components/LoginPage"
import { MotobombaPage } from "@/components/MotobombaPage"
import { MotobombasPage } from "@/components/MotobombasPage"
import { OcorrenciaDetalhePage } from "@/components/OcorrenciaDetalhePage"
import { NovaOcorrenciaPage } from "@/components/NovaOcorrenciaPage"
import { OcorrenciasPage } from "@/components/OcorrenciasPage"
import { UsuariosPage } from "@/components/UsuariosPage"
import { carregarAuth, limparAuth, type Auth } from "@/lib/auth"
import { podeEscrever } from "@/lib/perfis"

function App() {
  const [auth, setAuth] = useState<Auth | null>(() => carregarAuth())

  if (!auth) {
    return <LoginPage onLoginSuccess={setAuth} />
  }

  function handleLogout() {
    limparAuth()
    setAuth(null)
  }

  return (
    <div className="flex h-screen">
      <AppSidebar usuario={auth.usuario} onLogout={handleLogout} />
      <main className="flex-1 overflow-y-auto">
        <Routes>
          <Route path="/" element={<OcorrenciasPage perfil={auth.usuario.perfil} />} />
          <Route
            path="/ocorrencias/nova"
            element={
              podeEscrever(auth.usuario.perfil) ? (
                <NovaOcorrenciaPage />
              ) : (
                <Navigate to="/" replace />
              )
            }
          />
          <Route
            path="/ocorrencias/:id"
            element={<OcorrenciaDetalhePage perfil={auth.usuario.perfil} />}
          />
          <Route path="/motobombas" element={<MotobombasPage />} />
          <Route path="/motobombas/:codigo" element={<MotobombaPage />} />
          <Route path="/relatorios" element={<DashboardPage />} />
          {/* Endereço antigo da tela de relatórios. */}
          <Route path="/dashboard" element={<Navigate to="/relatorios" replace />} />
          <Route path="/historico" element={<HistoricoPage />} />
          <Route path="/historico/:numero" element={<LaudoPage />} />
          <Route
            path="/usuarios"
            element={
              auth.usuario.perfil === "admin" ? (
                <UsuariosPage usuarioAtualId={auth.usuario.id} />
              ) : (
                <Navigate to="/" replace />
              )
            }
          />
          <Route path="/configuracoes" element={<ConfiguracoesPage usuario={auth.usuario} />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </main>
    </div>
  )
}

export default App
