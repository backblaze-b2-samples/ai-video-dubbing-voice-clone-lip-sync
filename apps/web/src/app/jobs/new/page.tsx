import { NewJobForm } from "@/components/jobs/new-job-form";

export default function NewJobPage() {
  return (
    <div className="space-y-8">
      <div className="animate-fade-in border-b border-border pb-5">
        <h1 className="page-title">New dubbing job</h1>
        <p className="mt-1.5 max-w-prose text-sm text-muted-foreground">
          The source uploads straight to B2. The job then transcribes, translates, speaks
          each translation in the consented speaker&apos;s voice and lip-syncs the result.
        </p>
      </div>
      <div className="animate-fade-in-up stagger-2 max-w-3xl">
        <NewJobForm />
      </div>
    </div>
  );
}
