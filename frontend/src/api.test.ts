import { afterEach, expect, test, vi } from "vitest"
import { AccountChanged, createApi } from "./api"
import type { Config } from "./config"

afterEach(() => vi.unstubAllGlobals())

test.each([true, false])("routes the catalog and explicit actions in hosted=%s", async hosted => {
  const fetch = vi.fn(async () => Response.json({ parts: [], blades: [] }))
  vi.stubGlobal("fetch", fetch)
  const api = createApi({ hosted } as Config)
  const prefix = hosted ? "/api/guest" : ""
  const body = { inventory: [{ part_id: 1, quantity: 3 }], ruleset: "fixture", allow_provisional: false }
  await api.parts()
  await api.csv("fixture")
  await api.build(body)
  await api.explorer("blades", new URLSearchParams({dataset: "eligible"}))
  expect(fetch).toHaveBeenNthCalledWith(1, prefix + "/parts", expect.objectContaining({
    credentials: hosted ? "omit" : "same-origin",
  }))
  expect(fetch).toHaveBeenNthCalledWith(2, hosted ? "/api/guest/csv-preview" : "/inventory/import",
    expect.objectContaining({method: "POST", body: JSON.stringify({csv_text:"fixture"})}))
  expect(fetch).toHaveBeenNthCalledWith(3, prefix + "/recommendations",
    expect.objectContaining({method: "POST", body: JSON.stringify(body)}))
  expect(fetch).toHaveBeenNthCalledWith(4, "/api/meta/blades?dataset=eligible", expect.anything())
})

const blade = { name: "Blade", part_id: 1, observation_count: 1, distinct_events: 1 }

test("a stale inventory replacement retains its version conflict", async () => {
  const api = createApi({ hosted: true } as Config)
  vi.stubGlobal("fetch", async () => Response.json({ detail: "Reload before saving." }, { status: 409 }))
  const save = api.saveInventory(
    { username: "fixture", csrf_token: "fixture-token" }, { version: 1, rows: [] }, new AbortController().signal,
  )
  await expect(save).rejects.not.toBeInstanceOf(AccountChanged)
  await expect(save).rejects.toMatchObject({ status: 409, message: "Reload before saving." })
})

test("requires explicit session termination and the correct owner on hosted writes", async () => {
  const api = createApi({ hosted: true } as Config)
  const session = { username: "fixture", csrf_token: "fixture-token" }
  const inventory = { version: 1, rows: [] }
  vi.stubGlobal("fetch", async () => Response.json({ ...inventory, username: "other" }))
  await expect(api.deleteAccount(session)).rejects.toThrow("unconfirmed")
  await expect(api.logout(session)).rejects.toThrow("unconfirmed")
  await expect(api.saveInventory(session, inventory, new AbortController().signal)).rejects.toThrow("changed")
  vi.stubGlobal("fetch", async () => Response.json({
    format: "deck-scout-account-inventory", version: 1, rows: [null],
  }))
  await expect(api.exportAccount(session, true, new AbortController().signal)).rejects.toThrow("verify")
})

test.each([
  ["blades", { blades: [null] }],
  ["blades", {}],
  ["blades", { blades: [{ ...blade, top_combos: [{ ...blade, combo_id: 1, components: [] }] }] }],
  ["parts", { role: "blade", parts: [{}] }],
  ["parts", { role: "blade", parts: [{ ...blade, role: "lockChip" }] }],
  ["combos", { part: { name: "Blade", part_id: 1 }, combos: {} }],
  ["blades/1", { blade: { name: "Blade", part_id: 1 }, window_stats: null }],
] as const)("rejects invalid %s responses before rendering", async (path, data) => {
  vi.stubGlobal("fetch", async () => Response.json(data))
  const api = createApi({ hosted: true } as Config)
  await expect(api.explorer(path, new URLSearchParams())).rejects.toThrow("invalid Explorer data")
})

test("rejects a picker response for a different role even when empty", async () => {
  vi.stubGlobal("fetch", async () => Response.json({ role: "blade", parts: [] }))
  const api = createApi({ hosted: true } as Config)
  await expect(api.explorer("parts", new URLSearchParams({ role: "lockChip" })))
    .rejects.toThrow("invalid Explorer data")
})
