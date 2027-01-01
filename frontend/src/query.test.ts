import { MutationObserver } from "@tanstack/react-query"
import { afterEach, expect, test, vi } from "vitest"
import type { Config } from "./config"
import { createQueryClient, workspaceQueries } from "./query"

const hosted = { hosted: true, lanSync: false } as Config

afterEach(() => vi.unstubAllGlobals())

test("isolates cached catalogs by mode and account", async () => {
  const client = createQueryClient()
  const fetch = vi.fn(async () => Response.json({ parts: [] }))
  vi.stubGlobal("fetch", fetch)
  const guest = workspaceQueries(hosted, null)
  await client.fetchQuery(guest.catalog)
  await client.fetchQuery(guest.catalog)
  expect(fetch).toHaveBeenCalledTimes(1)

  for (const identity of ["alice", "bob"]) {
    const account = workspaceQueries(hosted, identity)
    expect(client.getQueryData(account.catalog.queryKey)).toBeUndefined()
    await client.fetchQuery(account.catalog)
  }
  const local = workspaceQueries({ ...hosted, hosted: false }, null)
  await client.fetchQuery(local.catalog)
  expect(fetch).toHaveBeenCalledTimes(4)
})

test("keeps Explorer responses tied to the original filters and identity", async () => {
  const client = createQueryClient()
  const fetch = vi.fn(async (url: string) => Response.json({
    part: { name: url, part_id: 1 }, combos: [],
  }))
  vi.stubGlobal("fetch", fetch)
  const queries = workspaceQueries(hosted, "alice")
  const filters = new URLSearchParams({ role: "blade", page: "1" })
  const first = queries.explorer("combos", filters)
  filters.set("page", "2")
  const second = queries.explorer("combos", filters)
  await client.fetchQuery(first)
  await client.fetchQuery(second)
  expect(client.getQueryData(first.queryKey)).toMatchObject({ part: { name: "/api/meta/combos?role=blade&page=1" } })
  expect(client.getQueryData(second.queryKey)).toMatchObject({ part: { name: "/api/meta/combos?role=blade&page=2" } })
  const other = workspaceQueries(hosted, "bob").explorer("combos", filters)
  expect(client.getQueryData(other.queryKey)).toBeUndefined()
})

test("a failed mutation runs once and is never queued for retry", async () => {
  const client = createQueryClient()
  const write = vi.fn(async () => { throw new Error("Save unconfirmed") })
  const mutation = new MutationObserver(client, { mutationFn: write })
  await expect(mutation.mutate()).rejects.toThrow("Save unconfirmed")
  await client.resumePausedMutations()
  expect(write).toHaveBeenCalledTimes(1)
})
