import { create } from "zustand";
type State = {
  view: string;
  selected: number | null;
  comparison: number | null;
  setView: (view: string) => void;
  select: (id: number | null) => void;
  compare: (id: number | null) => void;
};
export const useStudio = create<State>((set) => ({
  view: "overview",
  selected: null,
  comparison: null,
  setView: (view) => set({ view }),
  select: (selected) => set({ selected }),
  compare: (comparison) => set({ comparison }),
}));
