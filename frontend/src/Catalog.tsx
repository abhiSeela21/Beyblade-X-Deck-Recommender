import { useState } from "react"
import { Search } from "lucide-react"
import { Input } from "@/components/ui/input"
import type { Part, Role } from "./api"

const roleLabels: Record<Role, string> = {
  blade: "Blade",
  ratchet: "Ratchet",
  bit: "Bit",
  lockChip: "Lock chip",
  assistBlade: "Assist blade",
  overBlade: "Overblade",
}

function normalize(value: string) {
  return value.toLowerCase().replace(/[^a-z0-9]/g, "")
}

export function Catalog({ parts }: { parts: Part[] }) {
  const [search, setSearch] = useState("")
  const query = normalize(search)
  const matches = parts.filter(part =>
    [part.name, part.catalog_name, ...(part.aliases ?? [])].some(
      name => name && normalize(name).includes(query),
    ),
  )

  return (
    <section aria-label="Part catalog" className="space-y-4">
      <div className="relative">
        <Search aria-hidden="true" className="absolute top-3 left-3 size-5 text-slate-500" />
        <Input
          type="search"
          aria-label="Search parts"
          placeholder="Search parts"
          className="h-11 border-slate-300 bg-white pl-10 placeholder:text-slate-500"
          value={search}
          onChange={event => setSearch(event.target.value)}
        />
      </div>
      <p role="status" className="text-sm text-slate-600">
        {parts.length === 0 ? "No catalog parts are available yet." :
          matches.length === 0 ? "No matching parts. Try another name or clear your search." :
          `${matches.length} ${matches.length === 1 ? "part" : "parts"}`}
      </p>
      <ul className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
        {matches.map(part => (
          <li key={part.id} className="rounded-xl border border-slate-200 bg-white p-4">
            <h2 className="font-semibold wrap-anywhere">{part.name}</h2>
            <p className="text-sm text-slate-600">{roleLabels[part.kind]}</p>
          </li>
        ))}
      </ul>
    </section>
  )
}
