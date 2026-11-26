import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { NewSpeakerForm } from "@/components/speakers/new-speaker-form";
import { SpeakersList } from "@/components/speakers/speakers-list";

export default function SpeakersPage() {
  return (
    <div className="space-y-8">
      <div className="animate-fade-in border-b border-border pb-5">
        <h1 className="page-title">Speakers</h1>
        <p className="mt-1.5 max-w-prose text-sm text-muted-foreground">
          No voice is cloned without a consent record. Each speaker has a reference
          sample and the written consent it was recorded under; revoking deletes the
          sample and blocks future cloning.
        </p>
      </div>
      <Card className="animate-fade-in-up stagger-2">
        <CardHeader className="border-b border-border px-5 py-4">
          <CardTitle className="card-title">Consent records</CardTitle>
        </CardHeader>
        <CardContent className="p-5">
          <SpeakersList />
        </CardContent>
      </Card>
      <Card className="animate-fade-in-up stagger-3 max-w-3xl">
        <CardHeader className="border-b border-border px-5 py-4">
          <CardTitle className="card-title">Add a consented speaker</CardTitle>
        </CardHeader>
        <CardContent className="p-5">
          <NewSpeakerForm />
        </CardContent>
      </Card>
    </div>
  );
}
