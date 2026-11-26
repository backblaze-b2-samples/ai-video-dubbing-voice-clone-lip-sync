import { Suspense } from "react";

import { Skeleton } from "@/components/ui/skeleton";
import { JobDetail } from "@/components/jobs/job-detail";

export default function JobPage() {
  return (
    <div className="space-y-8">
      <div className="animate-fade-in border-b border-border pb-5">
        <h1 className="page-title">Dubbing job</h1>
        <p className="mt-1.5 max-w-prose text-sm text-muted-foreground">
          Stage timeline, transcript and translations, players, and the manifest.
          Edit one language and re-render only that language.
        </p>
      </div>
      {/* useSearchParams needs a Suspense boundary for static rendering. */}
      <Suspense fallback={<Skeleton className="h-64 w-full" />}>
        <JobDetail />
      </Suspense>
    </div>
  );
}
