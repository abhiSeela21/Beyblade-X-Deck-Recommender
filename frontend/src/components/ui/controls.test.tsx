import { cleanup, render } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { afterEach, expect, test } from "vitest"
import { Button } from "./button"
import { Input } from "./input"
import { Dialog, DialogContent, DialogDescription, DialogTitle, DialogTrigger } from "./dialog"

afterEach(cleanup)

test("dialog focuses the invalid input, skips disabled actions and restores focus", async () => {
  const user = userEvent.setup()
  const view = render(
    <Dialog>
      <DialogTrigger asChild><Button>Edit quantity</Button></DialogTrigger>
      <DialogContent>
        <DialogTitle>Quantity</DialogTitle>
        <DialogDescription>Enter a whole number from 0 to 99.</DialogDescription>
        <Input aria-label="Quantity" aria-invalid="true" />
        <Button disabled>Save</Button>
      </DialogContent>
    </Dialog>,
  )
  const trigger = view.getByRole("button", { name: "Edit quantity" })
  await user.click(trigger)
  expect(view.getByRole("dialog", { name: "Quantity" })).toBeTruthy()
  expect(document.activeElement).toBe(view.getByRole("textbox", { name: "Quantity" }))
  await user.tab()
  expect(document.activeElement).toBe(view.getByRole("button", { name: "Close" }))
  await user.keyboard("{Escape}")
  expect(view.queryByRole("dialog")).toBeNull()
  expect(document.activeElement).toBe(trigger)
})
