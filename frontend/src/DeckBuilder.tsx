import { useQuery } from "@tanstack/react-query"
import { Button } from "@/components/ui/button"
import type { Config } from "./config"
import { workspaceQueries } from "./query"

export function DeckBuilder({ config }: { config: Config }) {
  const evidence = useQuery(workspaceQueries(config, null).evidence)
  const data = evidence.data
  const partial = data?.last_attempt_status === "partial" || data?.last_attempt_status === "failed"
    || !!data?.coverage?.pending || !!data?.coverage?.upstream_failure
  return (
    <section aria-labelledby="builder-title" className="space-y-3 border-t border-border pt-5">
      <h2 id="builder-title" className="text-2xl font-bold">Deck Builder</h2>
      {evidence.isFetching && <p role="status">Checking tournament evidence…</p>}
      {evidence.isError && !evidence.isFetching && (
        <>
          <p role="alert">Evidence unavailable. {evidence.error.message}</p>
          <Button onClick={() => void evidence.refetch()}>Retry evidence</Button>
        </>
      )}
      {evidence.isSuccess && !evidence.isFetching && (
        <>
          {partial && <p className="text-sm text-[var(--warning)]">Some tournament reports are missing.</p>}
          {!evidence.data.eligible_events && (
            <p className="text-sm text-muted-foreground">No eligible reports yet. You can still build unranked lineups.</p>
          )}
          <Button asChild>
            <a href="/#builder">{evidence.data.eligible_events ? "Rank my lineups" : "Build lineups"}</a>
          </Button>
        </>
      )}
    </section>
  )
}
