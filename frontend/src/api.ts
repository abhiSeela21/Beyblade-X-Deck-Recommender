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
    let response: Response
    try {
      response = await fetch(path, {
        method, signal,
        credentials: config.hosted ? "omit" : "same-origin",
        headers: body === undefined ? undefined : { "Content-Type": "application/json" },
        body: body === undefined ? undefined : JSON.stringify(body),
      })
    } catch (error) {
      if (signal?.aborted) throw error
      throw new ApiError("Could not reach BeyBuilder. Check your connection.", 0, null)
    }
    let data
    try {
      data = await response.json()
    } catch (error) {
      if (signal?.aborted) throw error
      throw new ApiError("BeyBuilder returned an unreadable response.", response.status, null)
    }
    if (!response.ok) {
      const message = typeof data?.detail === "string" && data.detail
      throw new ApiError(message || "BeyBuilder could not complete the request.", response.status, data)
    }
    return data
  }

  return {
    async parts(signal?: AbortSignal) {
      const data = await request<{parts: Part[]}>(prefix + "/parts", "GET", undefined, signal)
      if (!Array.isArray(data?.parts) || !data.parts.every(part =>
        Number.isSafeInteger(part?.id) && part.id > 0 && roles.includes(part.kind) &&
        typeof part.name === "string" && (part.catalog_name == null || typeof part.catalog_name === "string") &&
        (part.aliases === undefined ||
          (Array.isArray(part.aliases) && part.aliases.every(alias => typeof alias === "string")))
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
    explorer: <T>(path: string, params: URLSearchParams, signal?: AbortSignal) =>
      request<T>(`/api/meta/${path}?${params}`, "GET", undefined, signal),
  }
}

export type Api = ReturnType<typeof createApi>
