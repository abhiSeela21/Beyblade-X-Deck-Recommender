import { useEffect, useLayoutEffect, useRef, useSyncExternalStore } from "react"
import { Search } from "lucide-react"
import { Button } from "@/components/ui/button"
import "./styles.css"
import type { Config } from "./config"
import { useQuery, useQueryClient } from "@tanstack/react-query"
import { useWorkspace } from "./workspace"
import { accountSession, workspaceQueries } from "./query"
import { Catalog } from "./Catalog"
import { Brand } from "./Brand"
import { Explorer } from "./Explorer"
import { DeckBuilder } from "./DeckBuilder"
import { AccountControl } from "./AccountControl"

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
  const method = useRef<HTMLDetailsElement>(null)
  useEffect(() => {
    if (hash !== "#method" || !method.current) return
    method.current.open = true
    method.current.querySelector("summary")?.focus()
  }, [hash])
  const session = useQuery(accountSession(config))
  const client = useQueryClient()
  useLayoutEffect(() => {
    const account = session.data
    return () => {
      useWorkspace.getState().reset()
      if (!account) return
      client.removeQueries({ queryKey: ["inventory", config.hosted, account.username] })
      client.removeQueries({ queryKey: [{ accountId: account.username }] })
    }
  }, [client, config.hosted, session.data])
  const queries = workspaceQueries(config, session.data?.username ?? null)
  const catalog = useQuery({
    ...queries.catalog,
    enabled: searching,
  })

  return (
    <div className="mx-auto max-w-6xl space-y-5 p-4 sm:p-6">
      <a href="#workspace"
        className="sr-only focus:not-sr-only focus:fixed focus:top-3 focus:left-3 focus:z-10 focus:rounded-lg focus:bg-primary focus:p-3 focus:text-primary-foreground"
        onClick={event => {
          event.preventDefault()
          document.getElementById("workspace")?.focus()
        }}>
        Skip to workspace
      </a>
      <header className="grid grid-cols-[minmax(0,1fr)_auto] items-center gap-2 border-b border-border pb-3 lg:grid-cols-[1fr_auto_1fr]">
        <Brand />
        <nav aria-label="Primary sections" className="col-span-2 row-start-2 flex justify-between gap-1 lg:col-span-1 lg:col-start-2 lg:row-start-1 lg:justify-center">
          {tabs.map(([id, label]) => (
            <Button key={id} asChild className="px-2 sm:px-4" variant={id === active ? "secondary" : "ghost"}>
              <a href={`#${id}`} aria-current={id === active ? "page" : undefined}>{label}</a>
            </Button>
          ))}
        </nav>
        <AccountControl config={config} session={session} />
      </header>
      <main id="workspace" tabIndex={-1} className="space-y-5 focus-visible:outline-2 focus-visible:outline-ring">
        {active === "builder" ? (
          <>
            <section aria-labelledby="inventory-title" className="space-y-4">
              <div className="flex items-center justify-between">
                <h2 id="inventory-title" className="text-2xl font-bold">Inventory</h2>
                <Button size="icon" aria-label="Search parts" aria-expanded={searching}
                  onClick={() => { location.hash = searching ? "builder" : "catalog" }}>
                  <Search />
                </Button>
              </div>
              {searching && catalog.isPending && <p role="status">Loading parts…</p>}
              {searching && catalog.isError && (
                <div className="mt-4 space-y-3">
                  <p role="alert">{catalog.error.message}</p>
                  <Button onClick={() => void catalog.refetch()}>Retry</Button>
                </div>
              )}
              {searching && catalog.isSuccess && <Catalog parts={catalog.data.parts} />}
            </section>
            <DeckBuilder queries={queries} />
          </>
        ) : (
          <Explorer queries={queries} tab={active} bladeId={bladeId} query={query} />
        )}
      </main>
      <footer className="space-y-4 border-t border-border py-5 text-sm">
        <details id="method" ref={method}>
          <summary className="w-fit cursor-pointer py-3 font-medium">How ranking works</summary>
          <p className="max-w-prose leading-6 text-muted-foreground">
            Decks with more combos reported in eligible 3on3 events rank first.
            Ties favor greater total support across distinct events for each combo.
            Equal scores use a stable order. Unreported combos can still be legal.
            Reports show what finishers used and cannot predict wins.
          </p>
        </details>
        <nav aria-label="Evidence and rules" className="flex flex-wrap gap-x-6">
          <a className="py-3 underline underline-offset-4" href={config.hosted ? "#meta" : "/events"}>
            Browse imported evidence
          </a>
          <a className="py-3 underline underline-offset-4" href={config.rules.source_url}
            target="_blank" rel="noopener noreferrer">
            WBO rulebook
          </a>
        </nav>
        {config.hosted && (
          <nav aria-label="Project information" className="flex gap-5">
            <a className="underline" href="/privacy">Privacy</a>
            <a className="underline" href="/support">Support</a>
            <a className="underline" href="/sources">Sources</a>
          </nav>
        )}
        <p className="text-muted-foreground">
          BeyBuilder is an independent Beyblade X project with no affiliation with WBO, Takara Tomy, or Hasbro.
        </p>
      </footer>
    </div>
  )
}
