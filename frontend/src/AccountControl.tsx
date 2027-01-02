import { useMutation, useQueryClient, type UseQueryResult } from "@tanstack/react-query"
import { UserRound } from "lucide-react"
import { Button } from "@/components/ui/button"
import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from "react"
import { Dialog, DialogContent, DialogDescription, DialogTitle, DialogTrigger } from "@/components/ui/dialog"
import { Input } from "@/components/ui/input"
import { ApiError, createApi, type Session } from "./api"
import { accountSession } from "./query"
import type { Config } from "./config"
import { googleSignIn } from "./google"
import { ThemeControl } from "./ThemeControl"
import { Profile } from "./Profile"

const sessionChannel = "deck-scout-session"

type LogoutAttempt = {
  owner: string
  sessionGeneration: number
  initiatingSession: Session | null | undefined
}

export function AccountControl({ config, session }: {
  config: Config
  session: UseQueryResult<Session | null>
}) {
  const client = useQueryClient()
  const [open, setOpen] = useState(false)
  const [notice, setNotice] = useState("")
  const [retryOwner, setRetryOwner] = useState<string | null>(null)
  const channel = useRef<BroadcastChannel | null>(null)
  const [reviewGuest, setReviewGuest] = useState(false)
  const controls = useRef<HTMLDivElement>(null)
  const generation = useRef(0)
  const sessionKey = useMemo(() => accountSession(config).queryKey, [config])
  const cancelSessionRead = useCallback(() => {
    void client.cancelQueries({ queryKey: sessionKey })
  }, [client, sessionKey])
  const clearSession = useCallback(() => {
    generation.current++
    setReviewGuest(false)
    cancelSessionRead()
    client.setQueryData<Session | null>(sessionKey, null)
  }, [client, sessionKey, cancelSessionRead])
  function endSession(message: string, retry: string | null = null) {
    clearSession()
    login.reset()
    setRetryOwner(retry)
    setNotice(message)
    channel.current?.postMessage("changed")
  }
  function matchesSession(attempt: LogoutAttempt) {
    return attempt.sessionGeneration === generation.current && client.getQueryData(sessionKey) === attempt.initiatingSession
  }
  function reconcileSessionEnd(original: Session, message: string, deleted = false) {
    const current = client.getQueryData<Session | null>(sessionKey)
    // A late Set-Cookie can clear a newer login. Deletion also revokes every device for this owner.
    const changed = current && current.csrf_token !== original.csrf_token
    endSession(message)
    if (!current || changed) {
      if (changed && (!deleted || current.username !== original.username)) setNotice("")
      void session.refetch()
    }
  }
  const logout = useMutation({
    mutationFn: async (attempt: LogoutAttempt) => {
      const api = createApi(config)
      const active = retryOwner ? await api.session() : attempt.initiatingSession
      if (!matchesSession(attempt)) return
      if (active && active.username !== attempt.owner) return active
      // Let the write settle so an intervening refresh can be reconciled with the server result.
      if (active) {
        try {
          await api.logout(active)
        } catch (error) {
          return { failed: active, error }
        }
      }
      return { signedOut: active }
    },
    gcTime: 0,
    onSuccess: (result, attempt) => {
      if (!result) return
      if ("failed" in result && result.failed) {
        const current = client.getQueryData<Session | null>(sessionKey)
        if (current && current.csrf_token !== result.failed.csrf_token) return
        if (result.error instanceof ApiError && result.error.status === 401) endSession("Session ended.")
        else endSession("Sign-out unconfirmed. Retry before leaving this device.", result.failed.username)
      } else if ("signedOut" in result) {
        if (matchesSession(attempt)) endSession("Signed out.")
        else if (result.signedOut) reconcileSessionEnd(result.signedOut, "Signed out.")
      } else if ("username" in result && matchesSession(attempt)) {
        setRetryOwner(null)
        setNotice("")
        client.setQueryData(sessionKey, result)
      }
    },
    onError: (error, attempt) => {
      if (!matchesSession(attempt)) return
      if (error instanceof ApiError && error.status === 401) endSession("Session ended.")
      else endSession("Sign-out unconfirmed. Retry before leaving this device.", attempt.owner)
    },
    onSettled: (): void => logout.reset(),
  })
  function signOut(owner: string) {
    logout.mutate({ owner, sessionGeneration: generation.current, initiatingSession: session.data })
  }
  const login = useMutation({
    gcTime: 0,
    mutationFn: async (form?: HTMLFormElement) => {
      const sessionGeneration = generation.current
      if (!form) return { account: await googleSignIn(config), sessionGeneration }
      const fields = new FormData(form)
      const password = form.elements.namedItem("password")
      if (password instanceof HTMLInputElement) password.value = ""
      const account = await createApi(config).localLogin(String(fields.get("username")), String(fields.get("password")))
      return { account, sessionGeneration }
    },
    onSuccess: ({ account, sessionGeneration }) => {
      cancelSessionRead()
      setOpen(false)
      setNotice("")
      channel.current?.postMessage("changed")
      if (sessionGeneration !== generation.current) {
        login.reset()
        void session.refetch()
        return
      }
      setReviewGuest(config.hosted)
      client.setQueryData(sessionKey, account)
      login.reset()
    },
  })
  const { refetch } = session
  const previousControl = useRef(session.data)
  useLayoutEffect(() => {
    if (previousControl.current !== session.data && document.activeElement === document.body) {
      controls.current?.querySelector<HTMLButtonElement>("button")?.focus()
    }
    if (!session.isFetching) previousControl.current = session.data
  }, [session.data, session.isFetching])
  useEffect(() => {
    channel.current = typeof BroadcastChannel === "undefined" ? null : new BroadcastChannel(sessionChannel)
    function refresh() {
      if (retryOwner && !logout.isPending) return
      setRetryOwner(null)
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
    if (channel.current) channel.current.onmessage = refresh
    window.addEventListener("pageshow", onPageShow)
    document.addEventListener("visibilitychange", onVisibility)
    return () => {
      channel.current?.close()
      channel.current = null
      window.removeEventListener("pageshow", onPageShow)
      document.removeEventListener("visibilitychange", onVisibility)
    }
  }, [clearSession, refetch, session.data, retryOwner, logout.isPending])
  const error = session.data ? null : login.error || session.error
  return (
    <>
      <div className="flex justify-end gap-2">
        <ThemeControl />
        <div ref={controls}>
          {retryOwner ? (
            <Button disabled={logout.isPending} onClick={() => signOut(retryOwner)}>Retry sign-out</Button>
          ) : session.data ? (
            <Profile config={config} session={session.data} key={session.data.csrf_token}
              reviewOnLogin={reviewGuest} endSession={endSession}
              onDeleted={(original, message) => reconcileSessionEnd(original, message, true)}
              logout={() => signOut(session.data!.username)} signingOut={logout.isPending} />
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
      </div>
      {error && !open && <p role="alert" className="col-span-full text-right text-sm text-[var(--error)]">{error.message}</p>}
      {notice && !open && <p role="status" className="col-span-full text-right text-sm">{notice}</p>}
    </>
  )
}
