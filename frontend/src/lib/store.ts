import { create } from "zustand";

type AppMode = "idle" | "ready" | "upload-ready" | "processing" | "querying";

type AppStore = {
  mode: AppMode;
  setMode: (mode: AppMode) => void;
};

export const useAppStore = create<AppStore>((set) => ({
  mode: "idle",
  setMode: (mode) => set({ mode }),
}));
