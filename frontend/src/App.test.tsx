import { act, render, cleanup, waitFor } from "@testing-library/react"
import { onlineManager, QueryClientProvider } from "@tanstack/react-query"
import userEvent from "@testing-library/user-event"
import { afterEach, expect, test, vi } from "vitest"
import { App } from "./App"
import { readConfig } from "./config"
import { createQueryClient, accountSession, workspaceQueries } from "./query"
import { useWorkspace } from "./workspace"

function workspace(hosted = false, account: { username: string; csrf_token: string } | null = null) {
  document.body.toggleAttribute("data-hosted", hosted)
  document.body.innerHTML = `
    <script id="firebase-config" type="application/json">null</script>
    <script id="rules-config" type="application/json">{"id":"default","name":"WBO","source_url":"https://example.test/rules"}</script>
    <script id="draft-rules-config" type="application/json">{"id":"draft"}</script>
  `
  const config = readConfig()
  const client = createQueryClient()
  const evidence = workspaceQueries(config, null).evidence
  client.setQueryDefaults(evidence.queryKey, { staleTime: Infinity })
  client.setQueryData(evidence.queryKey, { eligible_events: 1 })
  const session = accountSession(config)
  client.setQueryDefaults(session.queryKey, { staleTime: Infinity })
  client.setQueryData(session.queryKey, account)
  return { client, ...render(
    <QueryClientProvider client={client}>
      <App config={config} />
    </QueryClientProvider>,
  ) }
}

test("a failed session read shows a retry and restores the profile after recovery", async () => {
  const user = userEvent.setup()
  const account = { username: "fixture", csrf_token: "fixture-token" }
  const responses = vi.fn().mockResolvedValueOnce(Response.json({ detail: "Unavailable" }, { status: 503 }))
    .mockResolvedValueOnce(Response.json(account))
  vi.stubGlobal("fetch", async (url: string) => url.endsWith("/session") ? responses() : Response.json({ eligible_events: 1 }))
  const view = workspace(true, account)
  document.dispatchEvent(new Event("visibilitychange"))
  const retry = await view.findByRole("button", { name: "Retry session" })
  expect(view.getByRole("alert").textContent).toBe("Unavailable")
  await user.click(retry)
  const profile = await view.findByRole("button", { name: "Profile" })
  expect(document.activeElement).toBe(profile)
  expect(view.queryByRole("alert")).toBeNull()
})

test("repeated session failures keep keyboard focus and prevent duplicate retry requests", async () => {
  const user = userEvent.setup()
  const account = { username: "fixture", csrf_token: "fixture-token" }
  let finish!: (response: Response) => void
  const pending = new Promise<Response>(resolve => { finish = resolve })
  const responses = vi.fn().mockResolvedValueOnce(Response.json({ detail: "Unavailable" }, { status: 503 }))
    .mockReturnValueOnce(pending)
  vi.stubGlobal("fetch", async (url: string) => url.endsWith("/session") ? responses() : Response.json({ eligible_events: 1 }))
  const view = workspace(true, account)
  document.dispatchEvent(new Event("visibilitychange"))
  const retry = await view.findByRole("button", { name: "Retry session" })
  await user.click(retry)
  await waitFor(() => expect(retry.getAttribute("aria-disabled")).toBe("true"))
  await user.keyboard("{Enter}")
  expect(responses).toHaveBeenCalledTimes(2)
  await act(async () => finish(Response.json({ detail: "Still unavailable" }, { status: 503 })))
  await view.findByText("Still unavailable")
  expect(document.activeElement).toBe(retry)
})

test("a rejected deletion rechecks the cookie and removes the old account inventory", async () => {
  const user = userEvent.setup()
  const account = { username: "first", csrf_token: "first-token" }
  const replacement = { username: "second", csrf_token: "second-token" }
  vi.stubGlobal("fetch", async (url: string) => {
    if (url.endsWith("/account")) return Response.json({ detail: "CSRF check failed" }, { status: 403 })
    if (url.endsWith("/session")) return Response.json(replacement)
    if (url.endsWith("/inventory")) return Response.json({ username: account.username, version: 0, rows: [] })
    return Response.json({ eligible_events: 1 })
  })
  const view = workspace(true, account)
  await user.click(view.getByRole("button", { name: "Profile" }))
  await user.click(await view.findByText("Account data and deletion"))
  await user.click(view.getByRole("button", { name: "Delete account" }))
  await user.click(view.getByRole("button", { name: "Permanently delete account" }))
  await waitFor(() => expect(view.client.getQueryData(["hosted", "session"])).toEqual(replacement))
  expect(view.client.getQueryState(["inventory", true, account.username])).toBeUndefined()
  expect(view.queryByRole("alertdialog")).toBeNull()
})

test("a delayed inventory response cannot restore private data after sign-out", async () => {
  const user = userEvent.setup()
  const account = { username: "fixture", csrf_token: "fixture-token" }
  let finish!: (response: Response) => void
  const pending = new Promise<Response>(resolve => { finish = resolve })
  const fetch = vi.fn(async (url: string) => {
    if (url.endsWith("/inventory")) return pending
    if (url.endsWith("/logout")) return new Response(null, { status: 204 })
    return Response.json({ eligible_events: 1 })
  })
  vi.stubGlobal("fetch", fetch)
  const view = workspace(true, account)
  useWorkspace.getState().draftQuantity(1, 4)
  await user.click(view.getByRole("button", { name: "Profile" }))
  await waitFor(() => expect(fetch).toHaveBeenCalledWith("/api/account/inventory", expect.anything()))
  await user.click(view.getByRole("button", { name: "Sign out" }))
  await view.findByRole("button", { name: "Sign in with Google" })
  await act(async () => finish(Response.json({ username: account.username, version: 1, rows: [
    { part_id: 1, name: "Private blade", kind: "blade", quantity: 4, version: 1 },
  ] })))
  expect(view.client.getQueriesData({ queryKey: ["inventory"] })).toEqual([])
  await waitFor(() => expect(view.client.getMutationCache().getAll()).toHaveLength(0))
  expect(useWorkspace.getState().quantityDrafts).toEqual({})
  expect(view.queryByRole("dialog")).toBeNull()
})

test.each([true, false])("retrying an unconfirmed sign-out checks the original owner (changed=%s)", async changed => {
  const user = userEvent.setup()
  const original = { username: "first", csrf_token: "first-token" }
  const replacement = changed ? { username: "second", csrf_token: "second-token" } : original
  const logout = vi.fn()
    .mockResolvedValueOnce(Response.json({}, { status: 503 }))
    .mockResolvedValueOnce(new Response(null, { status: 204 }))
  vi.stubGlobal("fetch", async (url: string) => {
    if (url.endsWith("/logout")) return logout()
    if (url.endsWith("/session")) return Response.json(replacement)
    if (url.endsWith("/inventory")) return Response.json({ username: original.username, version: 0, rows: [] })
    return Response.json({ eligible_events: 1 })
  })
  const view = workspace(true, original)
  await user.click(view.getByRole("button", { name: "Profile" }))
  await user.click(view.getByRole("button", { name: "Sign out" }))
  expect(logout).toHaveBeenCalledTimes(1)
  await user.click(await view.findByRole("button", { name: "Retry sign-out" }))
  await view.findByRole("button", { name: changed ? "Profile" : "Sign in with Google" })
  expect(logout).toHaveBeenCalledTimes(changed ? 1 : 2)
  expect(view.client.getQueryData(["hosted", "session"])).toEqual(changed ? replacement : null)
})

test.each([
  [204, "broadcast", true], [503, "broadcast", true], [204, "visibility", true], [503, "visibility", true],
  [204, "broadcast", false],
] as const)("delayed sign-out (%s) after %s respects the replacement cookie (valid=%s)", async (status, source, valid) => {
  const user = userEvent.setup()
  const original = { username: "first", csrf_token: "first-token" }
  const replacement = { username: "second", csrf_token: "second-token" }
  let finish!: (response: Response) => void
  const pending = new Promise<Response>(resolve => { finish = resolve })
  let refresh!: (response: Response) => void
  const reading = new Promise<Response>(resolve => { refresh = resolve })
  let settled = false
  vi.stubGlobal("fetch", async (url: string) => {
    if (url.endsWith("/logout")) return pending
    if (url.endsWith("/session")) {
      if (settled) return valid ? Response.json(replacement) : Response.json({}, { status: 401 })
      return reading
    }
    if (url.endsWith("/inventory")) return Response.json({ username: original.username, version: 0, rows: [] })
    return Response.json({ eligible_events: 1 })
  })
  const view = workspace(true, original)
  await user.click(view.getByRole("button", { name: "Profile" }))
  if (source === "visibility") {
    document.dispatchEvent(new Event("visibilitychange"))
    await waitFor(() => expect(view.client.isFetching({ queryKey: ["hosted", "session"] })).toBe(1))
  }
  await user.click(view.getByRole("button", { name: "Sign out" }))
  if (source === "broadcast") {
    const channel = new BroadcastChannel("deck-scout-session")
    channel.postMessage("changed")
    channel.close()
  }
  await act(async () => refresh(Response.json(replacement)))
  await waitFor(() => expect(view.client.getQueryData(["hosted", "session"])).toEqual(replacement))
  settled = true
  await act(async () => finish(status === 204 ? new Response(null, { status }) : Response.json({}, { status })))
  await waitFor(() => expect(view.client.getQueryData(["hosted", "session"])).toEqual(valid ? replacement : null))
  expect(view.queryByRole("button", { name: "Retry sign-out" })).toBeNull()
})

test("a failed sign-out retry still prompts after a refresh restores the original account", async () => {
  const user = userEvent.setup()
  const original = { username: "first", csrf_token: "first-token" }
  let finish!: (response: Response) => void
  const pending = new Promise<Response>(resolve => { finish = resolve })
  const logout = vi.fn().mockResolvedValueOnce(Response.json({}, { status: 503 })).mockReturnValueOnce(pending)
  vi.stubGlobal("fetch", async (url: string) => {
    if (url.endsWith("/logout")) return logout()
    if (url.endsWith("/session")) return Response.json(original)
    if (url.endsWith("/inventory")) return Response.json({ username: original.username, version: 0, rows: [] })
    return Response.json({ eligible_events: 1 })
  })
  const view = workspace(true, original)
  await user.click(view.getByRole("button", { name: "Profile" }))
  await user.click(view.getByRole("button", { name: "Sign out" }))
  await user.click(await view.findByRole("button", { name: "Retry sign-out" }))
  await waitFor(() => expect(logout).toHaveBeenCalledTimes(2))
  const channel = new BroadcastChannel("deck-scout-session")
  channel.postMessage("changed")
  await waitFor(() => expect(view.client.getQueryData(["hosted", "session"])).toEqual(original))
  channel.close()
  await act(async () => finish(Response.json({}, { status: 503 })))
  const retry = await view.findByRole("button", { name: "Retry sign-out" })
  expect(document.activeElement).toBe(retry)
  expect(view.client.getQueryData(["hosted", "session"])).toBeNull()
})

test("a refresh that returns the same account during sign-out cannot restore it after confirmation", async () => {
  const user = userEvent.setup()
  const original = { username: "first", csrf_token: "first-token" }
  let finish!: (response: Response) => void
  const pending = new Promise<Response>(resolve => { finish = resolve })
  const fetch = vi.fn(async (url: string) => {
    if (url.endsWith("/logout")) return pending
    if (url.endsWith("/session")) return Response.json(original)
    if (url.endsWith("/inventory")) return Response.json({ username: original.username, version: 0, rows: [] })
    return Response.json({ eligible_events: 1 })
  })
  vi.stubGlobal("fetch", fetch)
  const view = workspace(true, original)
  await user.click(view.getByRole("button", { name: "Profile" }))
  await user.click(view.getByRole("button", { name: "Sign out" }))
  const channel = new BroadcastChannel("deck-scout-session")
  channel.postMessage("changed")
  await waitFor(() => expect(fetch).toHaveBeenCalledWith("/api/account/session", expect.anything()))
  channel.close()
  await waitFor(() => expect(view.client.getQueryData(["hosted", "session"])).toEqual(original))
  await act(async () => finish(new Response(null, { status: 204 })))
  await view.findByRole("button", { name: "Sign in with Google" })
  expect(view.client.getQueryData(["hosted", "session"])).toBeNull()
})

test.each(["Export inventory", "Download account data"])("%s clears private state after an account mismatch", async name => {
  const user = userEvent.setup()
  const account = { username: "first", csrf_token: "first-token" }
  vi.stubGlobal("fetch", async (url: string) => {
    if (url.endsWith("/export")) return Response.json({ detail: "Account changed" }, { status: 409 })
    if (url.endsWith("/inventory")) return Response.json({ username: account.username, version: 1, rows: [
      { part_id: 1, name: "Private blade", kind: "blade", quantity: 4, version: 1 },
    ] })
    return Response.json({ eligible_events: 1 })
  })
  const view = workspace(true, account)
  await user.click(view.getByRole("button", { name: "Profile" }))
  await view.findByText(/4 copies/)
  if (name === "Download account data") await user.click(view.getByText("Account data and deletion"))
  await user.click(view.getByRole("button", { name }))
  await view.findByRole("button", { name: "Sign in with Google" })
  expect(view.client.getQueriesData({ queryKey: ["inventory"] })).toEqual([])
  expect(view.queryByRole("dialog")).toBeNull()
})

test("an unconfirmed replacement requires a fresh inventory read before another save", async () => {
  const user = userEvent.setup()
  const account = { username: "fixture", csrf_token: "fixture-token" }
  const snapshot = { username: account.username, version: 1, rows: [] }
  vi.stubGlobal("fetch", async (url: string) => {
    if (url.endsWith("/inventory")) return Response.json(snapshot)
    if (url.endsWith("/parts")) return Response.json({ parts: [] })
    return Response.json({ eligible_events: 1 })
  })
  localStorage.setItem("deck-scout-inventory-v1", JSON.stringify([{ kind: "bit", name: "Fixture", quantity: 2 }]))
  const view = workspace(false, account)
  await user.click(view.getByRole("button", { name: "Profile" }))
  await user.click(await view.findByRole("button", { name: "Review guest copy" }))
  await user.click(await view.findByRole("button", { name: "Save inventory to account" }))
  await view.findByText(/Replacement unconfirmed/)
  expect(view.queryByRole("button", { name: "Review guest copy" })).toBeNull()
  await user.click(view.getByRole("button", { name: "Reload saved inventory" }))
  await view.findByRole("button", { name: "Review guest copy" })
})

test("a session refresh that started during login cannot overwrite the newer account", async () => {
  const user = userEvent.setup()
  let finish!: (response: Response) => void
  const pending = new Promise<Response>(resolve => { finish = resolve })
  let reads = 0
  const fetch = vi.fn(async (url: string) => {
    if (url.endsWith("/login")) return pending
    if (url.endsWith("/session")) {
      if (++reads === 1) return new Promise<Response>(() => {})
      return Response.json({ username: "new", csrf_token: "new-token" })
    }
    return Response.json({ eligible_events: 1 })
  })
  vi.stubGlobal("fetch", fetch)
  const view = workspace()
  await user.click(view.getByRole("button", { name: "Account" }))
  await user.type(view.getByLabelText("Username"), "old")
  await user.type(view.getByLabelText("Password"), "fixture")
  await user.click(view.getByRole("button", { name: "Sign in" }))
  const channel = new BroadcastChannel("deck-scout-session")
  channel.postMessage("changed")
  await waitFor(() => expect(fetch).toHaveBeenCalledWith("/api/account/session", expect.anything()))
  channel.close()
  await act(async () => finish(Response.json({ username: "old", csrf_token: "old-token" })))
  await view.findByRole("button", { name: "Profile" })
  expect(view.client.getQueryData(["local", "session"])).toMatchObject({ username: "new" })
})

afterEach(() => {
  cleanup()
  onlineManager.setOnline(true)
  history.replaceState(null, "", "/")
  delete document.documentElement.dataset.theme
  localStorage.removeItem("beybuilder-theme")
  localStorage.removeItem("deck-scout-inventory-v1")
  vi.unstubAllGlobals()
})

test("changes the active theme with the header control", async () => {
  const user = userEvent.setup()
  const view = workspace()
  const control = view.getByRole("combobox", { name: "Theme" })
  expect(control).toHaveProperty("value", "system")
  for (const theme of ["dark", "light", "system"]) {
    await user.selectOptions(control, theme)
    expect(document.documentElement.dataset.theme).toBe(theme)
    expect(localStorage.getItem("beybuilder-theme")).toBe(theme === "system" ? null : theme)
  }
})

test("changes theme even when storage is unavailable", async () => {
  const user = userEvent.setup()
  const view = workspace()
  const write = vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => {
    throw new DOMException("Blocked", "SecurityError")
  })
  await user.selectOptions(view.getByRole("combobox", { name: "Theme" }), "dark")
  expect(document.documentElement.dataset.theme).toBe("dark")
  write.mockRestore()
})

test("opens a catalog bookmark without an initial click", async () => {
  history.replaceState(null, "", "#catalog")
  vi.stubGlobal("fetch", async () => Response.json({ parts: [] }))
  const view = workspace()
  expect(await view.findByRole("searchbox")).toBeTruthy()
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

test.each([true, false])("links to the correct evidence and rules in hosted=%s", hosted => {
  const view = workspace(hosted)
  const evidence = view.getByRole("link", { name: "Browse imported evidence" })
  expect(evidence.getAttribute("href")).toBe(hosted ? "#meta" : "/events")
  const rulebook = view.getByRole("link", { name: "WBO rulebook" })
  expect(rulebook.getAttribute("href")).toBe("https://example.test/rules")
  expect(rulebook.getAttribute("target")).toBe("_blank")
  expect(rulebook.getAttribute("rel")).toBe("noopener noreferrer")
})

test("shows only the three primary destinations in the header", () => {
  const view = workspace()
  const links = view.getByRole("navigation", { name: "Primary sections" }).querySelectorAll("a")
  expect(Array.from(links, link => link.textContent)).toEqual(["Builder", "Blade Meta", "Combo Finder"])
  expect(links[0].getAttribute("aria-current")).toBe("page")
  expect(view.getByRole("button", { name: "Account" })).toBeTruthy()
})

test("opens part search by keyboard", async () => {
  vi.stubGlobal("fetch", async () => Response.json({ parts: [] }))
  const user = userEvent.setup()
  const view = workspace()
  await user.tab()
  await user.keyboard("{Enter}")
  await user.tab()
  expect(document.activeElement).toBe(view.getByRole("button", { name: "Search parts" }))
  await user.keyboard("{Enter}")
  expect(await view.findByRole("searchbox", { name: "Search parts" })).toBeTruthy()
  expect(view.getByRole("status").textContent).toContain("No catalog parts")
})

test("filters read-only cards locally and recovers from an empty search", async () => {
  const fetch = vi.fn(async () => Response.json({ parts: [
    { id: 1, name: "Test blade", kind: "blade", aliases: ["First blade"] },
    { id: 2, name: "3-60", kind: "ratchet" },
  ] }))
  vi.stubGlobal("fetch", fetch)
  const user = userEvent.setup()
  const view = workspace()
  await user.click(view.getByRole("button", { name: "Search parts" }))
  const field = await view.findByRole("searchbox")
  expect(view.getAllByRole("listitem")).toHaveLength(2)
  await user.type(field, "FIRST-blade")
  expect(view.getByRole("listitem").textContent).toBe("Test bladeBlade")
  await user.clear(field)
  await user.type(field, "3 60")
  expect(view.getByRole("listitem").textContent).toBe("3-60Ratchet")
  await user.type(field, "x")
  expect(view.getByRole("status").textContent).toContain("No matching parts")
  expect(view.queryByRole("listitem")).toBeNull()
  await user.clear(field)
  expect(view.getAllByRole("listitem")).toHaveLength(2)
  expect(fetch).toHaveBeenCalledTimes(1)
})

test("offers a retry when the catalog opens offline and recovers after reconnecting", async () => {
  onlineManager.setOnline(false)
  const fetch = vi.fn()
    .mockRejectedValueOnce(new TypeError())
    .mockResolvedValue(Response.json({ parts: [] }))
  vi.stubGlobal("fetch", fetch)
  const user = userEvent.setup()
  const view = workspace()
  await user.click(view.getByRole("button", { name: "Search parts" }))
  expect((await view.findByRole("alert")).textContent).toContain("Check your connection")
  const retry = view.getByRole("button", { name: "Retry" })
  onlineManager.setOnline(true)
  await user.click(retry)
  expect(await view.findByRole("searchbox")).toBeTruthy()
  expect(fetch).toHaveBeenCalledTimes(2)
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
  expect(view.getByRole("heading", { name: "BeyBuilder" }).querySelector("svg")?.getAttribute("aria-hidden")).toBe("true")
})
