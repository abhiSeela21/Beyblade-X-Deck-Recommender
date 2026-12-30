import { useState } from "react"
import { Search } from "lucide-react"
import { Button } from "@/components/ui/button"
import "./styles.css"
import type { Config } from "./config"
import { createApi, type Part } from "./api"

export function App({ config }: { config: Config }) {
  const [searching, setSearching] = useState(false)
  const [parts, setParts] = useState<Part[] | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState("")

  async function loadCatalog() {
    setLoading(true)
    setError("")
    try {
      setParts((await createApi(config).parts()).parts)
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Could not load parts.")
    } finally {
      setLoading(false)
    }
  }

  function toggleSearch() {
    setSearching(!searching)
    if (!searching && !parts && !loading && !error) void loadCatalog()
  }

  return (
    <main className="p-6">
      <h1 className="text-3xl font-bold">BeyBuilder</h1>
      <p>{config.rules.name}</p>
      <Button size="icon" aria-label="Search parts" aria-expanded={searching}
        onClick={toggleSearch}>
        <Search />
      </Button>
      {searching && loading && <p role="status">Loading parts…</p>}
      {searching && error && (
        <div className="mt-4 space-y-3">
          <p role="alert">{error}</p>
          <Button onClick={loadCatalog}>Retry</Button>
        </div>
      )}
      {searching && parts && <input type="search" aria-label="Search parts" />}
    </main>
  )
}
