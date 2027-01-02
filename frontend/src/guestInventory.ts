import type { InventoryRow, Part } from "./api"
import { normalize } from "./partSearch"

type GuestRow = { name: string; kind: string; quantity: number; unresolved?: boolean }

function validGuestRow(value: unknown): value is GuestRow {
  if (!value || typeof value !== "object") return false
  const row = value as Partial<GuestRow>
  return typeof row.name === "string" && !!row.name.trim() && typeof row.kind === "string" && !!row.kind.trim() &&
    typeof row.quantity === "number" && Number.isInteger(row.quantity) && row.quantity >= 0 && row.quantity <= 99 &&
    (row.unresolved === undefined || typeof row.unresolved === "boolean")
}

export function readGuestRows(hosted: boolean) {
  const key = hosted ? "deck-scout-guest-inventory-v1" : "deck-scout-inventory-v1"
  const rows: unknown = JSON.parse(localStorage.getItem(key) ?? "[]")
  if (!Array.isArray(rows) || !rows.every(validGuestRow)) throw new Error("Could not read the guest inventory.")
  return rows
}

export function guestRows(hosted: boolean, parts: Part[]): InventoryRow[] {
  const rows = readGuestRows(hosted)
  const candidates = new Map<string, Part[]>()
  for (const part of parts) {
    const identity = `${part.kind}:${normalize(part.name)}`
    const group = candidates.get(identity) ?? []
    group.push(part)
    candidates.set(identity, group)
  }
  const matches = new Map<number, number>()
  const resolved = rows.map(row => {
    const { name, kind, quantity } = row
    const normalized = normalize(name)
    const group = candidates.get(`${kind}:${normalized}`) ?? []
    const exact = group.filter(part => part.name === name)
    const options = exact.length ? exact : normalized ? group : []
    const part = !row.unresolved && options.length === 1 ? options[0] : null
    if (part) matches.set(part.id, (matches.get(part.id) ?? 0) + 1)
    return { name, kind, quantity, part }
  })
  return resolved.flatMap(({ part, kind, name, quantity }): InventoryRow[] => {
    if (!part || matches.get(part.id) !== 1) return [{ part_id: null, kind, name, quantity }]
    return quantity ? [{ part_id: part.id, kind: part.kind, name: part.name, quantity }] : []
  })
}

export function compareRows(account: InventoryRow[], guest: InventoryRow[]) {
  const entries = new Map<string, { account?: InventoryRow; guest?: InventoryRow }>()
  for (const source of ["account", "guest"] as const) {
    const counts = new Map<string, number>()
    for (const row of source === "account" ? account : guest) {
      if (row.part_id !== null && !row.quantity) continue
      const identity = JSON.stringify([row.part_id, row.kind, row.name])
      const occurrence = counts.get(identity) ?? 0
      counts.set(identity, occurrence + 1)
      const key = row.part_id === null ? `${identity}:${occurrence}` : String(row.part_id)
      entries.set(key, { ...entries.get(key), [source]: row })
    }
  }
  return Array.from(entries.values(), entry => ({
    ...entry,
    differs: entry.account?.quantity !== entry.guest?.quantity,
  }))
}
