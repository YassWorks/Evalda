"use client";

import { useState } from "react";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { getDatascAdminSubmissions } from "@/lib/actions/admin";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { Badge } from "@/components/ui/badge";
import { Input } from "@/components/ui/input";
import { Search, ChevronLeft, ChevronRight } from "lucide-react";
import type { DatascSubmissionEntry } from "@/lib/types";

const PAGE_SIZE = 50;

interface AdminDatascSubmissionsTableProps {
  initialSubmissions: DatascSubmissionEntry[];
  total: number;
}

const statusVariant = (status: string) => {
  switch (status) {
    case "accepted":
      return "default";
    case "rejected":
      return "destructive";
    case "processing":
      return "secondary";
    default:
      return "outline";
  }
};

export function AdminDatascSubmissionsTable({
  initialSubmissions,
  total,
}: AdminDatascSubmissionsTableProps) {
  const [searchQuery, setSearchQuery] = useState("");
  const [submissions, setSubmissions] = useState(initialSubmissions);
  const [page, setPage] = useState(0);
  const [loading, setLoading] = useState(false);

  const lastPage = Math.max(0, Math.ceil(total / PAGE_SIZE) - 1);

  const goTo = async (next: number) => {
    setLoading(true);
    try {
      const resp = await getDatascAdminSubmissions(PAGE_SIZE, next * PAGE_SIZE);
      setSubmissions(resp.submissions);
      setPage(next);
    } finally {
      setLoading(false);
    }
  };

  // ponytail: search filters current page only; add server-side search when admins ask.
  const filtered = submissions.filter((s) =>
    (s.team_name ?? "").toLowerCase().includes(searchQuery.toLowerCase()),
  );

  return (
    <Card className="flex flex-col h-full">
      <CardHeader>
        <CardTitle>Recent Submissions</CardTitle>
        <CardDescription>
          {total} total, showing {page * PAGE_SIZE + 1}-
          {page * PAGE_SIZE + submissions.length}
        </CardDescription>
        <div className="relative mt-2">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" />
          <Input
            placeholder="Search by team name..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            className="pl-9"
          />
        </div>
      </CardHeader>
      <CardContent className="flex-1 flex flex-col">
        {filtered.length === 0 ? (
          <div className="flex items-center justify-center py-8 text-muted-foreground text-sm">
            No submissions found
          </div>
        ) : (
          <div className="border rounded-lg overflow-x-auto flex-1">
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Team</TableHead>
                  <TableHead>Status</TableHead>
                  <TableHead className="hidden sm:table-cell">Score</TableHead>
                  <TableHead className="hidden md:table-cell">Accuracy</TableHead>
                  <TableHead className="hidden md:table-cell">Latency</TableHead>
                  <TableHead className="hidden lg:table-cell">Size</TableHead>
                  <TableHead className="hidden lg:table-cell">Time</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {filtered.map((sub) => (
                  <TableRow key={sub.id}>
                    <TableCell className="font-medium">
                      {sub.team_name ?? "Unknown"}
                    </TableCell>
                    <TableCell>
                      <Badge variant={statusVariant(sub.status)}>{sub.status}</Badge>
                    </TableCell>
                    <TableCell className="hidden sm:table-cell">
                      {sub.final_score.toFixed(2)}
                    </TableCell>
                    <TableCell className="hidden md:table-cell">
                      {sub.accuracy.toFixed(4)}
                    </TableCell>
                    <TableCell className="hidden md:table-cell">
                      {sub.latency.toFixed(2)}s
                    </TableCell>
                    <TableCell className="hidden lg:table-cell">
                      {(sub.size / 1024 / 1024).toFixed(2)} MB
                    </TableCell>
                    <TableCell className="hidden lg:table-cell text-muted-foreground text-sm">
                      {new Date(sub.created_at).toLocaleString()}
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </div>
        )}
        <div className="flex items-center justify-between pt-4">
          <span className="text-sm text-muted-foreground">
            Page {page + 1} of {lastPage + 1}
          </span>
          <div className="flex gap-2">
            <Button
              variant="outline"
              size="sm"
              disabled={loading || page === 0}
              onClick={() => goTo(page - 1)}
            >
              <ChevronLeft className="h-4 w-4" />
              Prev
            </Button>
            <Button
              variant="outline"
              size="sm"
              disabled={loading || page >= lastPage}
              onClick={() => goTo(page + 1)}
            >
              Next
              <ChevronRight className="h-4 w-4" />
            </Button>
          </div>
        </div>
      </CardContent>
    </Card>
  );
}
