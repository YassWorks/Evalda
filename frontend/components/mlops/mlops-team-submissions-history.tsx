"use client";

import { Fragment, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { Badge } from "@/components/ui/badge";
import { Skeleton } from "@/components/ui/skeleton";
import {
  Pagination,
  PaginationContent,
  PaginationItem,
  PaginationLink,
  PaginationNext,
  PaginationPrevious,
} from "@/components/ui/pagination";
import { History, ChevronDown, ChevronRight } from "lucide-react";
import { getMlopsTeamSubmissions } from "@/lib/actions/mlops";
import { GradeMetrics } from "@/components/mlops/grade-metrics";

const PAGE_SIZE = 10;

// open-ended status set from the grader; style by family, default to muted.
const INFLIGHT = new Set(["pending", "grading"]);
const SYSTEM_ERROR = new Set(["grader_error", "error"]);

function statusStyle(status: string): string {
  if (status === "graded")
    return "bg-green-500/10 text-green-600 dark:text-green-400 border-green-500/20";
  if (INFLIGHT.has(status))
    return "bg-blue-500/10 text-blue-600 dark:text-blue-400 border-blue-500/20";
  if (SYSTEM_ERROR.has(status)) return "bg-muted text-muted-foreground border-border";
  // their-fault failures (unreachable / predict_failed / ...) — counted, scored 0
  return "bg-destructive/10 text-destructive border-destructive/20";
}

function fmtDate(iso: string): string {
  return new Date(iso).toLocaleString(undefined, {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function MlopsTeamSubmissionsHistory() {
  const [page, setPage] = useState(1);
  const [openId, setOpenId] = useState<string | null>(null);

  const { data, isPending, isError } = useQuery({
    queryKey: ["mlops-team-submissions", page],
    queryFn: () => getMlopsTeamSubmissions(page, PAGE_SIZE),
  });

  const submissions = data?.data ?? [];
  const total = data?.total ?? 0;
  const totalPages = Math.ceil(total / PAGE_SIZE);

  return (
    <Card className="md:col-span-2">
      <CardHeader>
        <CardTitle className="text-xl flex items-center gap-2">
          <History className="h-5 w-5" />
          Submissions History
        </CardTitle>
        <CardDescription>Track your team&apos;s grading attempts</CardDescription>
      </CardHeader>
      <CardContent>
        {isPending ? (
          <div className="space-y-2">
            {Array.from({ length: 4 }).map((_, i) => (
              <Skeleton key={i} className="h-10 w-full" />
            ))}
          </div>
        ) : isError ? (
          <div className="h-[120px] flex items-center justify-center text-sm text-destructive">
            Failed to load submissions.
          </div>
        ) : submissions.length === 0 && page === 1 ? (
          <div className="h-[120px] flex flex-col items-center justify-center border-2 border-dashed rounded-lg bg-muted/50 text-muted-foreground font-medium">
            <History className="h-7 w-7 mb-2 opacity-20" />
            <p>No submissions recorded yet</p>
          </div>
        ) : (
          <>
            <div className="overflow-x-auto">
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Date</TableHead>
                    <TableHead>Challenge</TableHead>
                    <TableHead>Status</TableHead>
                    <TableHead className="text-right">Score</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {submissions.map((sub) => {
                    const open = openId === sub.id;
                    return (
                      <Fragment key={sub.id}>
                        <TableRow
                          className="cursor-pointer"
                          onClick={() => setOpenId(open ? null : sub.id)}
                        >
                          <TableCell className="text-sm text-muted-foreground whitespace-nowrap">
                            <span className="inline-flex items-center gap-1.5">
                              {open ? (
                                <ChevronDown className="h-3.5 w-3.5" />
                              ) : (
                                <ChevronRight className="h-3.5 w-3.5" />
                              )}
                              {fmtDate(sub.created_at)}
                            </span>
                          </TableCell>
                          <TableCell className="font-mono text-xs">{sub.challenge}</TableCell>
                          <TableCell>
                            <Badge variant="outline" className={statusStyle(sub.status)}>
                              {sub.status}
                            </Badge>
                          </TableCell>
                          <TableCell className="text-right font-mono text-sm">
                            {sub.score == null ? "-" : sub.score}
                          </TableCell>
                        </TableRow>
                        {open && (
                          <TableRow>
                            <TableCell colSpan={4} className="bg-muted/30">
                              {sub.metrics && sub.status === "graded" ? (
                                <GradeMetrics m={sub.metrics} challenge={sub.challenge} />
                              ) : (
                                <p className="text-sm text-muted-foreground">
                                  No metrics recorded for this submission.
                                </p>
                              )}
                            </TableCell>
                          </TableRow>
                        )}
                      </Fragment>
                    );
                  })}
                </TableBody>
              </Table>
            </div>
            {totalPages > 1 && (
              <div className="mt-4">
                <Pagination>
                  <PaginationContent>
                    <PaginationItem>
                      <PaginationPrevious
                        href="#"
                        onClick={(e) => {
                          e.preventDefault();
                          if (page > 1) setPage(page - 1);
                        }}
                        aria-disabled={page === 1}
                        className={page === 1 ? "pointer-events-none opacity-50" : ""}
                      />
                    </PaginationItem>
                    {Array.from({ length: totalPages }, (_, i) => i + 1).map((item) => (
                      <PaginationItem key={item}>
                        <PaginationLink
                          href="#"
                          isActive={item === page}
                          onClick={(e) => {
                            e.preventDefault();
                            setPage(item);
                          }}
                        >
                          {item}
                        </PaginationLink>
                      </PaginationItem>
                    ))}
                    <PaginationItem>
                      <PaginationNext
                        href="#"
                        onClick={(e) => {
                          e.preventDefault();
                          if (page < totalPages) setPage(page + 1);
                        }}
                        aria-disabled={page === totalPages}
                        className={
                          page === totalPages ? "pointer-events-none opacity-50" : ""
                        }
                      />
                    </PaginationItem>
                  </PaginationContent>
                </Pagination>
              </div>
            )}
          </>
        )}
      </CardContent>
    </Card>
  );
}
