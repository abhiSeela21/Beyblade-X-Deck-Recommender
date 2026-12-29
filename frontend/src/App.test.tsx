import { render, cleanup } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { afterEach } from "vitest"
import { expect, test } from "vitest"
import { App } from "./App"

afterEach(cleanup)

test("opens part search by keyboard", async () => {
  const user = userEvent.setup()
  const view = render(<App />)
  await user.tab()
  expect(document.activeElement).toBe(view.getByRole("button", { name: "Search parts" }))
  await user.keyboard("{Enter}")
  expect(view.getByRole("searchbox", { name: "Search parts" })).toBeTruthy()
})

test("identifies the workspace with the approved brand name", () => {
  const view = render(<App />)
  expect(view.getByRole("heading", { name: "BeyBuilder" })).toBeTruthy()
})
