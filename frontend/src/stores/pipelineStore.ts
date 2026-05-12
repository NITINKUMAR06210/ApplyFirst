import { create } from "zustand";

/** Placeholder for future Kanban / pipeline UI state (discovered → matched → applied → responded). */

type PipelineState = {
  lastSyncedAt: string | null;
  setLastSyncedAt: (iso: string | null) => void;
};

export const usePipelineStore = create<PipelineState>((set) => ({
  lastSyncedAt: null,
  setLastSyncedAt: (iso) => set({ lastSyncedAt: iso }),
}));
