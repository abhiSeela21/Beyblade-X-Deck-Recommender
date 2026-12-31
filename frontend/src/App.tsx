import { useSyncExternalStore } from "react"
import { Search, UserRound } from "lucide-react"
import { Button } from "@/components/ui/button"
import "./styles.css"
import type { Config } from "./config"
import { useQuery } from "@tanstack/react-query"
import { workspaceQueries } from "./query"
import { Catalog } from "./Catalog"
import { Brand } from "./Brand"
import { ThemeControl } from "./ThemeControl"

const tabs = [
  ["builder", "Builder"],
  ["meta", "Blade Meta"],
  ["combos", "Combo Finder"],
] as const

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
    <div className="mx-auto max-w-6xl space-y-5 p-4 sm:p-6">
      <header className="grid grid-cols-[minmax(0,1fr)_auto] items-center gap-2 border-b border-border pb-3 lg:flex lg:justify-between">
        <Brand />
        <nav aria-label="Primary sections" className="col-span-2 row-start-2 flex justify-between gap-1 lg:justify-center">
          {tabs.map(([id, label]) => (
            <Button key={id} asChild className="px-2 sm:px-4" variant={id === "builder" ? "secondary" : "ghost"}>
              <a href={id === "builder" ? "#builder" : `/#${id}`}
                aria-current={id === "builder" ? "page" : undefined}>{label}</a>
            </Button>
          ))}
        </nav>
        <div className="flex gap-2">
          <Button size="icon" aria-label="Search parts" aria-expanded={searching}
            onClick={() => { location.hash = searching ? "" : "catalog" }}>
            <Search />
          </Button>
          <ThemeControl />
          <Button asChild variant="outline" size="icon">
            <a href="/#local-account" aria-label="Account"><UserRound /></a>
          </Button>
        </div>
      </header>
      <main className="space-y-5">
      <p className="text-sm text-muted-foreground">{config.rules.name}</p>
      {searching && catalog.isPending && <p role="status">Loading parts…</p>}
      {searching && catalog.isError && (
        <div className="mt-4 space-y-3">
          <p role="alert">{catalog.error.message}</p>
          <Button onClick={() => void catalog.refetch()}>Retry</Button>
        </div>
      )}
      {searching && catalog.isSuccess && <Catalog parts={catalog.data.parts} />}
      </main>
    </div>
  )
}
