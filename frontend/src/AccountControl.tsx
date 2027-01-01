import { useMutation, useQueryClient, type UseQueryResult } from "@tanstack/react-query"
import { UserRound } from "lucide-react"
import { Button } from "@/components/ui/button"
import { useCallback, useEffect, useRef, useState } from "react"
import { Dialog, DialogContent, DialogDescription, DialogTitle, DialogTrigger } from "@/components/ui/dialog"
import { Input } from "@/components/ui/input"
import { ApiError, createApi, type Session } from "./api"
import { accountSession } from "./query"
import type { Config } from "./config"
import { googleSignIn } from "./google"
import { ThemeControl } from "./ThemeControl"
import { Profile } from "./Profile"

const sessionChannel = "deck-scout-session"

function announceSessionChange() {
  if (typeof BroadcastChannel === "undefined") return
  const channel = new BroadcastChannel(sessionChannel)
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
  const [retryOwner, setRetryOwner] = useState<string | null>(null)
  const generation = useRef(0)
  const sessionKey = accountSession(config).queryKey
  const clearSession = useCallback(() => {
    generation.current++
    const key = accountSession(config).queryKey
    void client.cancelQueries({ queryKey: key })
    client.setQueryData<Session | null>(key, null)
  }, [client, config])
  function endSession(message: string, retry: string | null = null) {
    clearSession()
    login.reset()
    setRetryOwner(retry)
    setNotice(message)
    announceSessionChange()
  }
  const logout = useMutation({
    mutationFn: async (owner: string) => {
      const started = generation.current
      const api = createApi(config)
      const active = retryOwner ? await api.session() : session.data
      if (started !== generation.current) return
      if (active && active.username !== owner) return active
      if (active) await api.logout(active)
      return null
    },
    gcTime: 0,
    onSuccess: active => {
      if (active === undefined) return
      if (active) {
        setRetryOwner(null)
        setNotice("")
        client.setQueryData(sessionKey, active)
        return
      }
      endSession("Signed out.")
    },
    onError: (error, owner) => {
      if (error instanceof ApiError && error.status === 401) endSession("Session ended.")
      else endSession("Sign-out unconfirmed. Retry before leaving this device.", owner)
    },
  })
  const login = useMutation({
    gcTime: 0,
    mutationFn: async (form?: HTMLFormElement) => {
      const started = generation.current
      if (!form) return { account: await googleSignIn(config), started }
      const fields = new FormData(form)
      form.reset()
      const account = await createApi(config).localLogin(String(fields.get("username")), String(fields.get("password")))
      return { account, started }
    },
    onSuccess: ({ account, started }) => {
      void client.cancelQueries({ queryKey: sessionKey })
      setOpen(false)
      setNotice("")
      announceSessionChange()
      if (started !== generation.current) {
        login.reset()
        void session.refetch()
        return
      }
      client.setQueryData(sessionKey, account)
      login.reset()
    },
  })
  const { refetch } = session
  useEffect(() => {
    const channel = typeof BroadcastChannel === "undefined" ? null : new BroadcastChannel(sessionChannel)
    function refresh() {
      if (retryOwner) {
        generation.current++
        return
      }
      clearSession()
      setNotice("")
      void refetch()
    }
    function onPageShow(event: PageTransitionEvent) {
      if (event.persisted) refresh()
    }
    function onVisibility() {
      if (!document.hidden && session.data && !logout.isPending) void refetch()
    }
    if (channel) channel.onmessage = refresh
    window.addEventListener("pageshow", onPageShow)
    document.addEventListener("visibilitychange", onVisibility)
    return () => {
      channel?.close()
      window.removeEventListener("pageshow", onPageShow)
      document.removeEventListener("visibilitychange", onVisibility)
    }
  }, [clearSession, refetch, session.data, retryOwner, logout.isPending])
  const error = session.data ? null : login.error || session.error
  return (
    <>
      <div className="flex justify-end gap-2">
        <ThemeControl />
        {retryOwner ? (
          <Button disabled={logout.isPending} onClick={() => logout.mutate(retryOwner)}>Retry sign-out</Button>
        ) : session.data ? (
          <Profile config={config} session={session.data} key={session.data.csrf_token}
            endSession={endSession} logout={() => logout.mutate(session.data!.username)} signingOut={logout.isPending} />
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
                <Button disabled={login.isPending || session.isFetching}>{login.isPending ? "Signing in…" : "Sign in"}</Button>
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
