import { useMutation, useQueryClient, type UseQueryResult } from "@tanstack/react-query"
import { UserRound } from "lucide-react"
import { Button } from "@/components/ui/button"
import type { Session } from "./api"
import { hostedSession } from "./query"
import type { Config } from "./config"
import { googleSignIn } from "./google"
import { ThemeControl } from "./ThemeControl"

export function AccountControl({ config, session }: {
  config: Config
  session: UseQueryResult<Session | null>
}) {
  const client = useQueryClient()
  const login = useMutation({
    mutationFn: () => googleSignIn(config),
    onSuccess: account => {
      client.setQueryData(hostedSession(config).queryKey, account)
      if (typeof BroadcastChannel !== "undefined") {
        const channel = new BroadcastChannel("deck-scout-session")
        channel.postMessage("changed")
        channel.close()
      }
    },
  })
  const error = session.data ? null : login.error || session.error
  return (
    <>
      <div className="flex justify-end gap-2">
        <ThemeControl />
        {session.data ? (
          <Button asChild variant="outline" size="icon">
            <a href="/#local-account" aria-label="Profile" title={`Google account · ${session.data.username.slice(0, 8)}`}>
              <UserRound />
            </a>
          </Button>
        ) : (
          <Button variant="outline" size="icon" className="sm:w-auto sm:px-3"
            aria-label="Sign in with Google" disabled={session.isFetching || login.isPending}
            onClick={() => login.mutate()}>
            <UserRound />
            <span className="hidden sm:inline">{login.isPending ? "Signing in…" : "Sign in with Google"}</span>
          </Button>
        )}
      </div>
      {error && <p role="alert" className="col-span-full text-right text-sm text-[var(--error)]">{error.message}</p>}
    </>
  )
}
