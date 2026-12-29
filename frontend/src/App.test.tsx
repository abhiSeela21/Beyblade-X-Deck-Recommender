import { render, cleanup } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { afterEach, expect, test } from "vitest"
import { App } from "./App"
import { readConfig } from "./config"

function workspace() {
  document.body.innerHTML = `
    <script id="rules-config" type="application/json">{"id":"default","name":"WBO"}</script>
    <script id="draft-rules-config" type="application/json">{"id":"draft"}</script>
  `
  return render(<App config={readConfig()} />)
}

afterEach(cleanup)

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
  const user = userEvent.setup()
  const view = workspace()
  await user.tab()
  expect(document.activeElement).toBe(view.getByRole("button", { name: "Search parts" }))
  await user.keyboard("{Enter}")
  expect(view.getByRole("searchbox", { name: "Search parts" })).toBeTruthy()
})

test("identifies the workspace with the approved brand name", () => {
  const view = workspace()
  expect(view.getByRole("heading", { name: "BeyBuilder" })).toBeTruthy()
})
