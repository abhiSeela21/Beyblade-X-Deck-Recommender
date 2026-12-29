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

export function createApi(config: Config) {
  const prefix = config.hosted ? "/api/guest" : ""

  async function request<T>(path: string, method = "GET", body?: unknown, signal?: AbortSignal): Promise<T> {
    const response = await fetch(path, {
      method, signal,
      credentials: config.hosted ? "omit" : "same-origin",
      headers: body === undefined ? undefined : { "Content-Type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
    })
    const data = await response.json()
    if (!response.ok) {
      throw new ApiError(data.detail || "Please check the input and try again.", response.status, data)
    }
    return data
  }

  return {
    parts: (signal?: AbortSignal) => request<{parts: Part[]}>(prefix + "/parts", "GET", undefined, signal),
    evidence: (signal?: AbortSignal) => request<{eligible_events: number}>(prefix + "/evidence", "GET", undefined, signal),
    csv: (csv_text: string) => request<unknown>(config.hosted ? "/api/guest/csv-preview" : "/inventory/import", "POST", { csv_text }),
    build: (body: BuildRequest) => request<unknown>(prefix + "/recommendations", "POST", body),
    explorer: <T>(path: string, params: URLSearchParams, signal?: AbortSignal) =>
      request<T>(`/api/meta/${path}?${params}`, "GET", undefined, signal),
  }
}

export type Api = ReturnType<typeof createApi>
