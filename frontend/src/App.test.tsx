import { render, cleanup } from "@testing-library/react"
import { QueryClientProvider } from "@tanstack/react-query"
import userEvent from "@testing-library/user-event"
import { afterEach, expect, test, vi } from "vitest"
import { App } from "./App"
import { readConfig } from "./config"
import { createQueryClient } from "./query"

function workspace() {
  document.body.innerHTML = `
    <script id="rules-config" type="application/json">{"id":"default","name":"WBO"}</script>
    <script id="draft-rules-config" type="application/json">{"id":"draft"}</script>
  `
  return render(
    <QueryClientProvider client={createQueryClient()}>
      <App config={readConfig()} />
    </QueryClientProvider>,
  )
}

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

test("reads local LAN mode and both rule profiles", () => {
  workspace()
  document.body.dataset.lanSync = ""
  expect(readConfig()).toMatchObject({
    hosted: false,
    lanSync: true,
    firebase: null,
    rules: { id: "default" },
    draftRules: { id: "draft" },
  })
  delete document.body.dataset.lanSync
})

test("opens part search by keyboard", async () => {
  vi.stubGlobal("fetch", async () => Response.json({ parts: [] }))
  const user = userEvent.setup()
  const view = workspace()
  await user.tab()
  expect(document.activeElement).toBe(view.getByRole("button", { name: "Search parts" }))
  await user.keyboard("{Enter}")
  expect(await view.findByRole("searchbox", { name: "Search parts" })).toBeTruthy()
})

test.each([
  ["malformed JSON", () => new Response("<html>"), "unreadable response"],
  ["invalid catalog", () => Response.json({ parts: [null] }), "invalid part catalog"],
  ["unavailable service", () => Response.json({ detail: "Unavailable" }, { status: 503 }), "Unavailable"],
  ["offline", () => Promise.reject(new TypeError()), "Check your connection"],
] as const)("recovers from %s with one explicit retry", async (_, failure, message) => {
  const fetch = vi.fn().mockImplementationOnce(failure).mockResolvedValue(Response.json({ parts: [] }))
  vi.stubGlobal("fetch", fetch)
  const user = userEvent.setup()
  const view = workspace()
  await user.click(view.getByRole("button", { name: "Search parts" }))
  expect((await view.findByRole("alert")).textContent).toContain(message)
  expect(fetch).toHaveBeenCalledTimes(1)
  await user.click(view.getByRole("button", { name: "Retry" }))
  expect(await view.findByRole("searchbox")).toBeTruthy()
  expect(view.queryByRole("alert")).toBeNull()
  expect(fetch).toHaveBeenCalledTimes(2)
})

test("identifies the workspace with the approved brand name", () => {
  const view = workspace()
  expect(view.getByRole("heading", { name: "BeyBuilder" })).toBeTruthy()
})
