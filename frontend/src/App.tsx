import { useState } from "react"
import { Search } from "lucide-react"
import { Button } from "@/components/ui/button"
import "./styles.css"

export function App() {
  const [searching, setSearching] = useState(false)
  return (
    <main className="p-6">
      <h1 className="text-3xl font-bold">BeyBuilder</h1>
      <Button size="icon" aria-label="Search parts" aria-expanded={searching}
        onClick={() => setSearching(!searching)}>
        <Search />
      </Button>
      {searching && <input type="search" aria-label="Search parts" />}
    </main>
  )
}
