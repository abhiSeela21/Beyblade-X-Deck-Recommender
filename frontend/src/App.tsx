import { useSyncExternalStore } from "react"
import { Search } from "lucide-react"
import { Button } from "@/components/ui/button"
import "./styles.css"
import type { Config } from "./config"
import { useQuery } from "@tanstack/react-query"
import { workspaceQueries } from "./query"
import { Catalog } from "./Catalog"
import { Brand } from "./Brand"
import { ThemeControl } from "./ThemeControl"

function subscribeToHash(change: () => void) {
  window.addEventListener("hashchange", change)
  return () => window.removeEventListener("hashchange", change)
}

export function App({ config }: { config: Config }) {
  const searching = useSyncExternalStore(subscribeToHash, () => location.hash === "#catalog")
  const catalog = useQuery({
    ...workspaceQueries(config, null).catalog,
    enabled: searching,
  })

  return (
    <main className="mx-auto max-w-5xl space-y-5 p-4 sm:p-6">
      <div className="flex items-center justify-between gap-4">
        <Brand />
        <div className="flex gap-2">
          <Button size="icon" className="size-11" aria-label="Search parts" aria-expanded={searching}
            onClick={() => { location.hash = searching ? "" : "catalog" }}>
            <Search />
          </Button>
          <ThemeControl />
        </div>
      </div>
      <p className="text-sm text-muted-foreground">{config.rules.name}</p>
      {searching && catalog.isPending && <p role="status">Loading parts…</p>}
      {searching && catalog.isError && (
        <div className="mt-4 space-y-3">
          <p role="alert" className="text-destructive">{catalog.error.message}</p>
          <Button onClick={() => void catalog.refetch()}>Retry</Button>
        </div>
      )}
      {searching && catalog.isSuccess && <Catalog parts={catalog.data.parts} />}
    </main>
  )
}
