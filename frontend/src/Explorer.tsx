import { useQueries } from "@tanstack/react-query"
import { Button } from "@/components/ui/button"
import { roles, type ExplorerPath, type Report } from "./api"
import type { workspaceQueries } from "./query"
import { filterParts } from "./partSearch"

const cxRoles = ["lockChip", "overBlade", "assistBlade"] as const

function positiveId(value: string | null) {
  return value && /^[1-9]\d*$/.test(value) && Number(value) <= 2147483647 ? value : null
}

function explorerRequest(tab: "meta" | "combos", bladeId: string | undefined, query: string): {
  path: ExplorerPath
  filters: URLSearchParams
} {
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
  copy("role", [...roles, "cx"])
  const part = filters.get("role") === "cx" ? null : positiveId(input.get("part_id"))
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

export function Explorer({ queries, tab, bladeId, query = "" }: {
  queries: ReturnType<typeof workspaceQueries>
  tab: "meta" | "combos"
  bladeId?: string
  query?: string
}) {
  const { path, filters } = explorerRequest(tab, bladeId, query)
  const cx = filters.get("role") === "cx"
  const requests = cx
    ? cxRoles.map(role => {
        const params = new URLSearchParams(filters)
        params.set("role", role)
        return queries.explorer("parts", params)
      })
    : [queries.explorer(path, filters)]
  const results = useQueries({ queries: requests })
  const error = results.find(result => result.isError)?.error
  const data = results.every(result => result.isSuccess) ? results[0].data : undefined
  const input = new URLSearchParams(query)
  const expandedId = positiveId(input.get("blade_id"))
  const parts = cx
    ? results.flatMap(result => result.data?.parts ?? []).sort((a, b) =>
        b.observation_count - a.observation_count || b.distinct_events - a.distinct_events
        || a.name.localeCompare(b.name) || a.part_id - b.part_id)
    : data?.parts
  const rows = data?.blades ?? (data && parts && filterParts(parts, input.get("q") ?? ""))
  const heading = bladeId ? "Blade Details" : tab === "meta" ? "Blade Meta" : "Combo Finder"
  return (
    <section className="space-y-3">
      <h2 className="text-2xl font-bold">{heading}</h2>
      {!data && !error && <p role="status">Loading reports…</p>}
      {error && (
        <div className="space-y-2">
          <p role="alert">{error.message}</p>
          <Button onClick={() => {
            for (const result of results) if (result.isError) void result.refetch()
          }}>Retry</Button>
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
            if ("role" in part) {
              next.set("part_id", String(part.part_id))
              if (cx) next.set("role", part.role)
            }
            const expanded = "top_combos" in part && expandedId === String(part.part_id)
            const target = "role" in part ? "combos" : `blade/${part.part_id}`
            return (
              <li key={part.part_id}>
                <a className="flex flex-wrap justify-between gap-2 py-3 hover:underline" href={`#${target}?${next}`}>
                  {part.name}<span className="text-sm text-muted-foreground">{support(part)}</span>
                </a>
                {expanded && (
                  <section aria-label={`Reported builds for ${part.name}`} className="space-y-2 pb-3 text-sm">
                    <h3 className="font-bold">Top complete reported builds</h3>
                    {part.top_combos.length === 0 && <p>No complete reported builds in this window.</p>}
                    {part.top_combos.map(combo => (
                      <p key={combo.combo_id}>
                        {combo.components.map(component => component.name).join(" · ")} · {support(combo)}
                      </p>
                    ))}
                    <a className="underline" href={next.size ? `#meta?${next}` : "#meta"}>Hide builds</a>
                  </section>
                )}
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
