import { afterEach, expect, test, vi } from "vitest"
import { useWorkspace } from "./workspace"

const guestKey = "deck-scout-guest-inventory-v1"
const localKey = "deck-scout-inventory-v1"

afterEach(() => {
  vi.restoreAllMocks()
  localStorage.removeItem(guestKey)
  localStorage.removeItem(localKey)
  useWorkspace.getState().reset()
})

test("reset clears selections and drafts without touching either saved inventory", () => {
  const guest = JSON.stringify([{ kind: "blade", name: "Test blade", quantity: 2 }])
  const local = JSON.stringify([{ kind: "bit", name: "Unresolved fixture", quantity: 4 }])
  localStorage.setItem(guestKey, guest)
  localStorage.setItem(localKey, local)
  const write = vi.spyOn(Storage.prototype, "setItem")
  const remove = vi.spyOn(Storage.prototype, "removeItem")
  const clear = vi.spyOn(Storage.prototype, "clear")

  const workspace = useWorkspace.getState()
  workspace.selectPart(12)
  workspace.selectDeck(2)
  workspace.draftQuantity(12, 0)
  workspace.draftQuantity(15, 3)
  expect(useWorkspace.getState()).toMatchObject({
    selectedPartId: 12,
    activeDeckIndex: 2,
    quantityDrafts: { 12: 0, 15: 3 },
  })

  workspace.reset()
  expect(useWorkspace.getState()).toMatchObject({
    selectedPartId: null,
    activeDeckIndex: 0,
    quantityDrafts: {},
  })
  expect(localStorage.getItem(guestKey)).toBe(guest)
  expect(localStorage.getItem(localKey)).toBe(local)
  expect(write).not.toHaveBeenCalled()
  expect(remove).not.toHaveBeenCalled()
  expect(clear).not.toHaveBeenCalled()
})
