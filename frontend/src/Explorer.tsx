import { useQuery } from "@tanstack/react-query"
import { Button } from "@/components/ui/button"
import { roles } from "./api"
import type { Config } from "./config"
import { workspaceQueries } from "./query"

type Report = { observation_count: number; distinct_events: number }
type Part = Report & { part_id: number; name: string; role: string }
type Results = {
  blades?: Part[]
  parts?: Part[]
  combos?: (Report & { combo_id: number; label: string })[]
  blade?: { name: string }
  window_stats?: Report
  part?: { name: string }
}

function positiveId(value: string | null) {
  return value && /^[1-9]\d*$/.test(value) && Number(value) <= 2147483647 ? value : null
}

function explorerRequest(tab: "meta" | "combos", bladeId: string | undefined, query: string) {
  const input = new URLSearchParams(query)
  const filters = new URLSearchParams()
  function copy(key: string, allowed: readonly string[]) {
    const value = input.get(key)
    if (value && allowed.includes(value)) filters.set(key, value)
  }
  copy("dataset", ["eligible", "broader"])
  copy("window", ["1m", "3m", "6m", "12m", "all"])
  if (tab === "meta") {
    copy("sort", ["share", "events", "first_place_count"])
    return { path: bladeId ? `blades/${bladeId}` : "blades", filters }
  }
  copy("role", roles)
  const part = input.get("role") === "cx" ? null : positiveId(input.get("part_id"))
  if (!part) {
    filters.delete("window")
    return { path: "parts", filters }
  }
  filters.set("part_id", part)
  copy("sort", ["observations", "events"])
  for (const key of ["ratchet_id", "bit_id"]) {
    const id = positiveId(input.get(key))
    if (id) filters.set(key, id)
  }
  const page = Number(positiveId(input.get("page")) ?? 1)
  filters.set("limit", "10")
  filters.set("offset", String((page - 1) * 10))
  return { path: "combos", filters }
}

function support(row: Report) {
  return `${row.observation_count} reports · ${row.distinct_events} events`
}

export function Explorer({ config, tab, bladeId, query = "" }: {
  config: Config
  tab: "meta" | "combos"
  bladeId?: string
  query?: string
}) {
  const { path, filters } = explorerRequest(tab, bladeId, query)
  const result = useQuery(workspaceQueries(config, null).explorer<Results>(path, filters))
  const data = result.data
  const input = new URLSearchParams(query)
  const search = input.get("q")?.toLowerCase() ?? ""
  const rows = data?.blades ?? data?.parts?.filter(part => part.name.toLowerCase().includes(search))
  const heading = bladeId ? "Blade Details" : tab === "meta" ? "Blade Meta" : "Combo Finder"
  return (
    <section className="space-y-3">
      <h2 className="text-2xl font-bold">{heading}</h2>
      {result.isPending && <p role="status">Loading reports…</p>}
      {result.isError && (
        <div className="space-y-2">
          <p role="alert">{result.error.message}</p>
          <Button onClick={() => void result.refetch()}>Retry</Button>
        </div>
      )}
      {data?.blade && data.window_stats && <p>{data.blade.name} · {support(data.window_stats)}</p>}
      {data?.part && <h3 className="text-xl">{data.part.name}</h3>}
      {rows && (
        <ul className="divide-y divide-border">
          {rows.map(part => {
            const next = new URLSearchParams(query)
            next.delete("blade_id")
            next.delete("page")
            if (tab === "combos") next.set("part_id", String(part.part_id))
            const target = tab === "meta" ? `blade/${part.part_id}` : "combos"
            return (
              <li key={part.part_id}>
                <a className="flex flex-wrap justify-between gap-2 py-3 hover:underline" href={`#${target}?${next}`}>
                  {part.name}<span className="text-sm text-muted-foreground">{support(part)}</span>
                </a>
              </li>
            )
          })}
        </ul>
      )}
      {data?.combos?.map(combo => <p key={combo.combo_id}>{combo.label} · {support(combo)}</p>)}
      {(rows?.length === 0 || data?.combos?.length === 0) && <p role="status">No matches.</p>}
    </section>
  )
}
