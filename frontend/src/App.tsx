import { useState } from "react"

import { AppSidebar } from "@/components/AppSidebar"
import { LoginPage } from "@/components/LoginPage"
import { OcorrenciasPage } from "@/components/OcorrenciasPage"
import { carregarAuth, limparAuth, type Auth } from "@/lib/auth"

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
        <OcorrenciasPage />
      </main>
    </div>
  )
}

export default App
