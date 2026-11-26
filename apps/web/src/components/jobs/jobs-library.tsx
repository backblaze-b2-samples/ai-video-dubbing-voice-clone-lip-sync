"use client";

import { useState } from "react";
import Link from "next/link";
import { Clapperboard, Plus } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { ErrorState } from "@/components/ui/error-state";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { languageLabel, statusTone } from "@/lib/dubbing-options";
import { useJobs } from "@/lib/queries";
import { formatDate } from "@/lib/utils";

const STATUSES = ["all", "queued", "running", "succeeded", "partial", "failed", "refused"];

/** Every dubbing job, read from `dubbing/manifests/` in B2. */
export function JobsLibrary() {
  const [status, setStatus] = useState("all");
  const { data: jobs = [], isLoading, error, refetch } = useJobs(
    status === "all" ? undefined : status,
  );

  return (
    <Card>
      <CardContent className="space-y-4 p-5">
        <div className="flex items-center justify-between gap-3">
          <Select value={status} onValueChange={setStatus}>
            <SelectTrigger className="w-44" aria-label="Filter by status">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              {STATUSES.map((s) => (
                <SelectItem key={s} value={s} className="capitalize">
                  {s === "all" ? "All statuses" : s}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
          <span className="text-xs text-muted-foreground">
            {jobs.length} job{jobs.length === 1 ? "" : "s"}
          </span>
        </div>

        {isLoading ? (
          <div className="space-y-2">
            {[0, 1, 2].map((i) => (
              <Skeleton key={i} className="h-10 w-full" />
            ))}
          </div>
        ) : error ? (
          <ErrorState error={error} onRetry={() => refetch()} />
        ) : jobs.length === 0 ? (
          <EmptyState
            icon={Clapperboard}
            title={status === "all" ? "No dubbing jobs yet" : `No ${status} jobs`}
            description="Upload a short clip, pick a consented speaker and the languages to dub into."
            action={
              <Button asChild size="sm">
                <Link href="/jobs/new">
                  <Plus className="h-3.5 w-3.5" aria-hidden="true" />
                  New job
                </Link>
              </Button>
            }
          />
        ) : (
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Video</TableHead>
                <TableHead>Speaker</TableHead>
                <TableHead>Languages</TableHead>
                <TableHead>Status</TableHead>
                <TableHead className="text-right">Stages</TableHead>
                <TableHead className="text-right">Updated</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {jobs.map((job) => (
                <TableRow key={job.video_id}>
                  <TableCell className="font-mono text-sm">
                    <Link
                      href={`/job?id=${encodeURIComponent(job.video_id)}`}
                      className="underline-offset-4 hover:underline"
                    >
                      {job.video_id}
                    </Link>
                  </TableCell>
                  <TableCell className="text-sm">{job.speaker_id}</TableCell>
                  <TableCell className="text-sm">
                    {job.languages.map(languageLabel).join(", ")}
                  </TableCell>
                  <TableCell>
                    <Badge variant={statusTone(job.status)} className="capitalize">
                      {job.status}
                    </Badge>
                  </TableCell>
                  <TableCell className="text-right font-mono text-xs tabular-nums">
                    {job.stages_done}/{job.stages_total}
                  </TableCell>
                  <TableCell className="text-right text-xs text-muted-foreground">
                    {formatDate(job.updated_at)}
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        )}
      </CardContent>
    </Card>
  );
}
