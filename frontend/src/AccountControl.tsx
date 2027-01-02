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

type LogoutResult =
  | { type: "failed"; session: Session; error: unknown }
  | { type: "signedOut"; session: Session | null | undefined }
  | { type: "replacement"; session: Session }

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
    setOpen(false)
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
  function handleLogoutFailure(error: unknown, owner: string) {
    if (error instanceof ApiError && error.status === 401) endSession("Session ended.")
    else endSession("Sign-out unconfirmed. Retry before leaving this device.", owner)
  }
  const logout = useMutation({
    mutationFn: async (attempt: LogoutAttempt): Promise<LogoutResult | undefined> => {
      const api = createApi(config)
      const active = retryOwner ? await api.session() : attempt.initiatingSession
      if (!matchesSession(attempt)) return
      if (active && active.username !== attempt.owner) return { type: "replacement", session: active }
      // Let the write settle so an intervening refresh can be reconciled with the server result.
      if (active) {
        try {
          await api.logout(active)
        } catch (error) {
          return { type: "failed", session: active, error }
        }
      }
      return { type: "signedOut", session: active }
    },
    gcTime: 0,
    onSuccess: (result, attempt) => {
      if (!result) return
      if (result.type === "failed") {
        const current = client.getQueryData<Session | null>(sessionKey)
        if (current && current.csrf_token !== result.session.csrf_token) return
        handleLogoutFailure(result.error, result.session.username)
      } else if (result.type === "signedOut") {
        if (matchesSession(attempt)) endSession("Signed out.")
        else if (result.session) reconcileSessionEnd(result.session, "Signed out.")
      } else if (matchesSession(attempt)) {
        setRetryOwner(null)
        setNotice("")
        client.setQueryData(sessionKey, result.session)
      }
    },
    onError: (error, attempt) => {
      if (!matchesSession(attempt)) return
      handleLogoutFailure(error, attempt.owner)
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
  const control = retryOwner ? "retry-logout" : session.isError ? "retry-session" : session.data?.csrf_token ?? "login"
  const previousControl = useRef(control)
  useLayoutEffect(() => {
    if (previousControl.current !== control && document.activeElement === document.body) {
      controls.current?.querySelector<HTMLButtonElement>("button")?.focus()
    }
    if (!session.isFetching) previousControl.current = control
  }, [control, session.isFetching])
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
  const error = session.data ? null : login.error
  return (
    <>
      <div className="flex justify-end gap-2">
        <ThemeControl />
        <div ref={controls}>
          {retryOwner ? (
            <Button aria-disabled={logout.isPending} className="aria-disabled:opacity-50"
              onClick={() => { if (!logout.isPending) signOut(retryOwner) }}>Retry sign-out</Button>
          ) : session.isError ? (
            <Button variant="outline" aria-disabled={session.isFetching} className="aria-disabled:opacity-50"
              onClick={() => { if (!session.isFetching) void refetch() }}>Retry session</Button>
          ) : session.data ? (
            <Profile config={config} session={session.data} key={session.data.csrf_token}
              reviewOnLogin={reviewGuest} endSession={endSession}
              recheckSession={() => {
                clearSession()
                setNotice("Account request denied. Check your session before trying again.")
                void refetch()
              }}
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
                  <Input className="h-11" id="account-username" name="username" autoComplete="username" maxLength={64} required />
                  <label htmlFor="account-password">Password</label>
                  <Input className="h-11" id="account-password" name="password" type="password" autoComplete="current-password"
                    maxLength={256} required />
                  {error && <p role="alert">{error.message}</p>}
                  <Button disabled={login.isPending || session.isFetching}>{login.isPending ? "Signing in…" : "Sign in"}</Button>
                </form>
              </DialogContent>
            </Dialog>
          )}
        </div>
      </div>
      {(session.error || (error && !open)) && (
        <p role="alert" className="col-span-full text-right text-sm text-[var(--error)]">
          {(session.error || error)?.message}
        </p>
      )}
      {notice && !open && <p role="status" className="col-span-full text-right text-sm">{notice}</p>}
    </>
  )
}
