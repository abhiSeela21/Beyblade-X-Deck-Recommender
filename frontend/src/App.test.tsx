import { render } from "@testing-library/react"
import { expect, test } from "vitest"
import { App } from "./App"

test("identifies the workspace with the approved brand name", () => {
  const view = render(<App />)
  expect(view.getByRole("heading", { name: "BeyBuilder" })).toBeTruthy()
})
