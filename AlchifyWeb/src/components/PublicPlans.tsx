"use client";

import { lazy, Suspense } from "react";

// Keep tariffs in separate chunks: these loaders run only if plans are rendered.
const PlansSection = lazy(() => import("./PlansSection"));
const PlanSelectionProvider = lazy(() => import("./PlanSelectionProvider"));

export default function PublicPlans() {
  return (
    <Suspense fallback={null}>
      <PlanSelectionProvider>
        <PlansSection />
      </PlanSelectionProvider>
    </Suspense>
  );
}
