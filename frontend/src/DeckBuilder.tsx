import { useQuery } from "@tanstack/react-query"
import { Button } from "@/components/ui/button"
import type { Config } from "./config"
import { workspaceQueries } from "./query"

export function DeckBuilder({ config }: { config: Config }) {
  const evidence = useQuery(workspaceQueries(config, null).evidence)
  return (
    <section aria-labelledby="builder-title" className="space-y-3 border-t border-border pt-5">
      <h2 id="builder-title" className="text-2xl font-bold">Deck Builder</h2>
      {evidence.isSuccess && (
        <Button asChild>
          <a href="/#builder">{evidence.data.eligible_events ? "Rank my lineups" : "Build lineups"}</a>
        </Button>
      )}
    </section>
  )
}
