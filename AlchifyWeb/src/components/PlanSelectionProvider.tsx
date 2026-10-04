"use client";

import { createContext, useContext, useState } from "react";
import type { Dispatch, ReactNode, SetStateAction } from "react";
import { defaultSelection } from "@/lib/pricing";
import type { PlanSelection } from "@/lib/pricing";

const PlanSelectionContext = createContext<{
  selection: PlanSelection;
  setSelection: Dispatch<SetStateAction<PlanSelection>>;
} | null>(null);

export default function PlanSelectionProvider({ children }: { children: ReactNode }) {
  const [selection, setSelection] = useState<PlanSelection>(defaultSelection);
  return (
    <PlanSelectionContext.Provider value={{ selection, setSelection }}>
      {children}
    </PlanSelectionContext.Provider>
  );
}

export function usePlanSelection() {
  const context = useContext(PlanSelectionContext);
  if (!context) throw new Error("Plan selection requires its provider");
  return context;
}
