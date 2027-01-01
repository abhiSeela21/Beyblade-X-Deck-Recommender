import { useMutation, useQueryClient, type UseQueryResult } from "@tanstack/react-query"
import { UserRound } from "lucide-react"
import { Button } from "@/components/ui/button"
import { useState } from "react"
import { Dialog, DialogContent, DialogDescription, DialogTitle, DialogTrigger } from "@/components/ui/dialog"
import { Input } from "@/components/ui/input"
import { createApi, type Session } from "./api"
import { accountSession } from "./query"
import type { Config } from "./config"
import { googleSignIn } from "./google"
import { ThemeControl } from "./ThemeControl"
import { Profile } from "./Profile"

function announceSessionChange() {
  if (typeof BroadcastChannel === "undefined") return
  const channel = new BroadcastChannel("deck-scout-session")
  channel.postMessage("changed")
  channel.close()
}

export function AccountControl({ config, session }: {
  config: Config
  session: UseQueryResult<Session | null>
}) {
  const client = useQueryClient()
  const [open, setOpen] = useState(false)
  const [notice, setNotice] = useState("")
  const sessionKey = accountSession(config).queryKey
  function endSession(message: string) {
    client.removeQueries({ queryKey: ["inventory"] })
    client.setQueryData(sessionKey, null)
    login.reset()
    setNotice(message)
    announceSessionChange()
  }
  const login = useMutation({
    mutationFn: (form?: HTMLFormElement) => {
      if (!form) return googleSignIn(config)
      const fields = new FormData(form)
      form.reset()
      return createApi(config).localLogin(String(fields.get("username")), String(fields.get("password")))
    },
    onSuccess: account => {
      setOpen(false)
      setNotice("")
      client.setQueryData(sessionKey, account)
      announceSessionChange()
    },
  })
  const error = session.data ? null : login.error || session.error
  return (
    <>
      <div className="flex justify-end gap-2">
        <ThemeControl />
        {session.data ? (
          <Profile config={config} session={session.data} key={session.data.username} endSession={endSession} />
        ) : config.hosted ? (
          <Button variant="outline" size="icon" className="sm:w-auto sm:px-3"
            aria-label="Sign in with Google" disabled={session.isFetching || login.isPending}
            onClick={() => login.mutate()}>
            <UserRound />
            <span className="hidden sm:inline">{login.isPending ? "Signing in…" : "Sign in with Google"}</span>
          </Button>
        ) : (
          <Dialog open={open} onOpenChange={setOpen}>
            <DialogTrigger asChild>
              <Button variant="outline" size="icon" aria-label="Account" disabled={session.isFetching}>
                <UserRound />
              </Button>
            </DialogTrigger>
            <DialogContent>
              <DialogTitle>Local account inventory</DialogTitle>
              <DialogDescription>Sign in to use your saved account inventory in the Builder.</DialogDescription>
              <form className="grid gap-3" onSubmit={event => {
                event.preventDefault()
                login.mutate(event.currentTarget)
              }}>
                <label htmlFor="account-username">Username</label>
                <Input id="account-username" name="username" autoComplete="username" maxLength={64} required />
                <label htmlFor="account-password">Password</label>
                <Input id="account-password" name="password" type="password" autoComplete="current-password"
                  maxLength={256} required />
                {error && <p role="alert">{error.message}</p>}
                <Button disabled={login.isPending}>{login.isPending ? "Signing in…" : "Sign in"}</Button>
              </form>
            </DialogContent>
          </Dialog>
        )}
      </div>
      {error && !open && <p role="alert" className="col-span-full text-right text-sm text-[var(--error)]">{error.message}</p>}
      {notice && !open && <p role="status" className="col-span-full text-right text-sm">{notice}</p>}
    </>
  )
}
