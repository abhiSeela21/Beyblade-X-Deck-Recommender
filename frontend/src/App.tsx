import { useState } from "react"
import { Search } from "lucide-react"
import { Button } from "@/components/ui/button"
import "./styles.css"
import type { Config } from "./config"

export function App({ config }: { config: Config }) {
  const [searching, setSearching] = useState(false)
  return (
    <main className="p-6">
      <h1 className="text-3xl font-bold">BeyBuilder</h1>
      <p>{config.rules.name}</p>
      <Button size="icon" aria-label="Search parts" aria-expanded={searching}
        onClick={() => setSearching(!searching)}>
        <Search />
      </Button>
      {searching && <input type="search" aria-label="Search parts" />}
    </main>
  )
}
