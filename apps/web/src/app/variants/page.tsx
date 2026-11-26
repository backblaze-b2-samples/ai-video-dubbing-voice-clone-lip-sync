import { VariantsExplorer } from "@/components/variants/variants-explorer";

export default function VariantsPage() {
  return (
    <div className="space-y-8">
      <div className="animate-fade-in border-b border-border pb-5">
        <h1 className="page-title">Variants</h1>
        <p className="mt-1.5 max-w-prose text-sm text-muted-foreground">
          Every language variant under <code>dubbing/variants/</code>, grouped by video.
          Each one is labelled AI-dubbed; share them with presigned review links.
        </p>
      </div>
      <div className="animate-fade-in-up stagger-2">
        <VariantsExplorer />
      </div>
    </div>
  );
}
