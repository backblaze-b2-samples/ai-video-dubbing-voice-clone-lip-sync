"use client";

import { Mic, ShieldOff } from "lucide-react";
import { toast } from "sonner";

import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
  AlertDialogTrigger,
} from "@/components/ui/alert-dialog";
import { Badge } from "@/components/ui/badge";
import { Button, buttonVariants } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/empty-state";
import { ErrorState } from "@/components/ui/error-state";
import { Skeleton } from "@/components/ui/skeleton";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { ApiError } from "@/lib/api-client";
import { useRevokeSpeaker, useSpeakers } from "@/lib/queries";

/** Consent records under `dubbing/consent/`. Revoke replaces edit and delete. */
export function SpeakersList() {
  const { data: speakers = [], isLoading, error, refetch } = useSpeakers();
  const revoke = useRevokeSpeaker();

  if (isLoading) return <Skeleton className="h-32 w-full" />;
  if (error) return <ErrorState error={error} onRetry={() => refetch()} />;
  if (speakers.length === 0) {
    return (
      <EmptyState
        icon={Mic}
        title="No speakers yet"
        description="Add a speaker with a reference sample and a written consent record before dubbing."
      />
    );
  }

  const onRevoke = (id: string) =>
    revoke.mutate(id, {
      onSuccess: () => toast.success(`Consent for ${id} revoked; reference sample deleted`),
      onError: (e) => toast.error(e instanceof ApiError ? e.message : "Revoke failed"),
    });

  return (
    <Table>
      <TableHeader>
        <TableRow>
          <TableHead>Speaker</TableHead>
          <TableHead>Signed</TableHead>
          <TableHead>Consent</TableHead>
          <TableHead className="text-right">Action</TableHead>
        </TableRow>
      </TableHeader>
      <TableBody>
        {speakers.map((s) => (
          <TableRow key={s.speaker_id}>
            <TableCell>
              <span className="font-medium">{s.display_name}</span>
              <span className="block font-mono text-xs text-muted-foreground">{s.speaker_id}</span>
            </TableCell>
            <TableCell className="text-sm">{s.signed_at}</TableCell>
            <TableCell>
              <Badge variant={s.revoked ? "destructive" : "default"}>
                {s.revoked ? "Revoked" : "Active"}
              </Badge>
            </TableCell>
            <TableCell className="text-right">
              {!s.revoked && (
                <AlertDialog>
                  <AlertDialogTrigger asChild>
                    <Button type="button" size="sm" variant="outline" disabled={revoke.isPending}>
                      <ShieldOff className="h-3.5 w-3.5" aria-hidden="true" />
                      Revoke
                    </Button>
                  </AlertDialogTrigger>
                  <AlertDialogContent>
                    <AlertDialogHeader>
                      <AlertDialogTitle>Revoke consent for {s.display_name}?</AlertDialogTitle>
                      <AlertDialogDescription>
                        The reference sample is deleted and no new job can clone this voice.
                        The consent record stays as evidence for variants already made.
                      </AlertDialogDescription>
                    </AlertDialogHeader>
                    <AlertDialogFooter>
                      <AlertDialogCancel>Cancel</AlertDialogCancel>
                      <AlertDialogAction
                        onClick={() => onRevoke(s.speaker_id)}
                        className={buttonVariants({ variant: "destructive" })}
                      >
                        Revoke consent
                      </AlertDialogAction>
                    </AlertDialogFooter>
                  </AlertDialogContent>
                </AlertDialog>
              )}
            </TableCell>
          </TableRow>
        ))}
      </TableBody>
    </Table>
  );
}
