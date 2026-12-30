import { useState } from "react"
import { Search } from "lucide-react"
import { motion, useReducedMotion } from "motion/react"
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
  const reducedMotion = useReducedMotion()
  const [search, setSearch] = useState("")
  const query = normalize(search)
  const matches = parts.filter(part =>
    [part.name, part.catalog_name, ...(part.aliases ?? [])].some(
      name => name && normalize(name).includes(query),
    ),
  )

  return (
    <motion.section
      aria-label="Part catalog"
      className="space-y-4"
      initial={reducedMotion ? false : { opacity: 0, y: 4 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: reducedMotion ? 0 : 0.16, ease: "easeOut" }}
    >
      <div className="relative">
        <Search aria-hidden="true" className="absolute top-3 left-3 size-5 text-muted-foreground" />
        <Input
          type="search"
          aria-label="Search parts"
          placeholder="Search parts"
          className="pl-10"
          value={search}
          onChange={event => setSearch(event.target.value)}
        />
      </div>
      <p role="status" className="text-sm text-muted-foreground">
        {parts.length === 0 ? "No catalog parts are available yet." :
          matches.length === 0 ? "No matching parts. Try another name or clear your search." :
          `${matches.length} ${matches.length === 1 ? "part" : "parts"}`}
      </p>
      <ul className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
        {matches.map(part => (
          <li key={part.id} className="rounded-xl border border-border bg-background p-4">
            <h2 className="font-bold wrap-anywhere">{part.name}</h2>
            <p className="text-sm text-muted-foreground">{roleLabels[part.kind]}</p>
          </li>
        ))}
      </ul>
    </motion.section>
  )
}
