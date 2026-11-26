import Link from "next/link";
import { Plus } from "lucide-react";

import { Button } from "@/components/ui/button";
import { JobsLibrary } from "@/components/jobs/jobs-library";

export default function JobsPage() {
  return (
    <div className="space-y-8">
      <div className="animate-fade-in flex flex-wrap items-start justify-between gap-4 border-b border-border pb-5">
        <div>
          <h1 className="page-title">Dubbing jobs</h1>
          <p className="mt-1.5 max-w-prose text-sm text-muted-foreground">
            Each job keeps its source, every stage output and each language variant
            under one prefix in Backblaze B2, with a manifest that drives resume.
          </p>
        </div>
        <Button asChild size="sm" className="h-8">
          <Link href="/jobs/new">
            <Plus className="h-3.5 w-3.5" aria-hidden="true" />
            New job
          </Link>
        </Button>
      </div>
      <div className="animate-fade-in-up stagger-2">
        <JobsLibrary />
      </div>
    </div>
  );
}
