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

function validInventoryRow(row: InventoryRow) {
  return row && typeof row.kind === "string" && row.kind.trim() && typeof row.name === "string" && row.name.trim() &&
    Number.isInteger(row.quantity) && row.quantity >= 0 && row.quantity <= 99
}

function checkedInventory(data: Inventory): Inventory {
  if (!Number.isSafeInteger(data?.version) || data.version < 0 || !Array.isArray(data.rows) ||
    !data.rows.every(row => validInventoryRow(row) &&
      (row.part_id === null || (Number.isSafeInteger(row.part_id) && row.part_id > 0)))) {
    throw new ApiError("BeyBuilder returned an invalid inventory.", 200, null)
  }
  return { version: data.version, rows: data.rows.map(({ part_id, kind, name, quantity }) =>
    ({ part_id, kind, name, quantity })) }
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

export function createApi(config: Config) {
  const prefix = config.hosted ? "/api/guest" : ""

  async function request<T>(
    path: string, method = "GET", body?: unknown, signal?: AbortSignal, csrf?: string, owner?: string,
  ): Promise<T> {
    const account = path === "/api/account" || path.startsWith("/api/account/")
    const headers: Record<string, string> = {}
    if (body !== undefined) headers["Content-Type"] = "application/json"
    if (account) headers["X-Deck-Scout"] = "account"
    if (csrf) headers["X-CSRF-Token"] = csrf
    if (owner && config.hosted) headers["X-Account-ID"] = owner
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

  function accountRequest<T>(session: Session, path: string, method = "GET", body?: unknown, signal?: AbortSignal) {
    return request<T>("/api/account" + path, method, body, signal, session.csrf_token, session.username)
      .catch(error => {
        // Only inventory replacement uses 409 for a version conflict.
        if (config.hosted && method !== "PUT" && error instanceof ApiError && error.status === 409) {
          throw new AccountChanged()
        }
        throw error
      })
  }

  return {
    logout: (session: Session) => accountRequest<void>(session, "/logout", "POST"),
    deleteAccount: (session: Session) => accountRequest<void>(session, "", "DELETE"),
    async exportAccount(session: Session, inventoryOnly: boolean, signal: AbortSignal) {
      const path = inventoryOnly ? "/inventory/export" : "/export"
      const data = await accountRequest<{
        format: string; version: number; account_id?: string; rows?: InventoryRow[]; inventory?: Inventory
        session_expirations?: string[]; firebase_uid?: string
      }>(
        session, path, "GET", undefined, signal,
      )
      const format = inventoryOnly ? "deck-scout-account-inventory" : "deck-scout-account-data"
      if (data?.format !== format || data.version !== 1 || (inventoryOnly
        ? !Array.isArray(data.rows) || !data.rows.every(validInventoryRow)
        : data.account_id !== session.username || typeof data.firebase_uid !== "string" ||
          !Array.isArray(data.session_expirations) || !data.inventory)) {
        throw new ApiError("Could not verify the account download.", 200, null)
      }
      if (data.inventory) checkedInventory(data.inventory)
      return data
    },
    async inventory(session: Session, signal?: AbortSignal) {
      const data = await accountRequest<Inventory & { username: string }>(session, "/inventory", "GET", undefined, signal)
      if (data?.username !== session.username) throw new AccountChanged()
      return checkedInventory(data)
    },
    async previewBackup(session: Session, backup: unknown, signal: AbortSignal) {
      return checkedInventory(await accountRequest<Inventory>(session, "/inventory/preview", "POST", backup, signal))
    },
    async saveInventory(session: Session, inventory: Inventory, signal: AbortSignal) {
      const data = await accountRequest<Inventory & { username?: string }>(session, "/inventory", "PUT", inventory, signal)
      if (config.hosted && data?.username !== session.username) {
        throw new AccountChanged()
      }
      return checkedInventory(data)
    },
    async session(signal?: AbortSignal) {
      try {
        const data = await request<Session>("/api/account/session", "GET", undefined, signal)
        return !config.hosted && data?.username === null ? null : checkedSession(data)
      } catch (error) {
        if (error instanceof ApiError && error.status === 401) return null
        throw error
      }
    },
    async localLogin(username: string, password: string) {
      return checkedSession(await request<Session>("/api/account/login", "POST", { username, password }))
    },
    async exchangeGoogleToken(id_token: string) {
      const challenge = await request<{ csrf_token: string }>("/api/account/csrf", "POST")
      if (typeof challenge?.csrf_token !== "string" || !challenge.csrf_token) {
        throw new ApiError("Could not confirm sign-in.", 200, null)
      }
      return checkedSession(await request<Session>(
        "/api/account/session", "POST", { id_token }, undefined, challenge.csrf_token,
      ))
    },
    async parts(signal?: AbortSignal) {
      const data = await request<{parts: Part[]}>(prefix + "/parts", "GET", undefined, signal)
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
      }>(prefix + "/evidence", "GET", undefined, signal)
      if (!Number.isSafeInteger(data?.eligible_events) || data.eligible_events < 0) {
        throw new ApiError("BeyBuilder returned invalid evidence data.", 200, null)
      }
      return data
    },
    csv: (csv_text: string) => request<unknown>(config.hosted ? "/api/guest/csv-preview" : "/inventory/import", "POST", { csv_text }),
    build: (body: BuildRequest) => request<unknown>(prefix + "/recommendations", "POST", body),
    async explorer(path: ExplorerPath, params: URLSearchParams, signal?: AbortSignal) {
      const filters = new URLSearchParams(params)
      const data = await request<ExplorerPayload>(`/api/meta/${path}?${filters}`, "GET", undefined, signal)
      return checkedExplorer(path, filters, data)
    },
  }
}

export type Api = ReturnType<typeof createApi>
