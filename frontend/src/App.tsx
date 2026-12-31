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
import { Explorer } from "./Explorer"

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
  const hash = useSyncExternalStore(subscribeToHash, () => location.hash)
  const [route, query] = hash.slice(1).split("?", 2)
  const bladeId = /^blade\/(\d+)$/.exec(route)?.[1]
  const active = route === "combos" ? "combos" : route === "meta" || bladeId ? "meta" : "builder"
  const searching = route === "catalog"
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
            <Button key={id} asChild className="px-2 sm:px-4" variant={id === active ? "secondary" : "ghost"}>
              <a href={`#${id}`} aria-current={id === active ? "page" : undefined}>{label}</a>
            </Button>
          ))}
        </nav>
        <div className="flex gap-2">
          {active === "builder" && <Button size="icon" aria-label="Search parts" aria-expanded={searching}
            onClick={() => { location.hash = searching ? "builder" : "catalog" }}>
            <Search />
          </Button>}
          <ThemeControl />
          <Button asChild variant="outline" size="icon">
            <a href="/#local-account" aria-label="Account"><UserRound /></a>
          </Button>
        </div>
      </header>
      <main className="space-y-5">
        {active === "builder" ? (
          <>
            <p className="text-sm text-muted-foreground">{config.rules.name}</p>
            {searching && catalog.isPending && <p role="status">Loading parts…</p>}
            {searching && catalog.isError && (
              <div className="mt-4 space-y-3">
                <p role="alert">{catalog.error.message}</p>
                <Button onClick={() => void catalog.refetch()}>Retry</Button>
              </div>
            )}
            {searching && catalog.isSuccess && <Catalog parts={catalog.data.parts} />}
          </>
        ) : (
          <Explorer config={config} tab={active} bladeId={bladeId} query={query} />
        )}
      </main>
    </div>
  )
}
