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

test("preserves local unresolved rows with legacy labels and rejects them for hosted snapshots", async () => {
  const session = { username: "fixture", csrf_token: "fixture-token" }
  const inventory = { version: 1, rows: [{ part_id: null, kind: " ", name: "Unknown\0", quantity: 1, version: 1 }] }
  vi.stubGlobal("fetch", async () => Response.json({ ...inventory, username: session.username }))
  await expect(createApi({ hosted: false } as Config).inventory(session)).resolves.toEqual(inventory)
  await expect(createApi({ hosted: true } as Config).inventory(session)).rejects.toThrow("invalid inventory")
})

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
  await expect(api.exportInventory(session, new AbortController().signal)).rejects.toThrow("verify")
})

test("preserves row versions in snapshots and omits them from replacement writes", async () => {
  const api = createApi({ hosted: true } as Config)
  const session = { username: "fixture", csrf_token: "fixture-token" }
  const row = { part_id: 1, kind: "blade", name: "Test blade", quantity: 0 }
  const snapshot = { username: session.username, version: 3, rows: [{ ...row, version: 2 }] }
  const fetch = vi.fn()
    .mockResolvedValueOnce(Response.json(snapshot))
    .mockResolvedValueOnce(Response.json({ ...snapshot, version: 4 }))
  vi.stubGlobal("fetch", fetch)
  const saved = await api.inventory(session)
  expect(saved.rows[0].version).toBe(2)
  const updated = await api.saveInventory(session, saved, new AbortController().signal)
  expect(updated.rows[0].version).toBe(2)
  expect(updated.version).toBe(4)
  expect(fetch).toHaveBeenLastCalledWith("/api/account/inventory", expect.objectContaining({
    method: "PUT", body: JSON.stringify({ version: 3, rows: [row] }),
  }))
})

test("rejects unconfirmed replacements and invalid hosted snapshots", async () => {
  const api = createApi({ hosted: true } as Config)
  const session = { username: "fixture", csrf_token: "fixture-token" }
  const row = { part_id: 1, name: "Test blade", kind: "blade", quantity: 1, version: 1 }
  const inventory = { version: 1, rows: [row] }
  const signal = new AbortController().signal
  vi.stubGlobal("fetch", async () => Response.json({ ...inventory, username: session.username }))
  await expect(api.saveInventory(session, inventory, signal)).rejects.toThrow("unconfirmed")
  for (const rows of [[row, row], Array(10001).fill({ ...row, part_id: null })]) {
    vi.stubGlobal("fetch", async () => Response.json({ username: session.username, version: 2, rows }))
    await expect(api.saveInventory(session, inventory, signal)).rejects.toThrow("invalid inventory")
    await expect(api.previewBackup(session, {}, signal)).rejects.toThrow("invalid inventory")
  }
})

test("checks replacement quantities and unresolved duplicates while allowing canonical labels and removals", async () => {
  const api = createApi({ hosted: true } as Config)
  const session = { username: "fixture", csrf_token: "fixture-token" }
  const signal = new AbortController().signal
  const matched = { part_id: 1, kind: "blade", name: "First blade", quantity: 2 }
  const unresolved = { part_id: null, kind: "bit", name: "Unknown", quantity: 1 }
  const inventory = { version: 1, rows: [matched, unresolved, unresolved] }
  const canonical = { ...matched, name: "Test blade 1", version: 2 }
  const duplicate = { ...unresolved, version: 2 }
  const removed = { ...canonical, part_id: 2, quantity: 0 }
  const response = { username: session.username, version: 2, rows: [duplicate, canonical, removed, duplicate] }
  vi.stubGlobal("fetch", async () => Response.json(response))
  await expect(api.saveInventory(session, inventory, signal)).resolves.toEqual({ version: 2, rows: response.rows })
  for (const rows of [[], [canonical, duplicate], [{ ...canonical, quantity: 3 }, duplicate, duplicate],
    [...response.rows, { ...removed, part_id: 3, quantity: 1 }]]) {
    vi.stubGlobal("fetch", async () => Response.json({ ...response, rows }))
    await expect(api.saveInventory(session, inventory, signal)).rejects.toThrow("unconfirmed")
  }
})

test("rejects import previews that omit, change or resolve uploaded rows", async () => {
  const api = createApi({ hosted: true } as Config)
  const session = { username: "fixture", csrf_token: "fixture-token" }
  const row = { kind: "bit", name: "Unknown", quantity: 2 }
  const backup = { format: "deck-scout-account-inventory", version: 1, rows: [{ ...row, unresolved: true }] }
  for (const rows of [[], [{ ...row, part_id: 1 }], [{ ...row, part_id: null, quantity: 1 }]]) {
    vi.stubGlobal("fetch", async () => Response.json({ version: 1, rows }))
    await expect(api.previewBackup(session, backup, new AbortController().signal)).rejects.toThrow("invalid inventory")
  }
})

test("rejects malformed or private fields in downloadable inventory backups", async () => {
  const api = createApi({ hosted: true } as Config)
  const session = { username: "fixture", csrf_token: "fixture-token" }
  const row = { kind: "blade", name: "Test blade", quantity: 2 }
  const backup = { format: "deck-scout-account-inventory", version: 1, rows: [row] }
  for (const invalid of [
    { ...backup, account_id: session.username },
    ...[{ part_id: 1 }, { version: 2 }, { unresolved: "false" }, { quantity: 0 }].map(fields =>
      ({ ...backup, rows: [{ ...row, ...fields }] })),
  ]) {
    vi.stubGlobal("fetch", async () => Response.json(invalid))
    await expect(api.exportInventory(session, new AbortController().signal)).rejects.toThrow("verify")
  }
})

test("requires complete account data including membership and device information", async () => {
  const api = createApi({ hosted: true } as Config)
  const session = { username: "fixture", csrf_token: "fixture-token" }
  const data = {
    format: "deck-scout-account-data", version: 1, account_id: session.username, firebase_project: "fixture",
    firebase_uid: "fixture", accepted: true, suspended: false, inventory: { version: 0, rows: [] },
    session_expirations: ["2027-01-02T00:00:00Z"],
  }
  for (const invalid of [
    { accepted: undefined }, { suspended: undefined }, { firebase_project: undefined },
    { session_expirations: [null] }, { csrf_token: "unexpected" },
  ]) {
    vi.stubGlobal("fetch", async () => Response.json({ ...data, ...invalid }))
    await expect(api.exportAccount(session, new AbortController().signal)).rejects.toThrow("verify")
  }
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
