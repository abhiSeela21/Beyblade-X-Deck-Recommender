import { useState } from "react"
import { Search } from "lucide-react"
import { Button } from "@/components/ui/button"
import "./styles.css"
import type { Config } from "./config"
import { useQuery } from "@tanstack/react-query"
import { workspaceQueries } from "./query"

export function App({ config }: { config: Config }) {
  const [searching, setSearching] = useState(false)
  const catalog = useQuery({
    ...workspaceQueries(config, null).catalog,
    enabled: searching,
  })

  return (
    <main className="p-6">
      <h1 className="text-3xl font-bold">BeyBuilder</h1>
      <p>{config.rules.name}</p>
      <Button size="icon" aria-label="Search parts" aria-expanded={searching}
        onClick={() => setSearching(!searching)}>
        <Search />
      </Button>
      {searching && catalog.isPending && <p role="status">Loading parts…</p>}
      {searching && catalog.isError && (
        <div className="mt-4 space-y-3">
          <p role="alert">{catalog.error.message}</p>
          <Button onClick={() => void catalog.refetch()}>Retry</Button>
        </div>
      )}
      {searching && catalog.isSuccess && <input type="search" aria-label="Search parts" />}
    </main>
  )
}
