import { afterEach, expect, test, vi } from "vitest"
import { createApi } from "./api"
import type { Config } from "./config"

afterEach(() => vi.unstubAllGlobals())

test.each([true, false])("routes the catalog and explicit actions in hosted=%s", async hosted => {
  const fetch = vi.fn(async () => Response.json({ parts: [] }))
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
