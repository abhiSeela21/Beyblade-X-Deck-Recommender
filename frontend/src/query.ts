import { QueryClient, queryOptions } from "@tanstack/react-query"
import { createApi, type ExplorerPath } from "./api"
import type { Config } from "./config"

export function createQueryClient() {
  return new QueryClient({
    defaultOptions: {
      queries: {
        retry: false,
        retryOnMount: false,
        refetchOnWindowFocus: false,
        refetchOnReconnect: false,
      },
      mutations: { retry: false, networkMode: "always" },
    },
  })
}

export function accountSession(config: Config) {
  return queryOptions({
    queryKey: [config.hosted ? "hosted" : "local", "session"],
    queryFn: ({ signal }) => createApi(config).session(signal),
    networkMode: "always",
  })
}

export function inventoryKey(config: Config, username: string) {
  return ["inventory", config.hosted, username] as const
}

export function workspaceQueries(config: Config, accountId: string | null) {
  const api = createApi(config)
  const scope = { hosted: config.hosted, lanSync: config.lanSync, accountId }

  return {
    evidence: queryOptions({
      queryKey: [scope, "evidence"],
      queryFn: ({ signal }) => api.evidence(signal),
      networkMode: "always",
    }),
    catalog: queryOptions({
      queryKey: [scope, "parts"],
      queryFn: ({ signal }) => api.parts(signal),
      // Let offline requests reach the explicit retry UI instead of pausing indefinitely.
      networkMode: "always",
      staleTime: Infinity,
    }),
    explorer(path: ExplorerPath, filters: URLSearchParams) {
      // Capture the request and key together before the caller changes filters.
      const params = new URLSearchParams(filters)
      return queryOptions({
        queryKey: [scope, "explorer", path, params.toString()],
        queryFn: ({ signal }) => api.explorer(path, params, signal),
        networkMode: "always",
      })
    },
  }
}
