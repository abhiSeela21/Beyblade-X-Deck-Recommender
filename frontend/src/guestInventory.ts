import type { InventoryRow, Part } from "./api"
import { normalize } from "./partSearch"

export function guestRows(hosted: boolean, parts: Part[]): InventoryRow[] {
  const key = hosted ? "deck-scout-guest-inventory-v1" : "deck-scout-inventory-v1"
  const rows = JSON.parse(localStorage.getItem(key) ?? "[]")
  if (!Array.isArray(rows)) throw new Error("Could not read the guest inventory.")
  const matches = new Map<number, number>()
  const resolved = rows.map(row => {
    const { name, kind, quantity } = row
    if (typeof name !== "string" || !name.trim() || typeof kind !== "string" || !kind.trim() ||
      !Number.isInteger(quantity) || quantity < 0 || quantity > 99) {
      throw new Error("Check the guest inventory before copying it.")
    }
    const candidates = parts.filter(part => part.kind === kind && normalize(part.name) === normalize(name))
    const exact = candidates.filter(part => part.name === name)
    const options = exact.length ? exact : normalize(name) ? candidates : []
    const part_id = !row.unresolved && options.length === 1 ? options[0].id : null
    if (part_id !== null) matches.set(part_id, (matches.get(part_id) ?? 0) + 1)
    return { name, kind, quantity, part_id }
  })
  return resolved.filter(row => {
    if (row.part_id !== null && matches.get(row.part_id) !== 1) row.part_id = null
    return row.part_id === null || row.quantity > 0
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
  return Array.from(entries.values())
}
