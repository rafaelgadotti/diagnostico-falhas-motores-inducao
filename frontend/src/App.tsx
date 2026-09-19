import { AppSidebar } from "@/components/AppSidebar"
import { OcorrenciasPage } from "@/components/OcorrenciasPage"

function App() {
  return (
    <div className="flex h-screen">
      <AppSidebar />
      <main className="flex-1 overflow-y-auto">
        <OcorrenciasPage />
      </main>
    </div>
  )
}

export default App
