import type { Config } from "./config"

export const roles = ["blade", "ratchet", "bit", "lockChip", "assistBlade", "overBlade"] as const
export type Role = typeof roles[number]
export type Part = {
  id: number
  kind: Role
  name: string
  aliases?: string[]
  catalog_name?: string | null
  configuration: string
  assembly_supported: boolean
}

export type BuildRequest = {
  inventory: { part_id: number; quantity: number }[]
  ruleset: string
  allow_provisional: boolean
}

export class ApiError extends Error {
  constructor(message: string, readonly status: number, readonly data: unknown) {
    super(message)
  }
}

export class AccountChanged extends ApiError {
  constructor() {
    super("The signed-in account changed.", 409, null)
  }
}

export type Session = { username: string; csrf_token: string }
export type InventoryRow = { part_id: number | null; kind: string; name: string; quantity: number }
export type Inventory = { version: number; rows: InventoryRow[] }
type Snapshot = { version: number; rows: (InventoryRow & { version: number })[] }
type BackupRow = Omit<InventoryRow, "part_id"> & { unresolved?: boolean }
type InventoryBackup = { format: "deck-scout-account-inventory"; version: 1; rows: BackupRow[] }
type AccountData = {
  format: "deck-scout-account-data"
  version: 1
  account_id: string
  firebase_project: string
  firebase_uid: string
  accepted: boolean
  suspended: boolean
  inventory: Snapshot
  session_expirations: string[]
}

export function validQuantity(value: unknown): value is number {
  return typeof value === "number" && Number.isInteger(value) && value >= 0 && value <= 99
}

function validInventoryRow(row: BackupRow, hosted = true) {
  if (!row || typeof row.kind !== "string" || !row.kind || typeof row.name !== "string" || !row.name ||
    !validQuantity(row.quantity)) return false
  return !hosted || (!!row.kind.trim() && !row.kind.includes("\0") && !!row.name.trim() && !row.name.includes("\0"))
}

function validInventory(data: Inventory, hosted: boolean) {
  const ids = new Set<number>()
  return Number.isSafeInteger(data?.version) && data.version >= 0 && Array.isArray(data.rows) &&
    (!hosted || data.rows.length <= 10000) && data.rows.every(row => {
      if (!validInventoryRow(row, hosted)) return false
      if (row.part_id === null) return true
      if (!Number.isSafeInteger(row.part_id) || row.part_id <= 0 || ids.has(row.part_id)) return false
      ids.add(row.part_id)
      return true
    })
}

function validSnapshot(data: Snapshot, hosted: boolean) {
  return validInventory(data, hosted) && data.rows.every(row =>
    Number.isSafeInteger(row.version) && row.version >= 0 && row.version <= data.version)
}

function checkedSnapshot(data: Snapshot, hosted: boolean): Snapshot {
  if (!validSnapshot(data, hosted)) {
    throw new ApiError("BeyBuilder returned an invalid inventory.", 200, null)
  }
  return { version: data.version, rows: data.rows }
}

function confirmsReplacement(submitted: InventoryRow[], received: InventoryRow[]) {
  // The server canonicalizes matched labels and retains zero-quantity removal records.
  const expected = new Map<string, number>()
  function identity(row: InventoryRow) {
    return row.part_id === null
      ? JSON.stringify([row.kind, row.name, row.quantity])
      : JSON.stringify([row.part_id, row.quantity])
  }
  for (const row of submitted) {
    const key = identity(row)
    expected.set(key, (expected.get(key) ?? 0) + 1)
  }
  for (const row of received) {
    const key = identity(row)
    const count = expected.get(key)
    if (!count) {
      if (row.part_id !== null && row.quantity === 0) continue
      return false
    }
    if (count === 1) expected.delete(key)
    else expected.set(key, count - 1)
  }
  return expected.size === 0
}

function onlyFields(value: object, fields: string[]) {
  return Object.keys(value).every(key => fields.includes(key))
}

function validBackup(data: InventoryBackup) {
  return data?.format === "deck-scout-account-inventory" && data.version === 1 &&
    onlyFields(data, ["format", "version", "rows"]) && Array.isArray(data.rows) && data.rows.length <= 10000 &&
    data.rows.every(row => validInventoryRow(row) && onlyFields(row, ["kind", "name", "quantity", "unresolved"]) &&
      [...row.kind].length <= 80 && [...row.name].length <= 250 &&
      (row.unresolved === undefined || typeof row.unresolved === "boolean") &&
      (row.quantity > 0 || row.unresolved === true))
}

function validAccountData(data: AccountData, session: Session) {
  return data?.format === "deck-scout-account-data" && data.version === 1 &&
    onlyFields(data, ["format", "version", "account_id", "firebase_project", "firebase_uid", "accepted",
      "suspended", "inventory", "session_expirations"]) &&
    data.account_id === session.username && typeof data.firebase_project === "string" && !!data.firebase_project &&
    typeof data.firebase_uid === "string" && !!data.firebase_uid &&
    typeof data.accepted === "boolean" && typeof data.suspended === "boolean" &&
    Array.isArray(data.session_expirations) && data.session_expirations.every(date =>
      typeof date === "string" && Number.isFinite(Date.parse(date))) &&
    validSnapshot(data.inventory, true) && onlyFields(data.inventory, ["version", "rows"]) &&
    data.inventory.rows.every(row => onlyFields(row, ["part_id", "kind", "name", "quantity", "version"]))
}

export type ExplorerPath = "blades" | `blades/${string}` | "parts" | "combos"
export type Report = { observation_count: number; distinct_events: number }
type NamedPart = { name: string; part_id: number; aliases?: string[] }
type Build = Report & { combo_id: number; components: { name: string; role: Role }[] }
type Blade = Report & NamedPart & { top_combos: Build[] }
type PickerPart = Report & NamedPart & { role: Role }
type Combo = Report & { combo_id: number; label: string }

type ExplorerPayload = {
  role?: Role
  blades?: Blade[]
  parts?: PickerPart[]
  combos?: Combo[]
  blade?: NamedPart
  window_stats?: Report
  part?: NamedPart
}

type ExplorerResults =
  | { kind: "blades"; blades: Blade[] }
  | { kind: "parts"; parts: PickerPart[] }
  | { kind: "combos"; part: NamedPart; combos: Combo[] }
  | { kind: "details"; blade: NamedPart; window_stats: Report }

function validCount(value: number) {
  return Number.isSafeInteger(value) && value >= 0
}

function validReport(row: Report) {
  return validCount(row?.observation_count) && validCount(row?.distinct_events)
}

function validAliases(aliases: string[] | undefined) {
  return aliases === undefined || (Array.isArray(aliases) && aliases.every(alias => typeof alias === "string"))
}

function validPart(part: NamedPart) {
  return typeof part?.name === "string" && Number.isSafeInteger(part.part_id) && part.part_id > 0
    && validAliases(part.aliases)
}

function validBuild(build: Build) {
  return validReport(build) && Number.isSafeInteger(build.combo_id)
    && Array.isArray(build.components)
    && build.components.every(part => typeof part?.name === "string" && part.name.trim() && roles.includes(part.role))
    && build.components.some(part => part.role === "blade")
    && build.components.some(part => part.role === "bit")
}

function checkedExplorer(path: ExplorerPath, params: URLSearchParams, data: ExplorerPayload): ExplorerResults {
  if (path === "blades" && Array.isArray(data?.blades) && data.blades.every(blade =>
    validPart(blade) && validReport(blade) && Array.isArray(blade.top_combos)
    && blade.top_combos.every(validBuild)
  )) return { kind: "blades", blades: data.blades }

  const role = params.get("role") ?? "blade"
  if (path === "parts" && data?.role === role && roles.includes(data.role)
    && Array.isArray(data.parts) && data.parts.every(part =>
      validPart(part) && validReport(part) && part.role === role
    )
  ) return { kind: "parts", parts: data.parts }

  if (path === "combos" && data?.part && validPart(data.part) && Array.isArray(data.combos)
    && data.combos.every(combo => validReport(combo) && Number.isSafeInteger(combo.combo_id)
      && typeof combo.label === "string")
  ) return { kind: "combos", part: data.part, combos: data.combos }

  if (path.startsWith("blades/") && data?.blade && validPart(data.blade)
    && data.window_stats && validReport(data.window_stats)
  ) return { kind: "details", blade: data.blade, window_stats: data.window_stats }

  throw new ApiError("BeyBuilder returned invalid Explorer data.", 200, null)
}

function checkedSession(data: Session) {
  if (typeof data?.username !== "string" || !data.username ||
    typeof data.csrf_token !== "string" || !data.csrf_token) {
    throw new ApiError("BeyBuilder returned an invalid session.", 200, null)
  }
  return data
}

type RequestOptions = { method?: string; body?: unknown; signal?: AbortSignal }

export function createApi(config: Config) {
  const prefix = config.hosted ? "/api/guest" : ""

  async function request<T>(path: string, options: RequestOptions & { session?: Session; csrf?: string } = {}): Promise<T> {
    const { method = "GET", body, signal, session, csrf = session?.csrf_token } = options
    const account = path === "/api/account" || path.startsWith("/api/account/")
    const headers: Record<string, string> = {}
    if (body !== undefined) headers["Content-Type"] = "application/json"
    if (account) headers["X-Deck-Scout"] = "account"
    if (csrf) headers["X-CSRF-Token"] = csrf
    if (session && config.hosted) headers["X-Account-ID"] = session.username
    let response: Response
    try {
      response = await fetch(path, {
        method, signal,
        credentials: config.hosted && !account ? "omit" : "same-origin",
        headers,
        body: body === undefined ? undefined : JSON.stringify(body),
      })
    } catch (error) {
      if (signal?.aborted) throw error
      throw new ApiError("Could not reach BeyBuilder. Check your connection.", 0, null)
    }
    const endsSession = path === "/api/account/logout" || path === "/api/account"
    if (endsSession && response.status === 204) return undefined as T
    if (endsSession && response.ok) throw new ApiError("Session change unconfirmed.", response.status, null)
    let data
    try {
      data = await response.json()
    } catch (error) {
      if (signal?.aborted) throw error
      throw new ApiError("BeyBuilder returned an unreadable response.", response.status, null)
    }
    if (!response.ok) {
      if (response.status === 429) {
        const seconds = Number(response.headers.get("Retry-After"))
        const delay = Number.isSafeInteger(seconds) && seconds > 0
          ? `in ${seconds} ${seconds === 1 ? "second" : "seconds"}` : "shortly"
        throw new ApiError(`Too many requests. Try again ${delay}.`, 429, data)
      }
      const message = typeof data?.detail === "string" && data.detail
      throw new ApiError(message || "BeyBuilder could not complete the request.", response.status, data)
    }
    return data
  }

  function accountRequest<T>(session: Session, path: string, options: RequestOptions = {}) {
    return request<T>("/api/account" + path, { ...options, session })
      .catch(error => {
        // Only inventory replacement uses 409 for a version conflict.
        const replacement = path === "/inventory" && options.method === "PUT"
        if (config.hosted && !replacement && error instanceof ApiError && error.status === 409) {
          throw new AccountChanged()
        }
        throw error
      })
  }

  return {
    logout: (session: Session) => accountRequest<void>(session, "/logout", { method: "POST" }),
    deleteAccount: (session: Session) => accountRequest<void>(session, "", { method: "DELETE" }),
    async exportInventory(session: Session, signal: AbortSignal) {
      const data = await accountRequest<InventoryBackup>(session, "/inventory/export", { signal })
      if (!validBackup(data)) throw new ApiError("Could not verify the inventory backup.", 200, null)
      return data
    },
    async exportAccount(session: Session, signal: AbortSignal) {
      const data = await accountRequest<AccountData>(session, "/export", { signal })
      if (!validAccountData(data, session)) {
        throw new ApiError("Could not verify the account download.", 200, null)
      }
      return data
    },
    async inventory(session: Session, signal?: AbortSignal) {
      const data = await accountRequest<Snapshot & { username: string }>(session, "/inventory", { signal })
      if (data?.username !== session.username) throw new AccountChanged()
      return checkedSnapshot(data, config.hosted)
    },
    async previewBackup(session: Session, backup: unknown, signal: AbortSignal) {
      const data = await accountRequest<Inventory>(session, "/inventory/preview", { method: "POST", body: backup, signal })
      const source = backup as InventoryBackup
      if (!validInventory(data, true) || !Array.isArray(source?.rows) || data.rows.length !== source.rows.length ||
        !data.rows.every((row, index) => {
          const original = source.rows[index]
          return row.kind === original?.kind && row.name === original.name && row.quantity === original.quantity &&
            (!original.unresolved || row.part_id === null)
        })) {
        throw new ApiError("BeyBuilder returned an invalid inventory preview.", 200, null)
      }
      return data
    },
    async saveInventory(session: Session, inventory: Inventory, signal: AbortSignal) {
      const replacement = {
        version: inventory.version,
        rows: inventory.rows.map(({ part_id, kind, name, quantity }) => ({ part_id, kind, name, quantity })),
      }
      const data = await accountRequest<Snapshot & { username?: string }>(session, "/inventory", {
        method: "PUT", body: replacement, signal,
      })
      if (config.hosted && data?.username !== session.username) {
        throw new AccountChanged()
      }
      const snapshot = checkedSnapshot(data, config.hosted)
      if (snapshot.version !== inventory.version + 1 || !confirmsReplacement(replacement.rows, snapshot.rows)) {
        throw new ApiError("Inventory replacement unconfirmed.", 200, null)
      }
      return snapshot
    },
    async session(signal?: AbortSignal) {
      try {
        const data = await request<Session>("/api/account/session", { signal })
        return !config.hosted && data?.username === null ? null : checkedSession(data)
      } catch (error) {
        if (error instanceof ApiError && error.status === 401) return null
        throw error
      }
    },
    async localLogin(username: string, password: string) {
      return checkedSession(await request<Session>("/api/account/login", { method: "POST", body: { username, password } }))
    },
    async exchangeGoogleToken(id_token: string) {
      const challenge = await request<{ csrf_token: string }>("/api/account/csrf", { method: "POST" })
      if (typeof challenge?.csrf_token !== "string" || !challenge.csrf_token) {
        throw new ApiError("Could not confirm sign-in.", 200, null)
      }
      return checkedSession(await request<Session>(
        "/api/account/session", { method: "POST", body: { id_token }, csrf: challenge.csrf_token },
      ))
    },
    async parts(signal?: AbortSignal) {
      const data = await request<{parts: Part[]}>(prefix + "/parts", { signal })
      if (!Array.isArray(data?.parts) || !data.parts.every(part =>
        Number.isSafeInteger(part?.id) && part.id > 0 && roles.includes(part.kind) &&
        typeof part.name === "string" && (part.catalog_name == null || typeof part.catalog_name === "string") &&
        validAliases(part.aliases)
      )) {
        throw new ApiError("BeyBuilder returned an invalid part catalog.", 200, null)
      }
      return data
    },
    async evidence(signal?: AbortSignal) {
      const data = await request<{
        eligible_events: number
        last_attempt_status?: string | null
        coverage?: { pending?: number; upstream_failure?: number }
      }>(prefix + "/evidence", { signal })
      if (!Number.isSafeInteger(data?.eligible_events) || data.eligible_events < 0) {
        throw new ApiError("BeyBuilder returned invalid evidence data.", 200, null)
      }
      return data
    },
    csv: (csv_text: string) => request<unknown>(config.hosted ? "/api/guest/csv-preview" : "/inventory/import", {
      method: "POST", body: { csv_text },
    }),
    build: (body: BuildRequest) => request<unknown>(prefix + "/recommendations", { method: "POST", body }),
    async explorer(path: ExplorerPath, params: URLSearchParams, signal?: AbortSignal) {
      const filters = new URLSearchParams(params)
      const data = await request<ExplorerPayload>(`/api/meta/${path}?${filters}`, { signal })
      return checkedExplorer(path, filters, data)
    },
  }
}

export type Api = ReturnType<typeof createApi>
