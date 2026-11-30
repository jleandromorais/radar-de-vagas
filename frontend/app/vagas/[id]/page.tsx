"use client";

import { Suspense } from "react";
import { Loader } from "@/components/Loader";
import { JobDetailView } from "./_components/JobDetailView";

// Com cacheComponents, useParams numa rota dinâmica precisa ficar dentro de um Suspense.
export default function JobPage() {
  return (
    <Suspense fallback={<Loader />}>
      <JobDetailView />
    </Suspense>
  );
}
