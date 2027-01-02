import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { UserRound } from "lucide-react"
import { useCallback, useEffect, useLayoutEffect, useRef, useState } from "react"
import { Button } from "@/components/ui/button"
import { Dialog, DialogContent, DialogDescription, DialogTitle, DialogTrigger } from "@/components/ui/dialog"
import { AccountChanged, ApiError, createApi, type Inventory, type InventoryRow, type Session } from "./api"
import type { Config } from "./config"
import { compareRows, guestRows, readGuestRows } from "./guestInventory"
import { accountSession, inventoryKey, workspaceQueries } from "./query"

type Review = { source: "guest" | "import"; inventory: Inventory }
type ProfileAction =
  | { type: "reviewGuest" }
  | { type: "import"; file: File }
  | { type: "download"; format: "inventory" | "account" }
  | { type: "save"; inventory: Inventory }
  | { type: "delete" }

function RowList({ rows }: { rows: InventoryRow[] }) {
  return (
    <ul className="space-y-1 break-words text-sm">
      {rows.map((row, index) => (
        <li key={index}>{row.name} · {row.kind} × {row.quantity}{row.part_id === null && " (unresolved)"}</li>
      ))}
    </ul>
  )
}

function GuestComparison({ saved, guest, save }: {
  saved: InventoryRow[]
  guest: InventoryRow[]
  save: (rows: InventoryRow[]) => void
}) {
  const entries = compareRows(saved, guest)
  const [choices, setChoices] = useState<Record<number, boolean>>({})
  if (!entries.some(entry => entry.differs)) return <p>Both copies match.</p>
  return (
    <>
      <p>Only differences are shown. Your guest copy stays on this device.</p>
      {entries.map(({ account, guest, differs }, index) => {
        if (!differs) return null
        const row = account ?? guest!
        return (
          <label key={index} className="grid gap-1 break-words">
            {row.name} · {row.kind}{row.part_id === null && " (unresolved)"}
            <select className="min-h-11 rounded-md border bg-background p-2" value={choices[index] ? "guest" : "account"}
              onChange={event => setChoices({ ...choices, [index]: event.target.value === "guest" })}>
              <option value="account">Account · {account?.quantity ?? "Remove"}</option>
              <option value="guest">Guest · {guest?.quantity ?? "Remove"}</option>
            </select>
          </label>
        )
      })}
      <Button variant="outline" onClick={() => setChoices(Object.fromEntries(
        entries.map((entry, index) => [index, entry.differs]),
      ))}>
        Use all guest quantities
      </Button>
      <Button disabled={!Object.values(choices).some(Boolean)}
        onClick={() => save(entries.map((entry, index) => choices[index] ? entry.guest : entry.account)
          .filter(row => row !== undefined))}>
        Save choices
      </Button>
    </>
  )
}

function InventoryReview({ review, saved, hosted, busy, save, cancel }: {
  review: Review
  saved: InventoryRow[]
  hosted: boolean
  busy: boolean
  save: (inventory: Inventory) => void
  cancel: () => void
}) {
  const fieldset = useRef<HTMLFieldSetElement>(null)
  useLayoutEffect(() => {
    fieldset.current?.querySelector<HTMLElement>("select, button:not(:disabled)")?.focus()
  }, [])
  return (
    <fieldset ref={fieldset} disabled={busy} className="grid min-w-0 gap-3">
      <legend className="mb-3 font-semibold">{review.source === "guest" ? "Guest copy preview" : "Review account import"}</legend>
      {hosted && review.source === "guest" ? (
        <GuestComparison saved={saved} guest={review.inventory.rows}
          save={rows => save({ version: review.inventory.version, rows })} />
      ) : (
        <>
          <p>Replace the saved inventory? Omitted parts will be removed.</p>
          <RowList rows={review.inventory.rows} />
          <Button onClick={() => save(review.inventory)}>
            {review.source === "guest" ? "Save inventory to account" : "Confirm account import"}
          </Button>
        </>
      )}
      <Button variant="outline" onClick={cancel}>Cancel</Button>
    </fieldset>
  )
}

function DeleteConfirmation({ busy, error, cancel, confirm }: {
  busy: boolean
  error: Error | null
  cancel: () => void
  confirm: () => void
}) {
  return (
    <>
      <DialogTitle>Delete your BeyBuilder account?</DialogTitle>
      <DialogDescription>
        This permanently deletes your saved inventory and account link and signs you out on every device.
        Signing in again can create an empty account. Your guest copy, downloads, Google account and Firebase
        profile stay separate. Encrypted backups may retain data for up to seven days.
      </DialogDescription>
      {error && <p role="alert">{error instanceof ApiError && error.status >= 400
        ? error.message : "Deletion unconfirmed. Reload to check your session or contact Support."}</p>}
      <Button autoFocus variant="outline" disabled={busy} onClick={cancel}>Cancel</Button>
      <Button variant="destructive" disabled={busy} onClick={confirm}>
        {busy ? "Deleting account…" : "Permanently delete account"}
      </Button>
    </>
  )
}

export function Profile({ config, session, endSession, recheckSession, onDeleted, logout, signingOut, reviewOnLogin }: {
  config: Config
  session: Session
  endSession: (message: string) => void
  recheckSession: () => void
  onDeleted: (session: Session, message: string) => void
  logout: () => void
  signingOut: boolean
  reviewOnLogin: boolean
}) {
  const client = useQueryClient()
  const api = createApi(config)
  const [open, setOpen] = useState(false)
  const [promptGuest, setPromptGuest] = useState(reviewOnLogin)
  const restoreDeleteFocus = useRef(false)
  const deleteButton = useRef<HTMLButtonElement>(null)
  const [deleting, setDeleting] = useState(false)
  const [review, setReview] = useState<Review | null>(null)
  const reviewTrigger = useRef<HTMLButtonElement>(null)
  const importTrigger = useRef<HTMLButtonElement>(null)
  const reloadTrigger = useRef<HTMLButtonElement>(null)
  const previousReview = useRef<Review | null>(null)
  const file = useRef<HTMLInputElement>(null)
  const requests = useRef<AbortController | null>(null)
  useLayoutEffect(() => {
    const controller = new AbortController()
    requests.current = controller
    return () => controller.abort()
  }, [session])
  const current = useCallback(() => {
    return client.getQueryData(accountSession(config).queryKey) === session
  }, [client, config, session])
  const key = inventoryKey(config, session.username)
  const [needsReload, setNeedsReload] = useState(false)
  const inventory = useQuery({
    queryKey: key,
    queryFn: ({ signal }) => api.inventory(session, signal),
    enabled: open && !signingOut,
    networkMode: "always",
  })
  const saved = needsReload ? undefined : inventory.data
  const action = useMutation({
    mutationFn: async (operation: ProfileAction) => {
      const signal = requests.current?.signal
      if (!signal || signal.aborted || !current()) return
      switch (operation.type) {
        case "reviewGuest": return reviewGuest()
        case "import": return importBackup(operation.file, signal)
        case "download": return download(operation.format, signal)
        case "save": return save(operation.inventory, signal)
        case "delete":
          // A committed deletion must be reconciled even if a refresh remounts the profile.
          await api.deleteAccount(session)
          onDeleted(session, "Account deleted. All devices signed out.")
      }
    },
    gcTime: 0,
    onError: (error, operation) => {
      if (error instanceof ApiError && error.status === 403 && current()) recheckSession()
      if (operation.type === "save" && !(error instanceof ApiError && error.status === 429)) setReview(null)
    },
  })
  const expired = [inventory.error, action.error].some(error =>
    error instanceof AccountChanged || (error instanceof ApiError && error.status === 401))
  useLayoutEffect(() => {
    if (expired && current()) {
      endSession(deleting ? "Session ended. Contact Support to confirm deletion." : "Session ended. Sign in again.")
    }
  }, [current, deleting, endSession, expired])
  const busy = inventory.isFetching || action.isPending || signingOut
  useLayoutEffect(() => {
    if (busy) return
    if (previousReview.current && !review && open) {
      const trigger = previousReview.current.source === "guest" ? reviewTrigger : importTrigger
      const target = trigger.current ?? reloadTrigger.current
      target?.focus()
    }
    previousReview.current = review
  }, [busy, open, review])
  const { mutate } = action
  useEffect(() => {
    if (!promptGuest) return
    if (!open) {
      try {
        if (readGuestRows(true).length) setOpen(true)
        else setPromptGuest(false)
      } catch {
        setPromptGuest(false)
      }
    } else if (saved && !busy) {
      setPromptGuest(false)
      mutate({ type: "reviewGuest" })
    }
  }, [promptGuest, open, saved, busy, mutate])
  useLayoutEffect(() => {
    if (!deleting && restoreDeleteFocus.current) {
      restoreDeleteFocus.current = false
      deleteButton.current?.focus()
    }
  }, [deleting])

  function cancelDeletion() {
    restoreDeleteFocus.current = true
    action.reset()
    setDeleting(false)
  }
  const { refetch } = inventory
  useEffect(() => {
    if (!open || busy || review || deleting || needsReload) return
    function refresh() {
      if (!document.hidden) void refetch()
    }
    document.addEventListener("visibilitychange", refresh)
    return () => document.removeEventListener("visibilitychange", refresh)
  }, [open, busy, review, deleting, needsReload, refetch])
  const rows = saved?.rows.filter(row => row.quantity || row.part_id === null) ?? []

  async function reviewGuest() {
    if (!saved) return
    const { parts } = await client.fetchQuery(workspaceQueries(config, session.username).catalog)
    if (!current()) return
    setReview({ source: "guest", inventory: { version: saved.version, rows: guestRows(config.hosted, parts) } })
  }

  async function importBackup(backup: File, signal: AbortSignal) {
    if (backup.size > 4 * 1024 ** 2 + 192 * 1024) throw new Error("Choose a smaller inventory backup.")
    const text = await backup.text()
    if (!current() || signal.aborted) return
    const preview = await api.previewBackup(session, JSON.parse(text), signal)
    if (!current()) return
    if (preview.version !== saved?.version) {
      await inventory.refetch()
      throw new Error("Your account changed. Review the updated inventory and import again.")
    }
    const { parts } = await client.fetchQuery(workspaceQueries(config, session.username).catalog)
    if (!current()) return
    const catalog = new Map(parts.map(part => [part.id, part]))
    const rows = preview.rows.map(row => {
      if (row.part_id === null) return row
      const part = catalog.get(row.part_id)
      if (!part || part.kind !== row.kind) throw new Error("Reload the catalog before reviewing this backup.")
      return { ...row, name: part.name }
    })
    setReview({ source: "import", inventory: { version: preview.version, rows } })
  }

  async function download(format: "inventory" | "account", signal: AbortSignal) {
    const data = format === "inventory"
      ? await api.exportInventory(session, signal)
      : await api.exportAccount(session, signal)
    if (!current()) return
    const json = JSON.stringify(data, null, format === "inventory" ? 0 : 2)
    const url = URL.createObjectURL(new Blob([json], { type: "application/json" }))
    const link = document.createElement("a")
    link.href = url
    link.download = `${data.format}.json`
    link.click()
    setTimeout(() => URL.revokeObjectURL(url), 1000)
  }

  async function save(replacement: Inventory, signal: AbortSignal) {
    try {
      const result = await api.saveInventory(session, replacement, signal)
      if (!current()) return
      client.setQueryData(key, result)
      setReview(null)
    } catch (error) {
      if (!current() || error instanceof AccountChanged ||
        (error instanceof ApiError && [401, 403, 429].includes(error.status))) throw error
      if (error instanceof ApiError && (error.status < 400 || error.status >= 500 || error.status === 408)) {
        setNeedsReload(true)
        throw new Error("Replacement unconfirmed. Reload saved inventory before trying again.")
      }
      const refreshed = await inventory.refetch()
      if (current() && !refreshed.isSuccess) setNeedsReload(true)
      throw error
    }
  }

  if (expired) return null
  return (
    <Dialog open={open} onOpenChange={next => {
      if (action.isPending || signingOut) return
      setPromptGuest(false)
      setOpen(next)
      setDeleting(false)
      setReview(null)
      action.reset()
    }}>
      <DialogTrigger asChild>
        <Button variant="outline" size="icon" aria-label="Profile"><UserRound /></Button>
      </DialogTrigger>
      <DialogContent className="min-w-0 grid-cols-[minmax(0,1fr)]" role={deleting ? "alertdialog" : "dialog"}
        showCloseButton={!deleting} onEscapeKeyDown={event => {
          if (deleting) {
            event.preventDefault()
            if (!busy) cancelDeletion()
          }
        }}>
        {deleting ? (
          <DeleteConfirmation busy={busy} error={action.error} cancel={cancelDeletion}
            confirm={() => action.mutate({ type: "delete" })} />
        ) : (
          <>
            <DialogTitle>Profile</DialogTitle>
            <DialogDescription className="break-words">
              {config.hosted ? `Google account · ${session.username.slice(0, 8)}` : `Signed in as ${session.username}`}
            </DialogDescription>
            {inventory.isFetching && <p role="status">Loading saved inventory…</p>}
            {needsReload && !action.error && <p role="alert">Reload saved inventory before trying again.</p>}
            {(action.error || inventory.error) && <p role="alert">{(action.error || inventory.error)?.message}</p>}
            {review && saved ? (
              <InventoryReview review={review} saved={rows} hosted={config.hosted} busy={busy}
                save={inventory => action.mutate({ type: "save", inventory })} cancel={() => {
                  action.reset()
                  setReview(null)
                }} />
            ) : (
              <>
                {saved && !inventory.isError && (
                  <>
                    <p>Saved account inventory · {rows.reduce((sum, row) => sum + row.quantity, 0)} copies
                      · {rows.filter(row => row.part_id === null).length} unresolved rows</p>
                    {rows.length > 0 && <details><summary>View inventory rows</summary><RowList rows={rows} /></details>}
                    {!config.lanSync && <Button ref={reviewTrigger} variant="outline" disabled={busy}
                      onClick={() => action.mutate({ type: "reviewGuest" })}>Review guest copy</Button>}
                    {config.hosted && (
                      <>
                        <Button variant="outline" disabled={busy}
                          onClick={() => action.mutate({ type: "download", format: "inventory" })}>Export inventory</Button>
                        <Button ref={importTrigger} variant="outline" disabled={busy}
                          onClick={() => file.current?.click()}>Import to account</Button>
                        <input type="file" ref={file} hidden accept=".json,application/json" onChange={event => {
                          const selected = event.target.files?.[0]
                          event.target.value = ""
                          if (selected) action.mutate({ type: "import", file: selected })
                        }} />
                        <details open={restoreDeleteFocus.current} className="space-y-3">
                          <summary className="cursor-pointer font-medium">Account data and deletion</summary>
                          <p className="text-sm text-muted-foreground">
                            This private JSON includes your identity, inventory and device expiry dates.
                          </p>
                          <Button variant="outline" disabled={busy}
                            onClick={() => action.mutate({ type: "download", format: "account" })}>Download account data</Button>
                          <Button ref={deleteButton} variant="destructive" className="ml-2" disabled={busy} onClick={() => {
                            action.reset()
                            setDeleting(true)
                          }}>Delete account</Button>
                        </details>
                      </>
                    )}
                  </>
                )}
                <Button ref={reloadTrigger} variant="outline" disabled={busy} onClick={async () => {
                  action.reset()
                  const result = await inventory.refetch()
                  if (result.isSuccess && current()) setNeedsReload(false)
                }}>Reload saved inventory</Button>
                <Button variant="outline" disabled={action.isPending || signingOut} onClick={logout}>
                  {signingOut ? "Signing out…" : "Sign out"}
                </Button>
              </>
            )}
          </>
        )}
      </DialogContent>
    </Dialog>
  )
}
