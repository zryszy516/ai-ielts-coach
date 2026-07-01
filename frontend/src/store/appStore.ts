import { create } from "zustand";
import type { User } from "../types";

type AppState = {
  user?: User;
  setUser: (user: User) => void;
};

export const useAppStore = create<AppState>((set) => ({
  user: undefined,
  setUser: (user) => set({ user })
}));

