import { create } from "zustand"

type Workspace = {
  selectedPartId: number | null
  activeDeckIndex: number
  quantityDrafts: Readonly<Record<number, number>>
  selectPart: (partId: number | null) => void
  selectDeck: (index: number) => void
  draftQuantity: (partId: number, quantity: number) => void
  reset: () => void
}

// Only transient choices belong here. Confirmed inventory stays with its owner.
export const useWorkspace = create<Workspace>((set, _get, store) => ({
  selectedPartId: null,
  activeDeckIndex: 0,
  quantityDrafts: {},
  selectPart: selectedPartId => set({ selectedPartId }),
  selectDeck: activeDeckIndex => set({ activeDeckIndex }),
  draftQuantity: (partId, quantity) => set(state => ({
    quantityDrafts: { ...state.quantityDrafts, [partId]: quantity },
  })),
  reset: () => set(store.getInitialState(), true),
}))
